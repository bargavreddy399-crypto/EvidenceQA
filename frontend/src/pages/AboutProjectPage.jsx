import React from 'react'
import { Info, Layers, ShieldCheck, Cpu, Cloud, Database, BookOpen } from 'lucide-react'

export default function AboutProjectPage() {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">About EvidenceQA</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Retrieval-Augmented Extractive Question Answering with Evidence-Based Hallucination Detection
        </p>
      </div>

      <div className="card p-6 space-y-3">
        <div className="flex items-center gap-2 text-lg font-bold text-navy-900 dark:text-white">
          <Info className="h-5 w-5 text-indigo-600 dark:text-indigo-400" /> Project Abstract
        </div>
        <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">
          EvidenceQA is a resource-efficient, full-stack Retrieval-Augmented Generation (RAG) alternative
          designed specifically for factual, auditable question answering over user-uploaded documents.
          Instead of relying on unconstrained generative language models that can fabricate plausible-sounding
          hallucinations, EvidenceQA separates the pipeline into three transparent stages:
          (1) independent lexical passage retrieval via TF-IDF and Okapi BM25,
          (2) extractive span prediction using a SQuAD-fine-tuned BERT transformer hosted in Google Colab,
          and (3) evidence-based verification using a Natural Language Inference (MNLI) model that classifies
          claims into <strong>SUPPORTED</strong>, <strong>CONTRADICTED</strong>, or{' '}
          <strong>INSUFFICIENT EVIDENCE</strong>.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="card p-5 space-y-2">
          <div className="flex items-center gap-2 font-semibold text-navy-900 dark:text-white">
            <Layers className="h-4 w-4 text-indigo-600 dark:text-indigo-400" /> Problem Statement
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
            Generative QA systems frequently hallucinate unsupported claims, lack exact source attribution,
            and demand expensive GPU hardware or paid APIs. Students and researchers on standard laptops need
            a trustworthy, verifiable, and privacy-respecting QA workflow.
          </p>
        </div>
        <div className="card p-5 space-y-2">
          <div className="flex items-center gap-2 font-semibold text-navy-900 dark:text-white">
            <ShieldCheck className="h-4 w-4 text-indigo-600 dark:text-indigo-400" /> Proposed Solution
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
            Dual-mode architecture: Lightweight Mode runs fast lexical retrieval locally using scikit-learn
            and Okapi BM25, while opt-in Cloud AI Mode offloads BERT QA and MNLI verification to Google Colab
            with explicit user privacy consent and honest offline fallback.
          </p>
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <div className="flex items-center gap-2 text-lg font-bold text-navy-900 dark:text-white">
          <Cpu className="h-5 w-5 text-indigo-600 dark:text-indigo-400" /> Technology Stack
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
          <div className="rounded-lg bg-slate-50 p-4 dark:bg-navy-950/70">
            <div className="font-semibold text-navy-900 dark:text-white mb-2">Frontend</div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-300 text-xs">
              <li>&bull; React 18 + Vite</li>
              <li>&bull; Tailwind CSS (Light/Dark)</li>
              <li>&bull; React Router v6</li>
              <li>&bull; Lucide React Icons</li>
              <li>&bull; Recharts Data Visualization</li>
            </ul>
          </div>
          <div className="rounded-lg bg-slate-50 p-4 dark:bg-navy-950/70">
            <div className="font-semibold text-navy-900 dark:text-white mb-2 flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5" /> Backend
            </div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-300 text-xs">
              <li>&bull; Python FastAPI (REST API)</li>
              <li>&bull; SQLAlchemy 2.x + SQLite</li>
              <li>&bull; 10 Normalized Tables (FKs)</li>
              <li>&bull; bcrypt Password Hashing + JWT</li>
              <li>&bull; pypdf &amp; python-docx Extraction</li>
            </ul>
          </div>
          <div className="rounded-lg bg-slate-50 p-4 dark:bg-navy-950/70">
            <div className="font-semibold text-navy-900 dark:text-white mb-2 flex items-center gap-1.5">
              <Cloud className="h-3.5 w-3.5" /> ML &amp; Cloud Research
            </div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-300 text-xs">
              <li>&bull; Scikit-learn TF-IDF (Local)</li>
              <li>&bull; Okapi BM25 k1=1.5, b=0.75 (Local)</li>
              <li>&bull; BERT SQuAD QA (Google Colab)</li>
              <li>&bull; DeBERTa MNLI Verifier (Colab)</li>
              <li>&bull; SQuAD v1.1 &amp; FEVER Evaluation</li>
            </ul>
          </div>
        </div>
      </div>

      <div className="card p-6 space-y-3">
        <div className="flex items-center gap-2 text-lg font-bold text-navy-900 dark:text-white">
          <BookOpen className="h-5 w-5 text-indigo-600 dark:text-indigo-400" /> Project Documentation
        </div>
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Complete documentation, Mermaid UML diagrams, API specs, algorithm explanations, testing report,
          50 viva questions &amp; answers, and Google Colab notebooks are located in your project folder under{' '}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-navy-800">docs/</code> and{' '}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-navy-800">notebooks/</code>.
        </p>
      </div>
    </div>
  )
}
