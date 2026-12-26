import React from 'react'
import { Link } from 'react-router-dom'
import {
  ShieldCheck,
  Search,
  FileText,
  Cpu,
  Cloud,
  GitCompare,
  ArrowRight,
  CheckCircle2,
  Sun,
  Moon,
  BarChart3,
} from 'lucide-react'
import { useTheme } from '../context/ThemeContext'
import { useAuth } from '../context/AuthContext'

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme()
  const { isAuthenticated } = useAuth()

  const features = [
    {
      icon: FileText,
      title: 'Multi-Format Document Ingestion',
      desc: 'Upload PDF, DOCX, TXT, or pasted text up to 5 MB each. Automatic text extraction, preprocessing, page tracking, and passage segmentation.',
    },
    {
      icon: Search,
      title: 'Independent TF-IDF & Okapi BM25',
      desc: 'Run scikit-learn TF-IDF (sublinear TF, L2 norm, cosine similarity) and Okapi BM25 (k1=1.5, b=0.75) side by side with keyword highlighting.',
    },
    {
      icon: Cpu,
      title: 'Lightweight Local Execution',
      desc: 'Runs cleanly on standard laptops with zero PyTorch/TensorFlow installs, zero Docker, and zero paid APIs. Fast SQLite persistence.',
    },
    {
      icon: Cloud,
      title: 'SQuAD BERT Extractive QA (Colab)',
      desc: 'Optional secure Cloud AI Mode extracts exact answer spans from retrieved passages with true transformer confidence via Google Colab.',
    },
    {
      icon: ShieldCheck,
      title: 'MNLI Hallucination Detection',
      desc: 'Converts Q+A into declarative claims and verifies against evidence via NLI into SUPPORTED, CONTRADICTED, or INSUFFICIENT EVIDENCE.',
    },
    {
      icon: BarChart3,
      title: 'Research Evaluation & Exports',
      desc: 'Executable Colab notebooks for SQuAD v1.1 and FEVER evaluation (P@K, R@K, MRR, EM, F1, Macro F1, confusion matrix) with CSV/JSON exports.',
    },
  ]

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur-md dark:border-navy-800 dark:bg-navy-900/90">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white font-bold shadow-sm">
              EQ
            </div>
            <span className="text-lg font-bold tracking-tight text-navy-900 dark:text-white">
              EvidenceQA
            </span>
          </Link>

          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-300 dark:hover:bg-navy-800"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
            </button>
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn-primary">
                Open Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary hidden sm:inline-flex">
                  Sign In
                </Link>
                <Link to="/register" className="btn-primary">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-b from-navy-900 via-navy-900 to-navy-950 text-white">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3.5 py-1 text-xs font-medium text-indigo-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              B.Tech Final-Year Major Project
            </div>
            <h1 className="mt-6 text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl leading-tight">
              Retrieval-Augmented Extractive QA with Evidence Verification
            </h1>
            <p className="mt-6 text-lg text-slate-300 leading-relaxed max-w-2xl">
              EvidenceQA retrieves relevant passages with TF-IDF and Okapi BM25, extracts exact
              source-grounded answers using BERT, and flags unsupported claims with Natural Language
              Inference — keeping your laptop fast and private.
            </p>
            <div className="mt-8 flex flex-wrap gap-3.5">
              <Link
                to={isAuthenticated ? '/dashboard' : '/register'}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-lg hover:bg-indigo-500 transition-colors"
              >
                {isAuthenticated ? 'Go to Dashboard' : 'Create Free Account'}
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to={isAuthenticated ? '/about' : '/login'}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-600 bg-navy-800/70 px-6 py-3 text-sm font-semibold text-slate-100 hover:bg-navy-800 transition-colors"
              >
                {isAuthenticated ? 'Explore Architecture' : 'Sign In'}
              </Link>
            </div>
          </div>

          {/* Pipeline preview */}
          <div className="mt-14 grid grid-cols-1 gap-3 sm:grid-cols-4">
            {[
              { step: '01', label: 'Ingest Documents', sub: 'PDF / DOCX / TXT / Text' },
              { step: '02', label: 'Rank Passages', sub: 'TF-IDF & Okapi BM25' },
              { step: '03', label: 'Extract Answer', sub: 'SQuAD BERT (Colab)' },
              { step: '04', label: 'Verify Claim', sub: 'MNLI Evidence Check' },
            ].map((item) => (
              <div
                key={item.step}
                className="rounded-xl border border-slate-700/70 bg-navy-800/50 p-4 backdrop-blur"
              >
                <div className="text-xs font-mono font-semibold text-indigo-300">STEP {item.step}</div>
                <div className="mt-1 text-base font-semibold text-white">{item.label}</div>
                <div className="mt-0.5 text-xs text-slate-400">{item.sub}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <h2 className="text-3xl font-bold tracking-tight text-navy-900 dark:text-white">
            Built for Transparency, Accuracy &amp; Low Resource Usage
          </h2>
          <p className="mt-3 text-slate-600 dark:text-slate-400">
            Every score is labeled honestly — lexical retrieval scores are never disguised as AI
            confidence, and verification verdicts never fabricate predictions when cloud inference is offline.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
          {features.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="card p-6 hover:border-indigo-300 dark:hover:border-indigo-700 transition-colors">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="mt-4 text-lg font-semibold text-navy-900 dark:text-white">{title}</h3>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Dual Mode Section */}
      <section className="border-y border-slate-200 bg-white dark:border-navy-800 dark:bg-navy-900/50">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            <div className="card p-6">
              <div className="flex items-center gap-2.5 text-navy-900 dark:text-white font-bold text-lg">
                <Cpu className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                Lightweight Local Mode
              </div>
              <ul className="mt-4 space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
                {[
                  '100% local on Intel i5 / 16 GB RAM with no GPU required',
                  'Authentication, document management & passage segmentation',
                  'Independent TF-IDF and Okapi BM25 retrieval & side-by-side comparison',
                  'Keyword highlighting, question history & retrieval latency metrics',
                  'Private documents never leave your machine',
                ].map((line) => (
                  <li key={line} className="flex items-start gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-500 mt-0.5 shrink-0" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="card p-6 border-indigo-200 dark:border-indigo-900">
              <div className="flex items-center gap-2.5 text-navy-900 dark:text-white font-bold text-lg">
                <Cloud className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                Cloud AI Mode (Google Colab)
              </div>
              <ul className="mt-4 space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
                {[
                  'Explicit opt-in privacy consent required before sending passages',
                  'SQuAD-fine-tuned BERT extractive question answering',
                  'Actual transformer start/end span prediction & confidence score',
                  'Pretrained MNLI model for evidence-based hallucination detection',
                  'Full SQuAD v1.1 & FEVER benchmark evaluation notebooks',
                ].map((line) => (
                  <li key={line} className="flex items-start gap-2">
                    <CheckCircle2 className="h-4 w-4 text-indigo-500 mt-0.5 shrink-0" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-slate-500 dark:text-slate-400">
        <div className="flex items-center gap-2">
          <GitCompare className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <span>EvidenceQA — Retrieval-Augmented Extractive Question Answering</span>
        </div>
        <div className="flex gap-4">
          <Link to="/login" className="hover:text-indigo-600 dark:hover:text-indigo-400">Sign In</Link>
          <Link to="/register" className="hover:text-indigo-600 dark:hover:text-indigo-400">Register</Link>
        </div>
      </footer>
    </div>
  )
}
