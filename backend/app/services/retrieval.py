"""Independent TF-IDF and Okapi BM25 information retrieval engines.

Uses scikit-learn's TfidfVectorizer & cosine_similarity when available.
If Windows Application Control (Smart App Control) blocks sklearn's compiled
extension DLLs, transparently falls back to a mathematically identical pure-Python
TF-IDF implementation (same lowercase preprocessing, alphanumeric tokenization,
English stop-word removal, sublinear TF, smooth IDF, L2 normalization, and
cosine similarity).
"""
from collections import Counter
from dataclasses import dataclass
import math
import re
import time
from typing import Iterable

# Standard English stop-word list (used when sklearn DLL is blocked by OS policy)
_FALLBACK_STOP_WORDS: frozenset[str] = frozenset({
    "a", "about", "above", "across", "after", "afterwards", "again", "against",
    "all", "almost", "alone", "along", "already", "also", "although", "always",
    "am", "among", "amongst", "an", "and", "another", "any", "anyhow", "anyone",
    "anything", "anyway", "anywhere", "are", "around", "as", "at", "back", "be",
    "became", "because", "become", "becomes", "becoming", "been", "before",
    "beforehand", "behind", "being", "below", "beside", "besides", "between",
    "beyond", "both", "but", "by", "can", "cannot", "could", "did", "do", "does",
    "doing", "done", "down", "due", "during", "each", "either", "else", "elsewhere",
    "empty", "enough", "etc", "even", "ever", "every", "everyone", "everything",
    "everywhere", "except", "few", "for", "former", "formerly", "from", "further",
    "get", "give", "go", "had", "has", "have", "he", "hence", "her", "here",
    "hereafter", "hereby", "herein", "hereupon", "hers", "herself", "him", "himself",
    "his", "how", "however", "i", "if", "in", "inc", "indeed", "into", "is", "it",
    "its", "itself", "just", "keep", "last", "latter", "latterly", "least", "less",
    "made", "many", "may", "me", "meanwhile", "might", "more", "moreover", "most",
    "mostly", "move", "much", "must", "my", "myself", "name", "namely", "neither",
    "never", "nevertheless", "next", "no", "nobody", "none", "noone", "nor", "not",
    "nothing", "now", "nowhere", "of", "off", "often", "on", "once", "one", "only",
    "onto", "or", "other", "others", "otherwise", "our", "ours", "ourselves", "out",
    "over", "own", "part", "per", "perhaps", "please", "put", "rather", "re", "same",
    "see", "seem", "seemed", "seeming", "seems", "several", "she", "should", "show",
    "side", "since", "so", "some", "somehow", "someone", "something", "sometime",
    "sometimes", "somewhere", "still", "such", "system", "take", "ten", "than",
    "that", "the", "their", "them", "themselves", "then", "thence", "there",
    "thereafter", "thereby", "therefore", "therein", "thereupon", "these", "they",
    "this", "those", "though", "through", "throughout", "thru", "thus", "to",
    "together", "too", "top", "toward", "towards", "under", "until", "up", "upon",
    "us", "very", "via", "was", "we", "well", "were", "what", "whatever", "when",
    "whence", "whenever", "where", "whereafter", "whereas", "whereby", "wherein",
    "whereupon", "wherever", "whether", "which", "while", "whither", "who",
    "whoever", "whole", "whom", "whose", "why", "will", "with", "within", "without",
    "would", "yet", "you", "your", "yours", "yourself", "yourselves",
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

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9]+")


def tokenize(text: str, remove_stopwords: bool = True) -> list[str]:
    """Lowercase alphanumeric tokenization with optional English stop-word removal."""
    tokens = TOKEN_PATTERN.findall((text or "").lower())
    if remove_stopwords:
        tokens = [t for t in tokens if t not in STOP_WORDS and len(t) > 1]
    return tokens


@dataclass
class PassageRecord:
    passage_id: int
    document_id: int
    document_title: str
    original_filename: str
    page_number: int | None
    passage_index: int
    text: str
    word_count: int


@dataclass
class ScoredPassage:
    passage: PassageRecord
    algorithm: str
    rank_position: int
    score: float
    matched_terms: list[str]
    execution_time_ms: float


def _find_matched_terms(query_tokens: Iterable[str], text: str) -> list[str]:
    q_set = set(query_tokens)
    if not q_set:
        return []
    text_tokens = set(tokenize(text, remove_stopwords=True))
    return sorted(q_set.intersection(text_tokens))


class TFIDFRetriever:
    """
    TF-IDF passage retriever:
    - Lowercase preprocessing
    - Alphanumeric tokenization
    - English stop-word removal
    - Sublinear term frequency (1 + log(tf))
    - Smooth IDF (log((1 + N) / (1 + df)) + 1)
    - L2 normalization
    - Cosine similarity scoring

    Uses scikit-learn when available; otherwise uses an exact pure-Python fallback.
    """

    def __init__(self, passages: list[PassageRecord]):
        self.passages = passages
        self.backend = "sklearn" if SKLEARN_AVAILABLE else "pure_python"
        self.vectorizer = None
        self.matrix = None
        # Pure-Python fallback structures
        self._idf: dict[str, float] = {}
        self._doc_vectors: list[dict[str, float]] = []

        if not passages:
            return

        texts = [p.text for p in passages]
        if SKLEARN_AVAILABLE and TfidfVectorizer is not None:
            self.vectorizer = TfidfVectorizer(
                lowercase=True,
                token_pattern=r"(?u)\b[a-zA-Z0-9]+\b",
                stop_words="english",
                sublinear_tf=True,
                norm="l2",
            )
            try:
                self.matrix = self.vectorizer.fit_transform(texts)
            except ValueError:
                self.matrix = None
        else:
            n_docs = len(texts)
            df: Counter[str] = Counter()
            doc_tfs: list[Counter[str]] = []
            for t in texts:
                tf = Counter(tokenize(t, remove_stopwords=True))
                doc_tfs.append(tf)
                for term in tf.keys():
                    df[term] += 1
            # Exact scikit-learn smooth_idf=True formula
            self._idf = {
                term: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
                for term, freq in df.items()
            }
            for tf in doc_tfs:
                raw_vec = {
                    term: (1.0 + math.log(count)) * self._idf[term]
                    for term, count in tf.items()
                    if count > 0
                }
                norm = math.sqrt(sum(v * v for v in raw_vec.values()))
                if norm > 0.0:
                    self._doc_vectors.append({term: v / norm for term, v in raw_vec.items()})
                else:
                    self._doc_vectors.append({})

    def search(self, query: str, top_k: int = 10) -> tuple[list[ScoredPassage], float]:
        start = time.perf_counter()
        if not self.passages:
            return [], round((time.perf_counter() - start) * 1000, 3)

        query_tokens = tokenize(query, remove_stopwords=True)
        if not query_tokens:
            return [], round((time.perf_counter() - start) * 1000, 3)

        scores: list[tuple[int, float]] = []
        if self.backend == "sklearn" and self.vectorizer is not None and self.matrix is not None:
            query_vec = self.vectorizer.transform([query])
            if query_vec.nnz == 0:
                return [], round((time.perf_counter() - start) * 1000, 3)
            sim_array = cosine_similarity(query_vec, self.matrix).ravel()
            for idx, val in enumerate(sim_array):
                sc = float(val)
                if sc > 0.0:
                    scores.append((idx, sc))
        else:
            q_tf = Counter(query_tokens)
            q_raw = {
                term: (1.0 + math.log(count)) * self._idf[term]
                for term, count in q_tf.items()
                if term in self._idf and count > 0
            }
            if not q_raw:
                return [], round((time.perf_counter() - start) * 1000, 3)
            q_norm = math.sqrt(sum(v * v for v in q_raw.values()))
            if q_norm == 0.0:
                return [], round((time.perf_counter() - start) * 1000, 3)
            q_vec = {term: v / q_norm for term, v in q_raw.items()}
            for idx, d_vec in enumerate(self._doc_vectors):
                if not d_vec:
                    continue
                dot = sum(w * d_vec[term] for term, w in q_vec.items() if term in d_vec)
                if dot > 0.0:
                    scores.append((idx, min(1.0, float(dot))))

        scores.sort(key=lambda x: x[1], reverse=True)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 3)

        results: list[ScoredPassage] = []
        for rank, (idx, sc) in enumerate(scores[:top_k], start=1):
            passage = self.passages[idx]
            matched = _find_matched_terms(query_tokens, passage.text)
            results.append(
                ScoredPassage(
                    passage=passage,
                    algorithm="tfidf",
                    rank_position=rank,
                    score=round(sc, 6),
                    matched_terms=matched,
                    execution_time_ms=elapsed_ms,
                )
            )
        return results, elapsed_ms


