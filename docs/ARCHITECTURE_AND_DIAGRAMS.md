# EvidenceQA — Architecture & UML Diagrams

All diagrams use Mermaid syntax so they render automatically in GitHub, VS Code, Obsidian, and Markdown viewers.

---

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph LocalLaptop["Local Laptop (Windows 11, i5 / 16GB RAM, No GPU Required)"]
        UI["React 18 + Vite + Tailwind UI<br/>(localhost:5173)"]
        API["FastAPI Backend<br/>(127.0.0.1:8000)"]
        DB[("SQLite Database<br/>10 Normalized Tables")]
        FS["Local File Storage<br/>(uploads/user_*)"]
        RET["Lightweight Retrieval Engine<br/>TF-IDF (scikit-learn) & Okapi BM25"]
        CB["Claim Builder<br/>(Q + A -> Declarative Claim)"]
    end

    subgraph CloudColab["Optional Google Colab (GPU - Explicit Consent Only)"]
        TUNNEL["HTTPS Tunnel (ngrok)<br/>X-API-Key Protected"]
        CSRV["Colab FastAPI Server"]
        BERT["BERT SQuAD Extractive QA"]
        NLI["DeBERTa-v3 MNLI Verifier"]
    end

    UI <-->|"REST JSON + JWT Bearer"| API
    API <--> DB
    API <--> FS
    API --> RET
    API --> CB
    API -.->|"Only if Cloud Mode + Consent ON"| TUNNEL
    TUNNEL --> CSRV
    CSRV --> BERT
    CSRV --> NLI
```

---

## 2. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--|| USER_SETTINGS : has
    USERS ||--o{ DOCUMENTS : owns
    USERS ||--o{ QUESTIONS : asks
    USERS ||--o{ VERIFICATION_RESULTS : verifies
    USERS ||--o{ EVALUATION_RESULTS : imports
    USERS ||--o{ ACTIVITY_HISTORY : logs
    DOCUMENTS ||--o{ PASSAGES : segmented_into
    QUESTIONS ||--o{ RETRIEVAL_RESULTS : produces
    PASSAGES ||--o{ RETRIEVAL_RESULTS : ranked_in
    DOCUMENTS ||--o{ RETRIEVAL_RESULTS : referenced_by
    QUESTIONS ||--o{ ANSWERS : yields
    PASSAGES ||--o{ ANSWERS : source_of
    QUESTIONS ||--o{ VERIFICATION_RESULTS : checked_by
    ANSWERS ||--o{ VERIFICATION_RESULTS : verified_as
    PASSAGES ||--o{ VERIFICATION_RESULTS : evidence_for

    USERS {
        int id PK
        string full_name
        string email UK
        string password_hash
        string role
        string institution
        datetime created_at
    }
    USER_SETTINGS {
        int id PK
        int user_id FK
        string operating_mode
        bool cloud_ai_consent
        string cloud_base_url
        string cloud_api_key
        string default_retriever
        int top_k
        float entailment_threshold
        float contradiction_threshold
        float min_margin
        string theme
    }
    DOCUMENTS {
        int id PK
        int user_id FK
        string title
        string original_filename
        string file_type
        int word_count
        int page_count
        int passage_count
        text content_text
    }
    PASSAGES {
        int id PK
        int document_id FK
        int user_id FK
        int passage_index
        int page_number
        text text
        int word_count
    }
    QUESTIONS {
        int id PK
        int user_id FK
        text question_text
        string retriever_used
        string mode_used
        float execution_time_ms
        string status
    }
    RETRIEVAL_RESULTS {
        int id PK
        int question_id FK
        int passage_id FK
        int document_id FK
        string algorithm
        int rank_position
        float score
    }
    ANSWERS {
        int id PK
        int question_id FK
        int passage_id FK
        text answer_text
        int start_char
        int end_char
        float model_confidence
        bool is_best
    }
    VERIFICATION_RESULTS {
        int id PK
        int user_id FK
        int question_id FK
        int answer_id FK
        text claim_text
        string label
        float entailment_prob
        float contradiction_prob
        float neutral_prob
    }
    EVALUATION_RESULTS {
        int id PK
        int user_id FK
        string run_name
        string dataset_name
        string category
        text metrics_json
        text confusion_matrix_json
    }
    ACTIVITY_HISTORY {
        int id PK
        int user_id FK
        string action_type
        text description
        datetime created_at
    }
```

