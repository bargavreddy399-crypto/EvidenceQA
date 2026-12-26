# EvidenceQA — REST API Documentation

Base URL: `http://127.0.0.1:8000`
Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs`

All endpoints except `/api/health`, `/api/auth/register`, and `/api/auth/login` require the header:
```http
Authorization: Bearer <jwt_access_token>
```

---

## System
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/health` | No | Local backend health check and supported formats. |

## Authentication (`/api/auth`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/auth/register` | No | Register a new user, hash password with `bcrypt`, return JWT. |
| `POST` | `/api/auth/login` | No | Validate credentials and return JWT bearer token. |
| `POST` | `/api/auth/logout` | Yes | Record logout activity event. |
| `GET` | `/api/auth/me` | Yes | Return authenticated user profile. |
| `PUT` | `/api/auth/profile` | Yes | Update full name, institution, and bio. |
| `PUT` | `/api/auth/password` | Yes | Verify current password and update bcrypt hash. |

## Documents (`/api/documents`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/documents/upload` | Yes | Multipart upload for one or more PDF/DOCX/TXT files (max 5 MB each). |
| `POST` | `/api/documents/text` | Yes | Save pasted raw text and segment into passages. |
| `GET` | `/api/documents?q=&file_type=` | Yes | List and search current user's documents. |
| `GET` | `/api/documents/{id}` | Yes | Get full document text and segmented passages (owner only). |
| `DELETE` | `/api/documents/{id}` | Yes | Delete document, passages, and stored file (owner only). |

## Retrieval (`/api/retrieval`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/retrieval/search` | Yes | Run `tfidf`, `bm25`, or `both` side-by-side comparison. Returns ranked passages, scores, matched terms, execution time, and overlap. |

## Question Answering (`/api/qa`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/qa/ask` | Yes | Full pipeline: retrieve locally; if Cloud AI Mode + consent enabled, extract BERT answer span and verify with MNLI. |
| `GET` | `/api/qa/history?q=` | Yes | List current user's question history. |
| `GET` | `/api/qa/history/{id}` | Yes | Fetch saved question with retrieved passages, answers, and verification. |
| `DELETE` | `/api/qa/history/{id}` | Yes | Delete a question and cascade-delete dependent rows. |

## Evidence Verification (`/api/verification`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/verification/claim` | Yes | Retrieve candidate evidence passages for an independent claim and run MNLI verification (when Cloud AI is active). |
| `GET` | `/api/verification/history` | Yes | List current user's verification results. |
| `DELETE` | `/api/verification/{id}` | Yes | Delete a verification record. |

## Research Evaluation (`/api/evaluation`)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/evaluation` | Yes | List imported Colab evaluation runs. |
| `POST` | `/api/evaluation/import` | Yes | Import real JSON evaluation output from Colab notebooks. |
| `GET` | `/api/evaluation/export/json` | Yes | Download all saved evaluation runs as JSON. |
| `GET` | `/api/evaluation/export/csv` | Yes | Download flattened metrics table as CSV. |
| `DELETE` | `/api/evaluation/{id}` | Yes | Delete an evaluation run. |

## Analytics & Settings
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/analytics/dashboard` | Yes | User KPI counts, retriever usage, average latency, verification breakdown, recent activity. |
| `GET` | `/api/settings` | Yes | Get user settings (API key masked as `has_cloud_api_key`). |
| `PUT` | `/api/settings` | Yes | Update operating mode, privacy consent, Colab URL/API key, default retriever, thresholds, theme. |
| `GET` | `/api/settings/cloud-health` | Yes | Ping the configured Google Colab `/health` endpoint server-side. |