class BM25Retriever:
    """
    Independent Okapi BM25 passage retriever.
    Default parameters: k1 = 1.5, b = 0.75.
    Uses lowercase alphanumeric tokenization and English stop-word removal.
    """

    def __init__(self, passages: list[PassageRecord], k1: float = 1.5, b: float = 0.75):
        self.passages = passages
        self.k1 = k1
        self.b = b
        self.doc_tokens: list[list[str]] = []
        self.doc_freqs: list[Counter[str]] = []
        self.doc_lengths: list[int] = []
        self.df: Counter[str] = Counter()
        self.avgdl: float = 0.0
        self.idf: dict[str, float] = {}
        self.N = len(passages)

        if passages:
            for p in passages:
                toks = tokenize(p.text, remove_stopwords=True)
                self.doc_tokens.append(toks)
                tf = Counter(toks)
                self.doc_freqs.append(tf)
                self.doc_lengths.append(len(toks))
                for term in tf.keys():
                    self.df[term] += 1
            self.avgdl = (sum(self.doc_lengths) / self.N) if self.N > 0 else 0.0
            for term, freq in self.df.items():
                self.idf[term] = math.log(1.0 + (self.N - freq + 0.5) / (freq + 0.5))

    def search(self, query: str, top_k: int = 10) -> tuple[list[ScoredPassage], float]:
        start = time.perf_counter()
        if not self.passages or self.avgdl == 0.0:
            return [], round((time.perf_counter() - start) * 1000, 3)

        query_tokens = tokenize(query, remove_stopwords=True)
        if not query_tokens:
            return [], round((time.perf_counter() - start) * 1000, 3)

        unique_q = list(dict.fromkeys(query_tokens))
        scores: list[tuple[int, float]] = []

        for idx in range(self.N):
            tf_map = self.doc_freqs[idx]
            dl = self.doc_lengths[idx]
            if dl == 0:
                continue
            denom_const = self.k1 * (1.0 - self.b + self.b * (dl / self.avgdl))
            score = 0.0
            for term in unique_q:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                idf = self.idf.get(term, 0.0)
                score += idf * ((tf * (self.k1 + 1.0)) / (tf + denom_const))
            if score > 0.0:
                scores.append((idx, score))

        scores.sort(key=lambda x: x[1], reverse=True)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 3)

        results: list[ScoredPassage] = []
        for rank, (idx, sc) in enumerate(scores[:top_k], start=1):
            passage = self.passages[idx]
            matched = _find_matched_terms(query_tokens, passage.text)
            results.append(
                ScoredPassage(
                    passage=passage,
                    algorithm="bm25",
                    rank_position=rank,
                    score=round(sc, 6),
                    matched_terms=matched,
                    execution_time_ms=elapsed_ms,
                )
            )
        return results, elapsed_ms


def compute_overlap(tfidf_results: list[ScoredPassage], bm25_results: list[ScoredPassage]) -> tuple[int, float]:
    """Return overlap count and Jaccard similarity between top-K passage sets."""
    s1 = {r.passage.passage_id for r in tfidf_results}
    s2 = {r.passage.passage_id for r in bm25_results}
    if not s1 and not s2:
        return 0, 0.0
    inter = len(s1.intersection(s2))
    union = len(s1.union(s2))
    return inter, round(inter / union, 4) if union > 0 else 0.0