---

## 3. Data Flow Diagram (DFD Level 1)

```mermaid
flowchart LR
    U["User"] -->|"1. Register / Login"| AUTH["Auth Service<br/>(bcrypt + JWT)"]
    AUTH -->|"JWT Token"| U
    U -->|"2. Upload PDF/DOCX/TXT/Text"| ING["Document Processor<br/>(Clean + Segment)"]
    ING -->|"Passages"| DB[("SQLite DB")]
    U -->|"3. Question / Claim"| RET["TF-IDF & BM25<br/>Retrieval"]
    DB -->|"User Passages"| RET
    RET -->|"Top-K Passages"| QA["Cloud BERT QA<br/>(Optional Colab)"]
    QA -->|"Exact Span + Score"| CB["Claim Builder"]
    CB -->|"Factual Claim"| NLI["Cloud MNLI Verifier<br/>(Optional Colab)"]
    NLI -->|"SUPPORTED / CONTRADICTED / INSUFFICIENT"| UI["Frontend Results & History"]
    RET -->|"Ranked Passages (Lightweight Mode)"| UI
```

---

## 4. Use Case Diagram

```mermaid
flowchart LR
    Actor["Student / Researcher"]
    Actor --- UC1(["Register / Login / Profile"])
    Actor --- UC2(["Upload & Manage Documents"])
    Actor --- UC3(["Search & Compare TF-IDF vs BM25"])
    Actor --- UC4(["Ask Questions (Lightweight / Cloud)"])
    Actor --- UC5(["Verify Independent Claims"])
    Actor --- UC6(["Review Question History"])
    Actor --- UC7(["Import & Export Research Evaluations"])
    Actor --- UC8(["Configure Cloud Mode & Thresholds"])
```

---

## 5. Sequence Diagram (Cloud AI Question Answering Flow)

```mermaid
sequenceDiagram
    actor User
    participant FE as React Frontend
    participant BE as FastAPI Backend
    participant DB as SQLite DB
    participant RET as TF-IDF / BM25
    participant Colab as Colab GPU Server

    User->>FE: Submit question + select retriever
    FE->>BE: POST /api/qa/ask (JWT Bearer)
    BE->>DB: Load user settings & passages
    BE->>RET: Rank passages locally
    RET-->>BE: Top-K scored passages
    alt Cloud Mode + Consent Enabled
        BE->>Colab: POST /qa/extract (X-API-Key)
        Colab-->>BE: Candidate spans + confidences
        BE->>BE: Build declarative claim from Q + best A
        BE->>Colab: POST /nli/verify (X-API-Key)
        Colab-->>BE: Entailment / Contradiction / Neutral probs
        BE->>BE: Apply configurable thresholds
    else Lightweight Mode or Cloud Offline
        BE-->>BE: Skip AI call, never fabricate verdict
    end
    BE->>DB: Save Question, RetrievalResults, Answers, Verification
    BE-->>FE: Complete structured JSON response
    FE-->>User: Render highlighted span, badge, passages
```

---

## 6. Activity Diagram

```mermaid
flowchart TD
    Start(["Start"]) --> Login{"Authenticated?"}
    Login -->|No| Auth["Register / Login"] --> Login
    Login -->|Yes| Upload{"Documents Uploaded?"}
    Upload -->|No| Ingest["Upload PDF/DOCX/TXT or Paste Text"] --> Clean["Extract, Clean & Segment Passages"] --> Ask
    Upload -->|Yes| Ask["Enter Question or Claim"]
    Ask --> Retrieve["Run TF-IDF and/or Okapi BM25"]
    Retrieve --> Match{"Any Matching Passages?"}
    Match -->|No| NoMatch["Show Honest 'No Relevant Passages'"] --> End(["End"])
    Match -->|Yes| Cloud{"Cloud Mode + Consent + Reachable?"}
    Cloud -->|No| Light["Show Ranked Passages & Keywords Only"] --> End
    Cloud -->|Yes| QA["Extract Answer via BERT QA"]
    QA --> Claim["Build Claim (Q + A)"]
    Claim --> Verify["Run MNLI Verification & Apply Thresholds"]
    Verify --> Show["Display Verdict Badge, Probabilities & Highlighted Span"]
    Show --> Save["Persist to SQLite History"] --> End
```
