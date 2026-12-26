"""
Standalone TF-IDF and Okapi BM25 engines for research evaluation notebooks.
Uses scikit-learn when available with an exact pure-Python TF-IDF fallback.
"""
from collections import Counter
import math
import re

_FALLBACK_STOP_WORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could", "should",
    "can", "may", "might", "must", "as", "if", "this", "that", "these", "those",
    "it", "its", "he", "she", "they", "we", "you", "i", "not", "no", "so", "than",
    "too", "very", "just", "about", "into", "over", "after", "before", "between",
    "what", "which", "who", "whom", "where", "when", "why", "how",
})

try:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    SKLEARN_AVAILABLE = True
    STOP_WORDS: frozenset[str] = frozenset(ENGLISH_STOP_WORDS)
except (ImportError, OSError):
    SKLEARN_AVAILABLE = False
    TfidfVectorizer = None  # type: ignore[assignment]
    cosine_similarity = None  # type: ignore[assignment]
    STOP_WORDS = _FALLBACK_STOP_WORDS

TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall((text or "").lower()) if t not in STOP_WORDS and len(t) > 1]


class StandaloneTFIDF:
    def __init__(self, corpus: list[str]):
        self.corpus = corpus
        self.backend = "sklearn" if SKLEARN_AVAILABLE else "pure_python"
        self.vectorizer = None
        self.matrix = None
        self._idf: dict[str, float] = {}
        self._doc_vectors: list[dict[str, float]] = []

        if not corpus:
            return
        if SKLEARN_AVAILABLE and TfidfVectorizer is not None:
            self.vectorizer = TfidfVectorizer(
                lowercase=True,
                token_pattern=r"(?u)\b[a-zA-Z0-9]+\b",
                stop_words="english",
                sublinear_tf=True,
                norm="l2",
            )
            self.matrix = self.vectorizer.fit_transform(corpus)
        else:
            n_docs = len(corpus)
            df: Counter[str] = Counter()
            tfs: list[Counter[str]] = []
            for doc in corpus:
                tf = Counter(tokenize(doc))
                tfs.append(tf)
                for term in tf:
                    df[term] += 1
            self._idf = {t: math.log((1.0 + n_docs) / (1.0 + f)) + 1.0 for t, f in df.items()}
            for tf in tfs:
                raw = {t: (1.0 + math.log(c)) * self._idf[t] for t, c in tf.items() if c > 0}
                norm = math.sqrt(sum(v * v for v in raw.values()))
                self._doc_vectors.append({t: v / norm for t, v in raw.items()} if norm > 0 else {})

    def rank(self, query: str, top_k: int = 10) -> list[tuple[int, float]]:
        if not self.corpus:
            return []
        if self.backend == "sklearn" and self.vectorizer is not None and self.matrix is not None:
            q_vec = self.vectorizer.transform([query])
            if q_vec.nnz == 0:
                return []
            scores = cosine_similarity(q_vec, self.matrix).ravel()
            idxs = scores.argsort()[::-1][:top_k]
            return [(int(i), float(scores[i])) for i in idxs if scores[i] > 0.0]

        q_tf = Counter(tokenize(query))
        q_raw = {t: (1.0 + math.log(c)) * self._idf[t] for t, c in q_tf.items() if t in self._idf}
        q_norm = math.sqrt(sum(v * v for v in q_raw.values()))
        if q_norm == 0.0:
            return []
        q_vec = {t: v / q_norm for t, v in q_raw.items()}
        scored = []
        for idx, d_vec in enumerate(self._doc_vectors):
            dot = sum(w * d_vec[t] for t, w in q_vec.items() if t in d_vec)
            if dot > 0.0:
                scored.append((idx, float(dot)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


class StandaloneBM25:
    def __init__(self, corpus: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.N = len(corpus)
        self.doc_freqs: list[Counter[str]] = []
        self.doc_lengths: list[int] = []
        df: Counter[str] = Counter()

        for text in corpus:
            toks = tokenize(text)
            tf = Counter(toks)
            self.doc_freqs.append(tf)
            self.doc_lengths.append(len(toks))
            for term in tf:
                df[term] += 1

        self.avgdl = sum(self.doc_lengths) / self.N if self.N else 0.0
        self.idf = {
            term: math.log(1.0 + (self.N - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def rank(self, query: str, top_k: int = 10) -> list[tuple[int, float]]:
        if not self.N or self.avgdl == 0.0:
            return []
        q_toks = list(dict.fromkeys(tokenize(query)))
        scored: list[tuple[int, float]] = []
        for idx in range(self.N):
            dl = self.doc_lengths[idx]
            if dl == 0:
                continue
            tf_map = self.doc_freqs[idx]
            denom_c = self.k1 * (1.0 - self.b + self.b * (dl / self.avgdl))
            s = 0.0
            for t in q_toks:
                tf = tf_map.get(t, 0)
                if tf:
                    s += self.idf.get(t, 0.0) * (tf * (self.k1 + 1.0)) / (tf + denom_c)
            if s > 0.0:
                scored.append((idx, s))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]
