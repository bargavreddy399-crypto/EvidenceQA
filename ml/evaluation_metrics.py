"""
Research evaluation metrics for EvidenceQA:
- Retrieval: Precision@K, Recall@1, Recall@5, Recall@10, MRR
- Extractive QA: Exact Match (EM), Token-level F1 (official SQuAD normalization)
- Verification: Accuracy, Precision, Recall, Macro F1, Confusion Matrix
No external heavy dependencies (pure Python + standard library).
"""
from collections import Counter
import re
import string
from typing import Iterable


# ---------------------------------------------------------------------------
# Retrieval Metrics
# ---------------------------------------------------------------------------
def precision_at_k(ranked_ids: list[int | str], relevant_ids: set[int | str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = ranked_ids[:k]
    hits = sum(1 for doc_id in top if doc_id in relevant_ids)
    return hits / k


def recall_at_k(ranked_ids: list[int | str], relevant_ids: set[int | str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    top = ranked_ids[:k]
    hits = sum(1 for doc_id in top if doc_id in relevant_ids)
    return hits / len(relevant_ids)


def reciprocal_rank(ranked_ids: list[int | str], relevant_ids: set[int | str]) -> float:
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def evaluate_retrieval_batch(
    queries_ranked: list[list[int | str]],
    queries_relevant: list[set[int | str]],
    k_values: Iterable[int] = (1, 5, 10),
) -> dict[str, float]:
    n = len(queries_ranked)
    if n == 0:
        return {}
    metrics: dict[str, float] = {}
    for k in k_values:
        metrics[f"Precision@{k}"] = round(
            sum(precision_at_k(r, rel, k) for r, rel in zip(queries_ranked, queries_relevant)) / n,
            4,
        )
        metrics[f"Recall@{k}"] = round(
            sum(recall_at_k(r, rel, k) for r, rel in zip(queries_ranked, queries_relevant)) / n,
            4,
        )
    metrics["MRR"] = round(
        sum(reciprocal_rank(r, rel) for r, rel in zip(queries_ranked, queries_relevant)) / n,
        4,
    )
    return metrics


# ---------------------------------------------------------------------------
# SQuAD v1.1 Extractive QA Metrics
# ---------------------------------------------------------------------------
def normalize_answer(s: str) -> str:
    """Official SQuAD v1.1 answer normalization."""
    def remove_articles(text: str) -> str:
        return re.sub(r"\b(a|an|the)\b", " ", text)

    def white_space_fix(text: str) -> str:
        return " ".join(text.split())

    def remove_punc(text: str) -> str:
        exclude = set(string.punctuation)
        return "".join(ch for ch in text if ch not in exclude)

    return white_space_fix(remove_articles(remove_punc((s or "").lower())))


def exact_match_score(prediction: str, ground_truth: str) -> float:
    return float(normalize_answer(prediction) == normalize_answer(ground_truth))


def f1_score_qa(prediction: str, ground_truth: str) -> float:
    pred_tokens = normalize_answer(prediction).split()
    gold_tokens = normalize_answer(ground_truth).split()
    if not pred_tokens and not gold_tokens:
        return 1.0
    if not pred_tokens or not gold_tokens:
        return 0.0
    common = Counter(pred_tokens) & Counter(gold_tokens)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0
    precision = num_same / len(pred_tokens)
    recall = num_same / len(gold_tokens)
    return (2 * precision * recall) / (precision + recall)


def evaluate_qa_batch(predictions: list[str], gold_lists: list[list[str]]) -> dict[str, float]:
    n = len(predictions)
    if n == 0:
        return {"Exact_Match": 0.0, "F1": 0.0}
    em_total = 0.0
    f1_total = 0.0
    for pred, golds in zip(predictions, gold_lists):
        if not golds:
            continue
        em_total += max(exact_match_score(pred, g) for g in golds)
        f1_total += max(f1_score_qa(pred, g) for g in golds)
    return {
        "Exact_Match": round(em_total / n, 4),
        "F1": round(f1_total / n, 4),
    }


# ---------------------------------------------------------------------------
# Verification / Classification Metrics
# ---------------------------------------------------------------------------
def evaluate_classification(
    y_true: list[str],
    y_pred: list[str],
    labels: list[str] | None = None,
) -> dict:
    if labels is None:
        labels = ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE"]
    n = len(y_true)
    if n == 0:
        return {"metrics": {}, "confusion_matrix": {"labels": labels, "matrix": []}}

    label_to_idx = {l: i for i, l in enumerate(labels)}
    matrix = [[0 for _ in labels] for _ in labels]
    correct = 0
    for t, p in zip(y_true, y_pred):
        if t == p:
            correct += 1
        if t in label_to_idx and p in label_to_idx:
            matrix[label_to_idx[t]][label_to_idx[p]] += 1

    precisions = []
    recalls = []
    f1s = []
    for i in range(len(labels)):
        tp = matrix[i][i]
        fp = sum(matrix[r][i] for r in range(len(labels)) if r != i)
        fn = sum(matrix[i][c] for c in range(len(labels)) if c != i)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        precisions.append(prec)
        recalls.append(rec)
        f1s.append(f1)

    metrics = {
        "Accuracy": round(correct / n, 4),
        "Macro_Precision": round(sum(precisions) / len(labels), 4),
        "Macro_Recall": round(sum(recalls) / len(labels), 4),
        "Macro_F1": round(sum(f1s) / len(labels), 4),
    }
    return {
        "metrics": metrics,
        "confusion_matrix": {"labels": labels, "matrix": matrix},
    }
