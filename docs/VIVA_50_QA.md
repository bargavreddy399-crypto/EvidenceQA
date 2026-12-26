# 50 Viva Questions & Simple Answers — EvidenceQA

### Basics & Overview
1. **What is the title of your project?**
   Retrieval-Augmented Extractive Question Answering with Evidence-Based Hallucination Detection (EvidenceQA).
2. **Why did you choose this project?**
   To solve AI hallucination in document QA while keeping the system affordable and runnable on a normal student laptop without paid APIs or heavy local GPUs.
3. **What is Retrieval-Augmented QA?**
   Instead of answering purely from memory, the system first *retrieves* relevant passages from your uploaded documents and then *extracts* the answer only from those passages.
4. **What is the difference between Extractive QA and Generative QA?**
   Extractive QA copies an exact span of words from the source text. Generative QA writes brand-new sentences, which can sound fluent even when factually wrong.
5. **What is hallucination in AI?**
   When a model outputs a claim that sounds confident and plausible but is either unsupported by or contradicts the actual source evidence.
6. **Why does your project have two modes (Lightweight and Cloud AI)?**
   So authentication, document management, TF-IDF, BM25, and history run fast locally with low RAM, while heavy BERT and NLI models run on free Google Colab GPUs only when requested.

### Frontend & UI
7. **Which frontend technologies did you use?**
   React 18, Vite, Tailwind CSS, React Router v6, Lucide React icons, and Recharts.
8. **Why Vite instead of Create React App?**
   Vite uses native ES modules for much faster startup, instant hot reload, and smaller production builds.
9. **How do you protect frontend pages from unauthenticated users?**
   A `ProtectedRoute` wrapper checks `AuthContext`; unauthenticated users are redirected to `/login`.
10. **How did you implement dark mode?**
    Tailwind's `class` strategy toggles a `dark` class on `<html>` and persists the preference in `localStorage` and user settings.
11. **How do you prevent XSS when highlighting keywords?**
    `HighlightedText.jsx` splits text and renders safe React `<mark>` JSX elements without using `dangerouslySetInnerHTML`.

### Backend, Database & Security
12. **Why FastAPI for the backend?**
    It is fast, supports automatic Pydantic v2 validation, generates interactive Swagger docs (`/docs`), and works naturally with Python ML libraries.
13. **Which database do you use and why?**
    SQLite via SQLAlchemy ORM because it is lightweight, serverless, requires zero setup on Windows, and supports foreign keys (`PRAGMA foreign_keys=ON`).
14. **How many normalized tables are in your database?**
    Ten: `users`, `user_settings`, `documents`, `passages`, `questions`, `retrieval_results`, `answers`, `verification_results`, `evaluation_results`, and `activity_history`.
15. **How are passwords stored?**
    As salted `bcrypt` hashes (cost factor 12). Plaintext passwords are never stored or logged.
16. **How does JWT authentication work?**
    On login, the server signs a token containing the user ID and expiry using HS256. The client sends `Authorization: Bearer <token>` on protected requests, and the backend verifies it.
17. **How do you guarantee User A cannot read User B's documents?**
    Every database query filters by `user_id == current_user.id`, returning HTTP 404 if another user tries to access someone else's document or history ID.
18. **How do you protect the Cloud AI API key?**
    It is stored only on the backend (database/`.env`), never sent to the browser (API returns only `has_cloud_api_key: true/false`), and sent via `X-API-Key` header server-to-server.
19. **What stops private documents from being leaked externally?**
    Cloud AI calls are blocked unless the user explicitly checks **Explicit Privacy Consent** in Settings, and even then only the top retrieved passages are transmitted.

### Document Processing
20. **Which document formats are supported?**
    PDF (`pypdf`), DOCX (`python-docx`), TXT (UTF-8/cp1252/latin-1 fallback), and pasted raw text, up to 5 MB each.
21. **What happens if a user uploads a scanned image-only PDF?**
    `pypdf` extracts fewer than 15 characters, so EvidenceQA throws a clear error explaining that it appears to be a scanned PDF and requires OCR first.
22. **Why do you segment documents into passages?**
    Transformer models like BERT have a 512-token input limit, and shorter passages improve retrieval precision and citation accuracy.
23. **What is passage overlap and why use it?**
    Repeating the last sentence between adjacent passages prevents splitting an important answer across a passage boundary.

### Information Retrieval
24. **What preprocessing steps are used in TF-IDF?**
    Lowercase conversion, alphanumeric tokenization, English stop-word removal, sublinear TF (`1 + log(tf)`), and L2 normalization.
25. **Why sublinear term frequency?**
    So a term occurring 10 times is weighted more than once, but not 10x more—preventing repetition spam from dominating scores.
26. **What is Cosine Similarity?**
    The dot product of two L2-normalized vectors, returning a value between `0` and `1` representing lexical overlap direction.
