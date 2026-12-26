# Google Colab Integration Guide (Cloud AI Mode)

EvidenceQA keeps your laptop lightweight by offloading heavy Transformer inference to **Google Colab** (free tier T4 GPU).

## Privacy Guarantee
- Your documents **never** leave your computer in Lightweight Mode.
- Even after pasting a Colab URL, EvidenceQA **blocks** external calls until you explicitly check **Explicit Privacy Consent** in Settings.
- Only the top retrieved passages (never your full document archive) are transmitted to your Colab server.
- Your `X-API-Key` is stored server-side only and is **never** sent to frontend JavaScript.

---

## Step-by-Step Setup

1. Go to [Google Colab](https://colab.research.google.com/).
2. Upload **`notebooks/EvidenceQA_Colab_Inference_Server.ipynb`**.
3. Switch accelerator to GPU:
   - **Runtime → Change runtime type → Hardware accelerator: T4 GPU → Save**.
4. Create a free account at [ngrok](https://ngrok.com/) and copy your authtoken from the dashboard.
5. Run cells 1 through 6 in order:
   - Cell 3 downloads `bert-large-uncased-whole-word-masking-finetuned-squad` and `cross-encoder/nli-deberta-v3-base` **inside Colab** (not your laptop).
   - Cell 5 prints a freshly generated **`API_KEY`**. Copy it.
   - Cell 6 asks for your ngrok authtoken and prints a **`PUBLIC HTTPS URL`** like `https://abcd-1234.ngrok-free.app`. Copy it.
6. In the local EvidenceQA web app:
   - Go to **Settings**.
   - Check **Explicit Privacy Consent**.
   - Select **Cloud AI Mode (Colab)**.
   - Paste the **Colab Public URL** and **API Key**.
   - Click **Save Settings**.
   - Click **Test Connection** — you should see `Status: connected`.

## When Colab Disconnects
Google Colab sessions automatically expire after inactivity or ~12 hours. If it disconnects:
- EvidenceQA **continues working** in Lightweight Mode with TF-IDF and BM25.
- An honest `disconnected` status is shown — no answers or verification labels are fabricated.
- Re-run Cell 6 in Colab and update the new URL in Settings.
