# EvidenceQA — Algorithm Explanations (Simple English)

---

## 1. TF-IDF + Cosine Similarity

**What it does:** Scores how closely a passage matches a question based on *important* words (rare across the whole document collection, frequent in the passage).

**Steps implemented in `backend/app/services/retrieval.py`:**
1. Convert all text to lowercase.
2. Split into alphanumeric tokens (`[a-zA-Z0-9]+`).
3. Remove common English stop-words (`the`, `is`, `and`, etc.).
4. **Sublinear Term Frequency (TF):**
   $$\text{tf}_{\text{sub}}(t, d) = 1 + \ln(\text{count}(t, d))$$
   Prevents a word repeated 20 times from dominating 20x more than a word appearing once.
5. **Inverse Document Frequency (IDF):** Gives higher weight to rare, informative terms.
6. **L2 Normalization:** Scales every document vector to unit length 1 so long and short passages are compared fairly.
7. **Cosine Similarity:** Measures the angle between query vector $\vec{q}$ and passage vector $\vec{d}$:
   $$\text{sim}(\vec{q}, \vec{d}) = \frac{\vec{q} \cdot \vec{d}}{\|\vec{q}\|_2 \|\vec{d}\|_2} \in [0, 1]$$

> **Important:** A cosine similarity of `0.42` is a lexical overlap measure, **not** a "42% AI confidence" score.

---

## 2. Okapi BM25 (`k1 = 1.5`, `b = 0.75`)

**What it does:** A classic, stronger probabilistic ranking formula used by modern search engines (like Elasticsearch and Lucene).

**Formula implemented independently:**
$$\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f(t, d) \cdot (k_1 + 1)}{f(t, d) + k_1 \cdot \left(1 - b + b \cdot \frac{|d|}{\text{avgdl}}\right)}$$

Where:
- $f(t, d)$: term frequency of word $t$ in passage $d$.
- $|d|$: token length of passage $d$; $\text{avgdl}$: average passage length in the corpus.
- $k_1 = 1.5$: controls term-frequency saturation (extra repeats add diminishing returns).
- $b = 0.75$: controls document length normalization (0 = ignore length, 1 = full normalization).
- $\text{IDF}(t) = \ln\left(1 + \frac{N - n(t) + 0.5}{n(t) + 0.5}\right)$: smoothed non-negative inverse document frequency.

---

## 3. BERT Extractive Question Answering (SQuAD)

**Model:** `bert-large-uncased-whole-word-masking-finetuned-squad` (hosted in Google Colab).

**How it works:**
- BERT receives `[CLS] question [SEP] passage [SEP]`.
- Two lightweight linear heads predict a **start logit** and an **end logit** for every token in the passage.
- The softmax converts logits into probabilities. The model chooses the valid span $(i, j)$ with $i \le j$ maximizing $P_{\text{start}}(i) \cdot P_{\text{end}}(j)$.
- Because it **extracts** an exact substring directly from the source text, it cannot invent words that do not exist in the passage.
- **Limitation:** It can still select the *wrong* span from an irrelevant passage — which is why we add Evidence Verification!

---

## 4. Claim Construction (`claim_builder.py`)

NLI models expect two sentences: a **premise** (evidence passage) and a **hypothesis** (declarative statement). Our rule-based builder converts `(question, extracted_answer)` into a clear factual statement:
- `"Who invented the World Wide Web?"` + `"Tim Berners-Lee"` → `"Tim Berners-Lee invented the World Wide Web."`
- `"What is BERT?"` + `"a bidirectional Transformer"` → `"BERT is a bidirectional Transformer."`
- `"When was the Transformer introduced?"` + `"2017"` → `"The Transformer introduced was 2017."` (or fallback explicit pairing for complex phrasing).

---

## 5. Natural Language Inference (MNLI) Hallucination Detection

**Model:** `cross-encoder/nli-deberta-v3-base` (hosted in Google Colab).

Given `(evidence_passage, claim)`, the cross-encoder outputs three probabilities summing to `1.0`:
- **Entailment ($p_e$):** evidence clearly implies the claim.
- **Contradiction ($p_c$):** evidence directly disagrees with the claim.
- **Neutral ($p_n$):** evidence does not give enough information to decide.

**Configurable Decision Rule:**
- If $p_e \ge T_e$ **and** $(p_e - p_c) \ge M$ → **`SUPPORTED`** (Green)
- Else if $p_c \ge T_c$ **and** $(p_c - p_e) \ge M$ → **`CONTRADICTED`** (Red)
- Else → **`INSUFFICIENT_EVIDENCE`** (Orange)

Default starting values: $T_e = 0.60$, $T_c = 0.60$, $M = 0.10$. These **must be validated and tuned** on a labeled development split (e.g., FEVER or MNLI dev) rather than assumed optimal.

---

## 6. Lightweight Heuristic Sentence Extraction (`sentence_extractor.py`)

When remote Transformer QA is offline (Lightweight Mode), EvidenceQA still helps users quickly locate the most relevant **original sentence** without fabricating text or installing heavy models:

1. **Sentence Segmentation:** Splits the top retrieved passages on `.`, `!`, `?` while avoiding false splits on abbreviations (`Dr.`, `et al.`, `e.g.`) and decimal numbers (`1.5`, `0.75`). Exact character offsets are preserved so the UI highlights the exact sentence in its source passage.
2. **Three Lexical Signals per Sentence:**
   - **TF-IDF cosine similarity** (`0–1`)
   - **Normalized Okapi BM25 score** (`raw_bm25 / max_bm25`, `0–1`)
   - **Question keyword coverage** (`|query_terms ∩ sentence_terms| / |query_terms|`, `0–1`)
3. **Combined Heuristic Relevance Score:**
   $$\text{Score} = 0.35 \cdot \text{TF-IDF} + 0.35 \cdot \text{BM25}_{\text{norm}} + 0.30 \cdot \text{Coverage}$$
4. **Honesty Rule:** Sentences with zero overlapping non-stop-word terms are strictly excluded. This output is clearly badged **`Heuristic Extraction (Non-AI)`** and never presented as AI confidence.