27. **What are `k1` and `b` in Okapi BM25?**
    `k1 = 1.5` controls term-frequency saturation; `b = 0.75` controls passage-length normalization.
28. **How is BM25 generally better than basic TF-IDF?**
    BM25 explicitly saturates high term frequencies and smoothly penalizes very long passages relative to average corpus length (`avgdl`).
29. **Why do you NOT show retrieval scores as percentage confidence?**
    Because a BM25 score is unbounded and TF-IDF cosine is a word-overlap metric — neither represents the probability that an answer is correct.
30. **What is Jaccard overlap in your Retrieval Comparison page?**
    `|TF-IDF ∩ BM25| / |TF-IDF ∪ BM25|`, measuring how much the two algorithms agree on the top-K passage set.

### BERT Extractive QA
31. **Which model do you use for extractive QA?**
    `bert-large-uncased-whole-word-masking-finetuned-squad`, loaded in Google Colab.
32. **How does BERT choose the answer span?**
    It computes start and end token probabilities over the passage and picks the valid `(start, end)` pair with the highest combined probability.
33. **What is `model_confidence`?**
    The actual probability score returned by the Hugging Face QA pipeline for the extracted span.
34. **What if the question has multiple candidate passages?**
    BERT runs on the top retrieved passages (up to 5) and EvidenceQA selects the highest-confidence span while recording the source document and page number.
35. **Can BERT QA hallucinate?**
    It cannot invent new words outside the passage, but it can still pick a wrong or misleading span if the passage lacks the real answer.

### Hallucination Detection (NLI)
36. **What is Natural Language Inference (NLI)?**
    Determining whether a *hypothesis* (claim) is entailed by, contradicted by, or neutral with respect to a *premise* (evidence passage).
37. **Which NLI model do you use?**
    `cross-encoder/nli-deberta-v3-base`, pretrained on MNLI.
38. **Why convert the question and answer into a declarative claim?**
    NLI models are trained on pairs of statements (`premise`, `hypothesis`), not questions. Turning `(Q, A)` into a factual sentence matches the model's training format.
39. **What are the three verification labels?**
    `SUPPORTED` (green), `CONTRADICTED` (red), and `INSUFFICIENT_EVIDENCE` (orange).
40. **How do verification thresholds work?**
    A claim is `SUPPORTED` only if entailment ≥ `entailment_threshold` and exceeds contradiction by at least `min_margin` (similarly for `CONTRADICTED`); otherwise it defaults cautiously to `INSUFFICIENT_EVIDENCE`.
41. **Why should thresholds be validated on a dev split?**
    To avoid arbitrary magic numbers and to optimize the trade-off between precision, recall, and Macro F1 on labeled data before evaluating the test split.
42. **What is Independent Claim Verification?**
    A feature where users enter any statement directly (without asking a question) to check whether their uploaded documents support or contradict it.

### Research Evaluation & Testing
43. **Which benchmark datasets are in your evaluation notebook?**
    SQuAD v1.1 (retrieval + extractive QA) and MNLI / FEVER schema (3-class verification).
44. **What is Mean Reciprocal Rank (MRR)?**
    The average of `1 / rank` of the first relevant passage across all queries. Higher MRR means the right passage appears closer to rank #1.
45. **What is the difference between Exact Match (EM) and F1 in SQuAD?**
    EM checks strict normalized string equality (0 or 1). F1 measures partial word overlap (harmonic mean of precision and recall).
46. **Why use Macro F1 for verification?**
    Macro F1 gives equal weight to all 3 classes so good accuracy on one frequent class cannot hide poor performance on another.
47. **What is a Confusion Matrix?**
    A table with true labels on rows and predicted labels on columns showing exactly which classes get confused with each other.
48. **Did you hardcode any evaluation numbers in the app or confuse MNLI with FEVER?**
    No. Research Analytics starts empty and only plots real JSON results imported from Google Colab. Preliminary verification runs explicitly note they were evaluated on **MNLI (`validation_matched`)** mapped to EvidenceQA's 3-label schema — **not** the actual FEVER dataset.
49. **How did you test Cloud AI failure without paying for servers?**
    Unit tests mock `call_remote_qa` / `call_remote_nli` to verify consent blocking, offline fallback (retaining heuristic extraction with `'AI verification unavailable'`), and threshold logic, while live Colab tests are separated and skipped unless `EVIDENCEQA_LIVE_COLAB_URL` is set.
50. **How do you run real BERT QA & NLI reliably during a live demo without ngrok tunnels dropping?**
    Using **Colab Batch Mode**: click **Export AI Request** to download the question and retrieved passages as JSON, run the single Colab cell with your already-loaded models, and click **Import AI Results**. The backend strictly validates question text, `passage_id`, exact substring grounding, and NLI probability sum before saving to SQLite. If Colab is offline, Lightweight Mode keeps working honestly.
