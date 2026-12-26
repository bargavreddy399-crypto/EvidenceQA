# Research Evaluation Guide

All dataset downloads and heavy Transformer evaluations run **exclusively inside Google Colab** (`notebooks/EvidenceQA_Research_Evaluation.ipynb`). No benchmark numbers are hardcoded in EvidenceQA.

---

## 1. Datasets
- **SQuAD v1.1 (`rajpurkar/squad` validation split):** Evaluates passage retrieval (TF-IDF vs BM25) and extractive QA (Gold context vs BM25 Top-1 retrieved context).
- **FEVER / MNLI (`nyu-mll/multi_nli` validation_matched or FEVER dev JSONL):** Evaluates 3-class evidence verification (`SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`).

---

## 2. Metrics Defined
### Retrieval
- **Precision@K:** Fraction of top-K retrieved passages that are relevant.
- **Recall@1 / Recall@5 / Recall@10:** Fraction of queries where the relevant gold passage appears in top 1, 5, or 10.
- **Mean Reciprocal Rank (MRR):** $\frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$.

### Extractive QA
- **Exact Match (EM):** `1.0` if normalized predicted answer equals normalized gold answer, else `0.0` (punctuation, articles `a/an/the`, and extra whitespace removed per official SQuAD rules).
- **Token-Level F1:** Harmonic mean of token precision and token recall between predicted and gold answers.

### Evidence Verification
- **Accuracy:** Total correct labels divided by total examples.
- **Macro Precision / Macro Recall / Macro F1:** Unweighted average across the 3 classes so rare classes matter equally.
- **Confusion Matrix:** $3 \times 3$ table comparing true labels (rows) vs predicted labels (columns).

---

## 3. Validating NLI Thresholds Empirically
Instead of guessing `entailment_threshold = 0.60`, run a small grid search on your **development split** (not your final test split):
- Try $T_e, T_c \in \{0.50, 0.55, 0.60, 0.65, 0.70, 0.75\}$ and margin $M \in \{0.05, 0.10, 0.15\}$.
- Pick the combination maximizing **Macro F1** (or minimizing false `SUPPORTED` errors on hallucinated/contradicted claims, if safety is prioritized).
- Report the chosen thresholds transparently alongside the untouched test-split results.

---

## 4. Importing Results into EvidenceQA
1. Run all cells in `notebooks/EvidenceQA_Research_Evaluation.ipynb`.
2. Download the generated **`evidenceqa_eval_results.json`**.
3. Open EvidenceQA → **Research Analytics** → **Import Colab JSON**.
4. Inspect generated bar charts, confusion matrix, and export CSV/JSON for your thesis or paper.
