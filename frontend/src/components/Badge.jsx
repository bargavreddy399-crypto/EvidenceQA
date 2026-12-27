import React from 'react'
import { CheckCircle2, XCircle, AlertTriangle, HelpCircle, Cpu, Sparkles, ShieldOff } from 'lucide-react'

export function VerificationBadge({ label, size = 'sm' }) {
  const pad = size === 'lg' ? 'px-3.5 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs'
  const iconSize = size === 'lg' ? 'h-4 w-4' : 'h-3.5 w-3.5'

  if (label === 'NO_EVIDENCE_RETRIEVED') {
    return <span className={`inline-flex items-center gap-1 rounded-full bg-slate-100 text-slate-700 dark:bg-navy-800 dark:text-slate-200 ${pad}`}><HelpCircle className={iconSize} />No Evidence Retrieved</span>
  }
  if (label === 'SUPPORTED') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800 ${pad}`}
      >
        <CheckCircle2 className={iconSize} />
        SUPPORTED
      </span>
    )
  }
  if (label === 'CONTRADICTED') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full font-semibold bg-red-100 text-red-800 border border-red-300 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800 ${pad}`}
      >
        <XCircle className={iconSize} />
        CONTRADICTED
      </span>
    )
  }
  if (label === 'INSUFFICIENT_EVIDENCE') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full font-semibold bg-amber-100 text-amber-800 border border-amber-300 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800 ${pad}`}
      >
        <AlertTriangle className={iconSize} />
        INSUFFICIENT EVIDENCE
      </span>
    )
  }
  if (label === 'AI verification unavailable') {
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full font-medium bg-slate-100 text-slate-700 border border-slate-300 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700 ${pad}`}
      >
        <ShieldOff className={iconSize} />
        AI verification unavailable
      </span>
    )
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium bg-slate-100 text-slate-600 border border-slate-300 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700 ${pad}`}
    >
      <HelpCircle className={iconSize} />
      {label || 'UNVERIFIED'}
    </span>
  )
}

export function ExtractionMethodBadge({ method }) {
  if (method === 'transformer_qa') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800 border border-indigo-200 dark:bg-indigo-950 dark:text-indigo-300 dark:border-indigo-800">
        <Sparkles className="h-3.5 w-3.5" />
        Transformer AI QA
      </span>
    )
  }
  if (method === 'heuristic_sentence_ranking') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-900 border border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800">
        <Cpu className="h-3.5 w-3.5" />
        Heuristic Extraction (Non-AI)
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 border border-slate-200 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700">
      No Answer Extracted
    </span>
  )
}

export function ModeBadge({ mode, status }) {
  if (mode === 'browser' || status === 'completed_browser') {
    return <span className="rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold text-teal-900">Browser AI · MobileBERT</span>
  }
  if (status === 'completed_colab_batch' || mode === 'colab_batch') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-violet-100 px-2.5 py-0.5 text-xs font-semibold text-violet-800 dark:bg-violet-950/70 dark:text-violet-300 border border-violet-200 dark:border-violet-800">
        Colab Batch Mode
      </span>
    )
  }
  if (mode === 'cloud') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-medium text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
        Cloud AI Mode
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-navy-800 dark:text-slate-300 border border-slate-200 dark:border-navy-700">
      Lightweight Mode
    </span>
  )
}
