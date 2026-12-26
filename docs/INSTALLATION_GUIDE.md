# EvidenceQA — Installation & Setup Guide

## Hardware Target
Designed for standard student laptops (e.g., **Intel Core i5-13420H, 16 GB RAM, Intel UHD Graphics, Windows 11**). No GPU, no Docker, and no local PyTorch/TensorFlow required.

## Prerequisites
- **Python 3.10+** (verified on Python 3.15.3)
- **Node.js 18+ LTS** (verified on Node v26.15.1)

> **Windows PowerShell Note:** If `npm` shows an execution policy error (`npm.ps1 cannot be loaded`), use `npm.cmd` instead. No Windows security settings need to be changed.

---

## Option A: Automatic Setup (Recommended)
1. Open the `EvidenceQA` folder in File Explorer.
2. Double-click **`setup.bat`**.
3. Wait for Python virtual environment creation, lightweight backend package installation, SQLite initialization, and frontend package installation.
4. Double-click **`start.bat`** to start both servers and open `http://localhost:5173`.

---

## Option B: Manual Setup (Step-by-Step)

### 1. Backend
```powershell
cd C:\Users\barga\OneDrive\Documents\Desktop\EvidenceQA
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe scripts\init_db.py
```

### 2. Frontend
```powershell
cd frontend
npm.cmd install
```

### 3. Run Both Servers
Terminal 1 (Backend):
```powershell
cd backend
..\.venv\Scripts\python.exe run.py
```
Terminal 2 (Frontend):
```powershell
cd frontend
npm.cmd run dev
```

### 4. Verify Health
- Open `http://127.0.0.1:8000/api/health` → should return `{"status": "ok", ...}`.
- Open `http://127.0.0.1:8000/docs` → interactive FastAPI Swagger documentation.
- Open `http://localhost:5173` → EvidenceQA web interface.

---

## Database Initialization & Migration
- **Initialize fresh database:** `.\.venv\Scripts\python.exe scripts\init_db.py`
- **Check schema drift / verify columns:** `.\.venv\Scripts\python.exe scripts\migrate_db.py`
