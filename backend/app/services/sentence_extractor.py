"""CPU-friendly heuristic extractive sentence ranking service.

Uses sentence segmentation, TF-IDF cosine similarity, Okapi BM25 relevance,
and question keyword coverage to surface the most relevant original sentence(s)
directly from retrieved passages.

IMPORTANT: This is heuristic lexical extraction — NOT transformer-based AI.
It never generates text or fabricates answers.
"""
from dataclasses import dataclass
import re
import time

from .retrieval import BM25Retriever, PassageRecord, ScoredPassage, tokenize, TFIDFRetriever

# Common abbreviations that should not trigger sentence splits
_ABBREVIATIONS = (
    "dr", "mr", "mrs", "ms", "prof", "sr", "jr", "vs", "etc",
    "fig", "eq", "no", "al", "inc", "ltd", "st", "e.g", "i.e",
)

# Weights for transparent heuristic sentence relevance score
TFIDF_WEIGHT = 0.35
BM25_WEIGHT = 0.35
COVERAGE_WEIGHT = 0.30

HEURISTIC_METHOD_LABEL = "Heuristic Sentence Ranking (TF-IDF + BM25 + Keyword Coverage)"
HEURISTIC_DISCLAIMER = (
    "Heuristic lexical extraction — NOT transformer-based AI and NOT an AI confidence percentage."
)


@dataclass
class SentenceSpan:
    text: str
    char_start: int
    char_end: int
    passage: PassageRecord
    sentence_index: int


@dataclass
class ExtractedSentence:
    passage_id: int
    document_id: int
    document_title: str
    page_number: int | None
    sentence_index: int
    answer_text: str
    char_start: int
    char_end: int
    tfidf_score: float
    bm25_score: float
    bm25_normalized: float
    keyword_coverage: float
    relevance_score: float
    matched_terms: list[str]
    rank_position: int
    extraction_method: str = HEURISTIC_METHOD_LABEL
    disclaimer: str = HEURISTIC_DISCLAIMER


def segment_sentences(text: str) -> list[tuple[str, int, int]]:
    """Split passage text into sentences while preserving exact char offsets.

    Avoids splitting on decimals (e.g., 1.5) and common abbreviations (e.g., Dr., et al.).
    """
    if not text or not text.strip():
        return []

    spans: list[tuple[str, int, int]] = []
    start = 0
    length = len(text)
    i = 0

    while i < length:
        ch = text[i]
        is_end = ch in ".!?"
        if is_end:
            # Skip repeated punctuation like "!!" or "?!"
            end_punct = i + 1
            while end_punct < length and text[end_punct] in ".!?":
                end_punct += 1

            # Split only if at end of string or followed by whitespace/newline
            next_is_boundary = end_punct >= length or text[end_punct].isspace()
            if next_is_boundary:
                # Check if period belongs to a decimal number or known abbreviation
                if ch == ".":
                    prev_word_match = re.search(r"([A-Za-z.]+)$", text[start:i])
                    prev_token = prev_word_match.group(1).lower() if prev_word_match else ""
                    prev_is_digit = i > 0 and text[i - 1].isdigit()
                    next_nonspace = end_punct
                    while next_nonspace < length and text[next_nonspace].isspace():
                        next_nonspace += 1
                    next_is_digit = next_nonspace < length and text[next_nonspace].isdigit()
                    next_is_lower = next_nonspace < length and text[next_nonspace].islower()

                    if (prev_is_digit and next_is_digit) or (
                        prev_token in _ABBREVIATIONS
                    ) or (
                        len(prev_token) == 1 and prev_token.isalpha() and next_is_lower
                    ):
                        i = end_punct
                        continue

                raw_slice = text[start:end_punct]
                stripped = raw_slice.strip()
                if stripped:
                    lead_ws = len(raw_slice) - len(raw_slice.lstrip())
                    c_start = start + lead_ws
                    c_end = c_start + len(stripped)
                    spans.append((stripped, c_start, c_end))

                # Advance past trailing whitespace
                j = end_punct
                while j < length and text[j].isspace():
                    j += 1
                start = j
                i = j
                continue
        i += 1

    # Capture trailing sentence without terminal punctuation
    if start < length:
        raw_tail = text[start:length]
        stripped = raw_tail.strip()
        if stripped:
            lead_ws = len(raw_tail) - len(raw_tail.lstrip())
            c_start = start + lead_ws
            c_end = c_start + len(stripped)
            spans.append((stripped, c_start, c_end))

    # Filter tiny fragments unless the passage has only one span
    if len(spans) > 1:
        filtered = [s for s in spans if len(s[0].split()) >= 3]
        if filtered:
            return filtered
    return spans


