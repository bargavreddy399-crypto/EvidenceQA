# EvidenceQA — Testing Report

## Test Environment
- **OS:** Windows 11
- **Hardware:** Intel Core i5-13420H, 16 GB RAM, Intel UHD Graphics (no dedicated GPU)
- **Python:** 3.15.3 (isolated `.venv`, lightweight packages only — no PyTorch/TensorFlow)
- **Node.js:** v26.15.1 (`npm.cmd`)
- **Database:** SQLite (isolated temporary DB created per pytest session)

---

## Automated Test Suite (`tests/`)

Run locally with:
```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

### Separation of Mocked vs Live AI Tests
- **Mocked Tests (`test_mocked_*`):** Run offline with `unittest.mock.patch` to verify consent enforcement, graceful offline fallback, threshold classification rules, and end-to-end DB persistence without fabricating AI results.
- **Live Cloud AI Tests (`test_live_colab_health`):** Clearly marked and automatically skipped unless `EVIDENCEQA_LIVE_COLAB_URL` is set to a running Google Colab inference server.

### Issues Discovered & Fixed During Testing
1. **Windows Application Control blocked `scikit-learn` `_vector_sentinel.pyd`:** Added a mathematically identical pure-Python TF-IDF fallback (lowercase, alphanumeric tokenization, English stop words, sublinear TF, smooth IDF `ln((1+N)/(1+df))+1`, L2 norm, cosine similarity) inside `backend/app/services/retrieval.py` and `ml/retrieval_engine.py`, keeping `scikit-learn` as primary wherever OS policy allows. No Windows security settings were altered.
2. **Pydantic v2 `from_attributes=True` missing on `AnswerItemResponse` & `VerificationItemResponse`:** Caught by `test_mocked_cloud_qa_and_nli_pipeline_happy_path` and fixed in `backend/app/schemas.py`.
3. **PowerShell execution policy blocks `npm.ps1`:** Updated `setup.bat` and `start.bat` to invoke `npm.cmd` cleanly.

### Coverage Summary
| Area | Test File | Cases Covered |
|------|-----------|---------------|
| Auth & Isolation | `tests/test_auth.py` | Registration, duplicate email 409, bcrypt hashing, login, invalid credentials 401, profile update, strict User A/B isolation |
| Documents | `tests/test_documents.py` | Multi-upload TXT/DOCX/PDF, page count tracking, search filter, passage preview, delete, empty TXT rejection, scanned/blank PDF detection, unsupported format error |
| Retrieval | `tests/test_retrieval.py` | TF-IDF & BM25 ranking correctness, score bounds, overlap count, honest score labeling, unrelated query empty results |
| QA & Evaluation | `tests/test_qa_and_verification.py` | Claim builder templates, pure-Python P@K/R@K/MRR/EM/F1/Macro F1/CM metrics, lightweight ask (no fake answers), history CRUD, evaluation JSON import, CSV percentage export, pure-Python PDF 1.4 report export |
| Cloud Integration | `tests/test_cloud_integration.py` | Consent blocking (mocked), offline failure fallback (mocked), happy-path QA+NLI persistence (mocked), threshold decision logic, live Colab health check (skipped when unconfigured) |
| Colab Batch Workflow | `tests/test_colab_batch.py` | AI request JSON export, owner isolation, strict validation (schema/ID/question/passage/substring/prob-sum), offset recovery, SQLite history persistence, idempotent re-import, `cell-009` AST & JSON check |
| Heuristic Extraction & HF Space | `tests/test_sentence_extraction.py` | Sentence offset segmentation (abbreviations/decimals), TF-IDF + BM25 + keyword coverage ranking, unrelated query & missing evidence rejection, lightweight ask honest `'AI verification unavailable'` status, cloud failure fallback retaining heuristic answer, `hf_space/` syntax & bundle check |
| Frontend Build | `frontend/` | `npm.cmd run build` (Vite production bundle) |

### Latest Test Run Summary
- **Backend (`pytest tests -v`):** **23 passed, 1 skipped, 0 failed** (`6.28s`).
- **Frontend (`npm.cmd run build`):** Passed cleanly in `9.30s` (`dist/index.html`, `43.99 kB` CSS, `759.60 kB` JS).