def extract_top_sentences(
    question: str,
    passages: list[PassageRecord] | list[ScoredPassage],
    top_n: int = 3,
    max_passages: int = 5,
) -> tuple[ExtractedSentence | None, list[ExtractedSentence], float]:
    """Rank sentences across top retrieved passages using TF-IDF, BM25 & keyword coverage.

    Returns (best_sentence_or_None, top_n_candidates, elapsed_ms).
    Never fabricates text or scores when no sentence shares query terms.
    """
    start = time.perf_counter()
    if not question or not passages:
        return None, [], round((time.perf_counter() - start) * 1000, 3)

    query_tokens = tokenize(question, remove_stopwords=True)
    unique_query = list(dict.fromkeys(query_tokens))
    if not unique_query:
        return None, [], round((time.perf_counter() - start) * 1000, 3)

    query_set = set(unique_query)

    # Unwrap ScoredPassage if provided
    passage_records: list[PassageRecord] = []
    seen_ids: set[int] = set()
    for item in passages:
        rec = item.passage if isinstance(item, ScoredPassage) else item
        if rec.passage_id in seen_ids:
            continue
        seen_ids.add(rec.passage_id)
        passage_records.append(rec)
        if len(passage_records) >= max_passages:
            break

    # Build sentence-level pseudo-records reusing PassageRecord interface
    sentence_spans: list[SentenceSpan] = []
    pseudo_records: list[PassageRecord] = []
    for p in passage_records:
        for s_idx, (s_text, c_start, c_end) in enumerate(segment_sentences(p.text)):
            pseudo_idx = len(sentence_spans)
            sentence_spans.append(
                SentenceSpan(
                    text=s_text,
                    char_start=c_start,
                    char_end=c_end,
                    passage=p,
                    sentence_index=s_idx,
                )
            )
            pseudo_records.append(
                PassageRecord(
                    passage_id=pseudo_idx,
                    document_id=p.document_id,
                    document_title=p.document_title,
                    original_filename=p.original_filename,
                    page_number=p.page_number,
                    passage_index=s_idx,
                    text=s_text,
                    word_count=len(s_text.split()),
                )
            )

    if not pseudo_records:
        return None, [], round((time.perf_counter() - start) * 1000, 3)

    # Score every candidate sentence independently with TF-IDF and BM25
    tfidf_hits, _ = TFIDFRetriever(pseudo_records).search(question, top_k=len(pseudo_records))
    bm25_hits, _ = BM25Retriever(pseudo_records, k1=1.5, b=0.75).search(
        question, top_k=len(pseudo_records)
    )

    tfidf_map = {h.passage.passage_id: h.score for h in tfidf_hits}
    bm25_map = {h.passage.passage_id: h.score for h in bm25_hits}
    max_bm25 = max(bm25_map.values(), default=0.0)

    candidates: list[ExtractedSentence] = []
    for idx, sp in enumerate(sentence_spans):
        s_tokens = set(tokenize(sp.text, remove_stopwords=True))
        matched = sorted(query_set.intersection(s_tokens))
        coverage = len(matched) / len(query_set) if query_set else 0.0

        t_score = float(tfidf_map.get(idx, 0.0))
        b_raw = float(bm25_map.get(idx, 0.0))
        b_norm = (b_raw / max_bm25) if max_bm25 > 0.0 else 0.0

        # Require actual lexical overlap so unrelated questions never return fake answers
        if not matched and t_score <= 0.0 and b_raw <= 0.0:
            continue

        combined = (
            TFIDF_WEIGHT * t_score
            + BM25_WEIGHT * b_norm
            + COVERAGE_WEIGHT * coverage
        )
        candidates.append(
            ExtractedSentence(
                passage_id=sp.passage.passage_id,
                document_id=sp.passage.document_id,
                document_title=sp.passage.document_title,
                page_number=sp.passage.page_number,
                sentence_index=sp.sentence_index,
                answer_text=sp.text,
                char_start=sp.char_start,
                char_end=sp.char_end,
                tfidf_score=round(t_score, 4),
                bm25_score=round(b_raw, 4),
                bm25_normalized=round(b_norm, 4),
                keyword_coverage=round(coverage, 4),
                relevance_score=round(combined, 4),
                matched_terms=matched,
                rank_position=0,
            )
        )

    candidates.sort(
        key=lambda c: (c.relevance_score, c.keyword_coverage, c.bm25_score),
        reverse=True,
    )
    top_candidates = candidates[:top_n]
    for rank, cand in enumerate(top_candidates, start=1):
        cand.rank_position = rank

    elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
    best = top_candidates[0] if top_candidates else None
    return best, top_candidates, elapsed_ms
