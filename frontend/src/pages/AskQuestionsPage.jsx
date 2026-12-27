import { useOutletContext } from 'react-router-dom'
import { saveBrowserAnswer } from './BrowserAnswer'
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Send,
  Loader2,
  FileText,
  ShieldCheck,
  ShieldOff,
  Cloud,
  Cpu,
  AlertCircle,
  Clock,
  BookOpen,
  Copy,
  Check,
  ChevronDown,
  ChevronUp,
  History,
  Search,
  Layers,
  Quote,
  Download,
  Upload,
} from 'lucide-react'
import { apiRequest, downloadFile } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import HighlightedText from '../components/HighlightedText'
import {
  VerificationBadge,
  ModeBadge,
  ExtractionMethodBadge,
} from '../components/Badge'
import EmptyState from '../components/EmptyState'

export default function AskQuestionsPage() {
  const { settings } = useAuth()
  const toast = useToast()

  const [docs, setDocs] = useState([])
  const [selectedDocs, setSelectedDocs] = useState([])
  const [question, setQuestion] = useState('')
  const [retriever, setRetriever] = useState(settings?.default_retriever || 'bm25')
  const [topK, setTopK] = useState(settings?.top_k || 10)
  const {browserAI, setBrowserAI} = useOutletContext()
  const {askCloud: useCloud, setAskCloud: setUseCloud} = useOutletContext()
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState(null)
  const [activeTab, setActiveTab] = useState('bm25')

  const [copied, setCopied] = useState(false)
  const [passagesOpen, setPassagesOpen] = useState(false)
  const [showMoreCandidates, setShowMoreCandidates] = useState(false)
  const [historyItems, setHistoryItems] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [importingAI, setImportingAI] = useState(false)
  const importFileRef = useRef(null)

  const loadRecentHistory = useCallback(async () => {
    setLoadingHistory(true)
    try {
      const data = await apiRequest('/api/qa/history')
      setHistoryItems((data || []).slice(0, 8))
    } catch {
      // non-fatal
    } finally {
      setLoadingHistory(false)
    }
  }, [])

  useEffect(() => {
    apiRequest('/api/documents')
      .then(setDocs)
      .catch(() => {})
    loadRecentHistory()
  }, [loadRecentHistory])

  useEffect(() => {
    if (settings) {
      setRetriever(settings.default_retriever || 'bm25')
      setTopK(settings.top_k || 10)
      setUseCloud(settings.operating_mode === 'cloud' && settings.cloud_ai_consent)
    }
  }, [settings])

  const toggleDoc = (id) => {
    setSelectedDocs((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    )
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (question.trim().length < 3) {
      return toast.warning('Please enter a question (at least 3 characters).')
    }
    setSubmitting(true)
    setResult(null)
    setCopied(false)
    setShowMoreCandidates(false)
    try {
      let data = await apiRequest('/api/qa/ask', {
        method: 'POST',
        body: {
          question: question.trim(),
          retriever,
          top_k: Number(topK),
          document_ids: selectedDocs.length > 0 ? selectedDocs : null,
          use_cloud_ai: browserAI ? false : useCloud,
        },
      })
      if (browserAI) {
        try { data = await saveBrowserAnswer(data) }
        catch (err) { toast.warning(err.message + ' Showing saved local results.') }
      }
      setResult(data)
      if (data.retrieved_bm25?.length > 0) setActiveTab('bm25')
      else setActiveTab('tfidf')
      // Collapse passages by default when a direct answer is extracted
      setPassagesOpen(!(data.best_answer || data.heuristic_answer))
      loadRecentHistory()
    } catch (err) {
      toast.error(err.message || 'Failed to process question.')
    } finally {
      setSubmitting(false)
    }
  }

  const loadFromHistory = async (id) => {
    setSubmitting(true)
    setCopied(false)
    setShowMoreCandidates(false)
    try {
      const data = await apiRequest(`/api/qa/history/${id}`)
      setResult(data)
      setQuestion(data.question_text)
      if (data.retrieved_bm25?.length > 0) setActiveTab('bm25')
      else setActiveTab('tfidf')
      setPassagesOpen(!(data.best_answer || data.heuristic_answer))
    } catch (err) {
      toast.error(err.message || 'Could not load saved question.')
    } finally {
      setSubmitting(false)
    }
  }

  const copyAnswer = async (text) => {
    if (!text) return
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      toast.success('Answer copied to clipboard.')
      setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error('Unable to copy to clipboard.')
    }
  }

  const handleExportAIRequest = async () => {
    if (!result?.question_id) return
    try {
      await downloadFile(
        `/api/qa/history/${result.question_id}/export-ai-request`,
        `evidenceqa_ai_request_${result.question_id}.json`
      )
      toast.success(
        `Exported evidenceqa_ai_request_${result.question_id}.json — upload it to the Colab batch cell.`
      )
    } catch (err) {
      toast.error(err.message || 'Failed to export AI request JSON.')
    }
  }

  const handleImportAIResults = async (e) => {
    const file = e.target.files?.[0]
    if (!file || !result?.question_id) return
    setImportingAI(true)
    try {
      const text = await file.text()
      const parsed = JSON.parse(text)
      const updated = await apiRequest(
        `/api/qa/history/${result.question_id}/import-ai-results`,
        {
          method: 'POST',
          body: parsed,
        }
      )
      setResult(updated)
      loadRecentHistory()
      toast.success('Validated and imported real Colab AI results!')
    } catch (err) {
      toast.error(`Import rejected: ${err.message || 'Invalid AI results JSON.'}`)
    } finally {
      setImportingAI(false)
      if (importFileRef.current) importFileRef.current.value = ''
    }
  }

  const displayedPassages =
    activeTab === 'tfidf' ? result?.retrieved_tfidf || [] : result?.retrieved_bm25 || []

  const allPassages = [
    ...(result?.retrieved_bm25 || []),
    ...(result?.retrieved_tfidf || []),
  ]

  const canUseCloud = settings?.cloud_ai_consent === true
  const isTransformerAnswer = Boolean(result?.best_answer)
  const activeAnswerText = isTransformerAnswer
    ? result.best_answer.answer_text
    : result?.heuristic_answer?.answer_text || ''
  const activeSourceDoc = isTransformerAnswer
    ? result.best_answer.source_document_title
    : result?.heuristic_answer?.document_title || ''
  const activePageNum = isTransformerAnswer
    ? result.best_answer.page_number
    : result?.heuristic_answer?.page_number
  const activePassageId = isTransformerAnswer
    ? result.best_answer.passage_id
    : result?.heuristic_answer?.passage_id
  const activeSourcePassage =
    activePassageId != null
      ? allPassages.find((p) => p.passage_id === activePassageId)
      : null
  const verificationStatusText =
    result?.status === 'no_relevant_passages' ? 'NO_EVIDENCE_RETRIEVED' : result?.verification?.label || result?.verification_status || 'AI verification unavailable'

  const retrievalCount =
    Math.max(result?.retrieved_bm25?.length || 0, result?.retrieved_tfidf?.length || 0)

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Ask Questions</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Three-stage pipeline: local passage retrieval (TF-IDF / BM25), answer extraction (heuristic sentence ranking, Browser AI or remote transformer QA), and evidence verification (remote NLI).
        </p>
      </div>

      {/* Main Grid: Workspace + Search History */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12 items-start">
        <div className="xl:col-span-9 space-y-6">
          {/* Query form */}
          <form onSubmit={handleSubmit} className="card p-6 space-y-4">
            <div>
              <label className="label-text" htmlFor="question-input">Your Question</label>
              <textarea
                id="question-input"
                rows={3}
                required
                className="input-field resize-none text-base"
                placeholder="Ask a specific factual question based on your uploaded documents..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="label-text" htmlFor="retriever-select">Retrieval Algorithm</label>
                <select
                  id="retriever-select"
                  className="input-field"
                  value={retriever}
                  onChange={(e) => setRetriever(e.target.value)}
                >
                  <option value="bm25">Okapi BM25 (k1=1.5, b=0.75)</option>
                  <option value="tfidf">TF-IDF (Cosine Similarity)</option>
                  <option value="both">Both (Compare Side-by-Side)</option>
                </select>
              </div>
              <div>
                <label className="label-text" htmlFor="topk-input">Top-K Passages</label>
                <input
                  id="topk-input"
                  type="number"
                  min={1}
                  max={25}
                  className="input-field"
                  value={topK}
                  onChange={(e) => setTopK(e.target.value)}
                />
              </div>
              <div className="flex flex-col justify-end">
                <label className="flex items-center gap-2.5 rounded-lg border border-slate-200 dark:border-navy-700 px-3.5 py-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded text-indigo-600 focus:ring-indigo-500"
                    checked={!browserAI && useCloud}
                    disabled={browserAI || !canUseCloud}
                    onChange={(e) => setUseCloud(e.target.checked)}
                  />
                  <span className="text-sm font-medium text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
                    {!browserAI && useCloud ? (
                      <Cloud className="h-4 w-4 text-indigo-500" />
                    ) : (
                      <Cpu className="h-4 w-4 text-slate-400" />
                    )}
                    Remote AI (QA + NLI)
                  </span>
                </label>
                {!canUseCloud && (
                  <Link
                    to="/settings"
                    className="mt-1 text-[11px] text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    Configure HF Spaces / Colab in Settings
                  </Link>
                )}
              </div>
            </div>

            {/* Document filter chips */}
            {docs.length > 0 && (
              <div>
                <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">
                  Scope documents (leave unselected to search all {docs.length} document(s)):
                </div>
                <div className="flex flex-wrap gap-2">
                  {docs.map((d) => {
                    const active = selectedDocs.includes(d.id)
                    return (
                      <button
                        key={d.id}
                        type="button"
                        onClick={() => toggleDoc(d.id)}
                        className={`rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                          active
                            ? 'bg-indigo-600 text-white border-indigo-600'
                            : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-indigo-400 dark:bg-navy-950 dark:text-slate-300 dark:border-navy-700'
                        }`}
                      >
                        {d.title}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Heuristic extraction &amp; retrieval scores are never AI confidence percentages.
              </span>
              <button
                type="submit"
                disabled={submitting || docs.length === 0}
                className="btn-primary px-5 py-2.5"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
                {submitting ? (browserAI ? 'Running Browser AI…' : 'Processing...') : 'Ask Question'}
              </button>
            </div>
            <label className="block text-sm">
              <input type="checkbox" checked={browserAI} disabled={submitting}
                onChange={e=>{setBrowserAI(e.target.checked);setUseCloud(false)}} />
              {' '}Browser AI · one CPU thread, up to three passages. Downloads two compact models and runtime from Hugging Face and jsDelivr on demand. No cloud inference. Results are saved in Question History.
            </label>
          </form>

          {docs.length === 0 && (
            <EmptyState
              icon={FileText}
              title="No documents uploaded yet"
              description="Upload at least one PDF, DOCX, TXT, or pasted text document before asking questions."
              action={
                <Link to="/documents" className="btn-primary">
                  Go to Document Management
                </Link>
              }
            />
          )}

          {/* Results */}
          {result && (
            <div className="space-y-5">
              {/* Pipeline Stage Summary Strip */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="card px-4 py-3 flex items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-navy-900 text-white dark:bg-indigo-600">
                    <Search className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      1. Retrieval
                    </div>
                    <div className="text-sm font-semibold text-navy-900 dark:text-white truncate">
                      {retrievalCount} passage(s) &bull; {result.retriever_used.toUpperCase()}
                    </div>
                  </div>
                </div>
                <div className="card px-4 py-3 flex items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sky-600 text-white">
                    <Layers className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      2. Extraction
                    </div>
                    <div className="text-sm font-semibold text-navy-900 dark:text-white truncate">
                      {isTransformerAnswer
                        ? 'Transformer AI Span'
                        : result.heuristic_answer
                        ? 'Heuristic Sentence'
                        : 'No Match Found'}
                    </div>
                  </div>
                </div>
                <div className="card px-4 py-3 flex items-center gap-3">
                  <div
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-white ${
                      result.verification_available ? 'bg-emerald-600' : 'bg-slate-400 dark:bg-navy-700'
                    }`}
                  >
                    {result.verification_available ? (
                      <ShieldCheck className="h-4 w-4" />
                    ) : (
                      <ShieldOff className="h-4 w-4" />
                    )}
                  </div>
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      3. Verification
                    </div>
                    <div className="text-sm font-semibold text-navy-900 dark:text-white truncate">
                      {result.verification_available
                        ? verificationStatusText.replace('_', ' ')
                        : result.status === 'no_relevant_passages' ? 'No Evidence Retrieved' : 'AI verification unavailable'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Status Banner + Colab Batch AI Actions */}
              <div className="card p-4 flex flex-col gap-3 border-l-4 border-l-indigo-500">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-start gap-2.5 text-sm">
                    <AlertCircle className="h-4 w-4 text-indigo-600 dark:text-indigo-400 mt-0.5 shrink-0" />
                    <div>
                      <p className="text-slate-800 dark:text-slate-100 leading-snug">{result.message}</p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                        <ModeBadge mode={result.mode_used} status={result.status} />
                        <span className="flex items-center gap-1">
                          <Clock className="h-3 w-3" /> {result.execution_time_ms.toFixed(1)} ms backend
                        </span>
                        {result.mode_used !== 'browser' && <span>Remote: {result.cloud_status}</span>}
                      </div>
                    </div>
                  </div>
                  <Link
                    to={`/history?selected=${result.question_id}`}
                    className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400 whitespace-nowrap"
                  >
                    Saved #{result.question_id}
                  </Link>
                </div>

                {retrievalCount > 0 && result.mode_used !== 'browser' && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-200 dark:border-navy-800">
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      <strong className="text-navy-900 dark:text-slate-200">Colab Batch AI (No Tunnel):</strong>{' '}
                      Export this question &amp; passages, run the Colab batch cell, and import the verified JSON results.
                    </span>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={handleExportAIRequest}
                        className="btn-secondary text-xs py-1.5 px-3"
                      >
                        <Download className="h-3.5 w-3.5" /> Export AI Request
                      </button>
                      <input
                        ref={importFileRef}
                        type="file"
                        accept=".json"
                        className="hidden"
                        onChange={handleImportAIResults}
                      />
                      <button
                        type="button"
                        onClick={() => importFileRef.current?.click()}
                        disabled={importingAI}
                        className="btn-primary text-xs py-1.5 px-3"
                      >
                        {importingAI ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Upload className="h-3.5 w-3.5" />
                        )}
                        {importingAI ? 'Validating...' : 'Import AI Results'}
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Direct Answer Card */}
              <div className="card p-6 border-indigo-200 dark:border-indigo-900 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-bold text-navy-900 dark:text-white">
                        Direct Extracted Answer
                      </h2>
                      <ExtractionMethodBadge method={result.extraction_method} />
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Question: <span className="font-medium text-slate-700 dark:text-slate-200">{result.question_text}</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <VerificationBadge label={verificationStatusText} />
                    {activeAnswerText && (
                      <button
                        type="button"
                        onClick={() => copyAnswer(activeAnswerText)}
                        className="btn-secondary text-xs py-1.5 px-3"
                        title="Copy extracted answer"
                      >
                        {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                        {copied ? 'Copied' : 'Copy'}
                      </button>
                    )}
                  </div>
                </div>

                {activeAnswerText ? (
                  <>
                    <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 dark:bg-navy-950/70 dark:border-navy-800">
                      <div className="flex items-start gap-2.5">
                        <Quote className="h-5 w-5 text-indigo-500 shrink-0 mt-0.5" />
                        <p
                          className={`leading-relaxed text-navy-900 dark:text-white ${
                            isTransformerAnswer ? 'text-xl font-bold' : 'text-base font-semibold'
                          }`}
                        >
                          {activeAnswerText}
                        </p>
                      </div>
                    </div>

                    {/* Metadata row */}
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                      <div className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-navy-950/60">
                        <span className="text-slate-500 dark:text-slate-400 block">Source Document</span>
                        <span className="font-semibold text-navy-900 dark:text-white truncate block">
                          {activeSourceDoc || '—'}
                          {activePageNum != null ? ` (Page ${activePageNum})` : ''}
                        </span>
                      </div>
                      <div className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-navy-950/60">
                        <span className="text-slate-500 dark:text-slate-400 block">Extraction Method</span>
                        <span className="font-semibold text-navy-900 dark:text-white truncate block">
                          {isTransformerAnswer
                            ? result.best_answer.model_name
                            : 'Heuristic (TF-IDF + BM25 + Coverage)'}
                        </span>
                      </div>
                      <div className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-navy-950/60">
                        <span className="text-slate-500 dark:text-slate-400 block">Processing Time</span>
                        <span className="font-mono font-semibold text-navy-900 dark:text-white block">
                          {result.execution_time_ms.toFixed(1)} ms
                          {result.extraction_time_ms > 0 && !isTransformerAnswer
                            ? ` (extract: ${result.extraction_time_ms.toFixed(1)} ms)`
                            : ''}
                        </span>
                      </div>
                    </div>

                    {/* Score honesty block */}
                    {isTransformerAnswer ? (
                      <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 px-3.5 py-2 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/30 dark:text-indigo-200">
                        <strong>Actual Transformer Model Confidence:</strong>{' '}
                        <span className="font-mono font-semibold">
                          {(result.best_answer.model_confidence * 100).toFixed(2)}%
                        </span>{' '}
                        (predicted by {result.best_answer.model_name}).
                      </div>
                    ) : (
                      result.heuristic_answer && (
                        <div className="rounded-lg border border-sky-200 bg-sky-50/60 px-3.5 py-2.5 text-xs text-sky-900 dark:border-sky-900 dark:bg-sky-950/30 dark:text-sky-200 space-y-1.5">
                          <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono">
                            <span>Relevance: <strong>{result.heuristic_answer.relevance_score.toFixed(4)}</strong></span>
                            <span>TF-IDF: <strong>{result.heuristic_answer.tfidf_score.toFixed(4)}</strong></span>
                            <span>BM25: <strong>{result.heuristic_answer.bm25_score.toFixed(4)}</strong></span>
                            <span>Keyword Coverage: <strong>{(result.heuristic_answer.keyword_coverage * 100).toFixed(0)}%</strong></span>
                          </div>
                          <p className="text-[11px] opacity-90">{result.heuristic_answer.disclaimer}</p>
                        </div>
                      )
                    )}

                    {/* Highlighted Evidence Context */}
                    {activeSourcePassage && (
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                          Highlighted Answer Evidence
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-white p-3.5 text-sm text-slate-700 dark:border-navy-800 dark:bg-navy-950/50 dark:text-slate-200 leading-relaxed">
                          <HighlightedText
                            text={activeSourcePassage.text}
                            terms={
                              isTransformerAnswer
                                ? activeSourcePassage.matched_terms
                                : result.heuristic_answer?.matched_terms || []
                            }
                            answerSpan={
                              isTransformerAnswer
                                ? {
                                    text: result.best_answer.answer_text,
                                    start: result.best_answer.start_char,
                                    end: result.best_answer.end_char,
                                  }
                                : {
                                    text: result.heuristic_answer.answer_text,
                                    start: result.heuristic_answer.char_start,
                                    end: result.heuristic_answer.char_end,
                                  }
                            }
                          />
                        </div>
                      </div>
                    )}

                    {/* Additional Heuristic Candidates (collapsible) */}
                    {!isTransformerAnswer && (result.heuristic_candidates?.length || 0) > 1 && (
                      <div>
                        <button
                          type="button"
                          onClick={() => setShowMoreCandidates((v) => !v)}
                          className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-500 dark:text-indigo-400"
                        >
                          {showMoreCandidates ? (
                            <ChevronUp className="h-3.5 w-3.5" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" />
                          )}
                          {showMoreCandidates ? 'Hide' : 'Show'}{' '}
                          {result.heuristic_candidates.length - 1} other ranked sentence(s)
                        </button>
                        {showMoreCandidates && (
                          <div className="mt-2 space-y-2">
                            {result.heuristic_candidates.slice(1).map((c) => (
                              <div
                                key={`${c.passage_id}-${c.sentence_index}`}
                                className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs dark:border-navy-800 dark:bg-navy-950/50"
                              >
                                <div className="flex flex-wrap justify-between gap-2 text-slate-500 dark:text-slate-400 mb-1">
                                  <span>
                                    <strong className="text-navy-900 dark:text-white">#{c.rank_position}</strong>{' '}
                                    {c.document_title}
                                    {c.page_number != null ? ` (Page ${c.page_number})` : ''}
                                  </span>
                                  <span className="font-mono">
                                    Rel: {c.relevance_score.toFixed(3)} | TF-IDF: {c.tfidf_score.toFixed(3)} | BM25: {c.bm25_score.toFixed(2)} | Cov: {(c.keyword_coverage * 100).toFixed(0)}%
                                  </span>
                                </div>
                                <p className="text-slate-700 dark:text-slate-200 leading-relaxed">
                                  {c.answer_text}
                                </p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </>
                ) : (
                  <EmptyState
                    icon={Search}
                    title="No matching answer found"
                    description="None of the uploaded documents contained relevant sentences matching your question keywords. No answer was fabricated."
                  />
                )}
              </div>

              {/* Evidence Verification Card */}
              <div className="card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-base font-bold text-navy-900 dark:text-white">
                    {result.verification_available ? (
                      <ShieldCheck className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                    ) : (
                      <ShieldOff className="h-5 w-5 text-slate-400" />
                    )}
                    Evidence Verification (NLI Hallucination Check)
                  </div>
                  <VerificationBadge label={verificationStatusText} size="lg" />
                </div>

                {result.verification ? (
                  <>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                        Verified Factual Claim
                      </p>
                      <p className="mt-1 text-sm font-medium text-navy-900 dark:text-slate-100">
                        {result.verification.claim_text}
                      </p>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      {[
                        { label: 'Entailment', val: result.verification.entailment_prob, color: 'bg-emerald-500', textCls: 'text-emerald-700 dark:text-emerald-400' },
                        { label: 'Contradiction', val: result.verification.contradiction_prob, color: 'bg-red-500', textCls: 'text-red-700 dark:text-red-400' },
                        { label: 'Neutral', val: result.verification.neutral_prob, color: 'bg-amber-500', textCls: 'text-amber-700 dark:text-amber-400' },
                      ].map((row) => (
                        <div key={row.label} className="rounded-lg bg-slate-50 p-3 dark:bg-navy-950/70">
                          <div className="flex justify-between text-xs mb-1">
                            <span className="text-slate-600 dark:text-slate-300 font-medium">{row.label}</span>
                            <span className={`font-mono font-bold ${row.textCls}`}>
                              {(row.val * 100).toFixed(1)}%
                            </span>
                          </div>
                          <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-navy-800 overflow-hidden">
                            <div
                              className={`h-full ${row.color}`}
                              style={{ width: `${Math.min(100, row.val * 100)}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="text-xs text-slate-500 dark:text-slate-400 space-y-1">
                      <p>{result.verification.explanation}</p>
                      <p>Model: <span className="font-mono">{result.verification.model_name}</span></p>
                    </div>
                  </>
                ) : (
                  <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-4 text-sm text-slate-600 dark:border-navy-700 dark:bg-navy-950/50 dark:text-slate-300">
                    <p className="font-semibold text-navy-900 dark:text-white">
                      {result.status === 'no_relevant_passages' ? 'No Evidence Retrieved' : 'AI verification unavailable'}
                    </p>
                    <p className="mt-1 text-xs leading-relaxed">
                      {result.status === 'no_relevant_passages' ? 'Try terms from your document. Verification needs a source passage.' : 'Enable Browser AI and ask again to check a source locally, or configure remote verification in Settings.'}
                    </p>
                    <Link
                      to="/settings"
                      className="mt-2 inline-block text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      Configure Remote AI in Settings &rarr;
                    </Link>
                  </div>
                )}
              </div>

              {/* Collapsible Supporting Passages */}
              <div className="card overflow-hidden">
                <button
                  type="button"
                  onClick={() => setPassagesOpen((o) => !o)}
                  className="flex w-full items-center justify-between gap-3 px-6 py-4 text-left hover:bg-slate-50/70 dark:hover:bg-navy-800/40 transition-colors"
                >
                  <div className="flex items-center gap-2.5">
                    <BookOpen className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                    <span className="text-base font-bold text-navy-900 dark:text-white">
                      Supporting Passages ({retrievalCount})
                    </span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      (lexical retrieval results)
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                    {passagesOpen ? 'Collapse' : 'Expand'}
                    {passagesOpen ? (
                      <ChevronUp className="h-4 w-4" />
                    ) : (
                      <ChevronDown className="h-4 w-4" />
                    )}
                  </div>
                </button>

                {passagesOpen && (
                  <div className="border-t border-slate-200 dark:border-navy-800 p-6 space-y-4">
                    {(result.retrieved_bm25?.length > 0 && result.retrieved_tfidf?.length > 0) && (
                      <div className="flex gap-1.5 rounded-lg bg-slate-100 p-1 w-fit dark:bg-navy-950">
                        <button
                          type="button"
                          onClick={() => setActiveTab('bm25')}
                          className={`rounded-md px-3 py-1 text-xs font-semibold transition-colors ${
                            activeTab === 'bm25'
                              ? 'bg-white text-indigo-700 shadow-sm dark:bg-navy-800 dark:text-indigo-300'
                              : 'text-slate-600 dark:text-slate-400'
                          }`}
                        >
                          BM25 ({result.retrieved_bm25.length})
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveTab('tfidf')}
                          className={`rounded-md px-3 py-1 text-xs font-semibold transition-colors ${
                            activeTab === 'tfidf'
                              ? 'bg-white text-indigo-700 shadow-sm dark:bg-navy-800 dark:text-indigo-300'
                              : 'text-slate-600 dark:text-slate-400'
                          }`}
                        >
                          TF-IDF ({result.retrieved_tfidf.length})
                        </button>
                      </div>
                    )}

                    {displayedPassages.length === 0 ? (
                      <EmptyState
                        title="No matching passages"
                        description="None of your uploaded passages contained the query keywords after stop-word removal."
                      />
                    ) : (
                      <div className="space-y-3">
                        {displayedPassages.map((p) => {
                          const isAnswerSource = activePassageId === p.passage_id
                          return (
                            <div
                              key={`${p.algorithm}-${p.passage_id}`}
                              className={`rounded-xl border p-4 ${
                                isAnswerSource
                                  ? 'border-indigo-400 bg-indigo-50/40 dark:border-indigo-700 dark:bg-indigo-950/20'
                                  : 'border-slate-200 bg-slate-50/60 dark:border-navy-800 dark:bg-navy-950/50'
                              }`}
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 mb-2 text-xs">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="rounded bg-navy-900 px-2 py-0.5 font-mono font-semibold text-white dark:bg-indigo-600">
                                    #{p.rank_position}
                                  </span>
                                  <span className="font-semibold text-navy-900 dark:text-white">
                                    {p.document_title}
                                  </span>
                                  {p.page_number != null && (
                                    <span className="text-slate-500 dark:text-slate-400">
                                      Page {p.page_number}
                                    </span>
                                  )}
                                  {isAnswerSource && (
                                    <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                                      ANSWER SOURCE
                                    </span>
                                  )}
                                </div>
                                <span className="font-mono font-medium text-slate-600 dark:text-slate-300">
                                  {p.algorithm === 'tfidf' ? 'Cosine Sim' : 'BM25 Score'}:{' '}
                                  {p.score.toFixed(4)}
                                </span>
                              </div>

                              <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
                                <HighlightedText
                                  text={p.text}
                                  terms={p.matched_terms}
                                  answerSpan={
                                    isAnswerSource && activeAnswerText
                                      ? isTransformerAnswer
                                        ? {
                                            text: result.best_answer.answer_text,
                                            start: result.best_answer.start_char,
                                            end: result.best_answer.end_char,
                                          }
                                        : {
                                            text: result.heuristic_answer.answer_text,
                                            start: result.heuristic_answer.char_start,
                                            end: result.heuristic_answer.char_end,
                                          }
                                      : null
                                  }
                                />
                              </p>

                              {p.matched_terms?.length > 0 && (
                                <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                                    Matched:
                                  </span>
                                  {p.matched_terms.map((term) => (
                                    <span
                                      key={term}
                                      className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-900 dark:bg-amber-900/40 dark:text-amber-200"
                                    >
                                      {term}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Sidebar: Recent Search History */}
        <aside className="xl:col-span-3 card p-5 space-y-3 xl:sticky xl:top-20">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-bold text-navy-900 dark:text-white">
              <History className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              Search History
            </div>
            <Link
              to="/history"
              className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              All &rarr;
            </Link>
          </div>

          {loadingHistory ? (
            <div className="py-6 flex justify-center">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
            </div>
          ) : historyItems.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-slate-400 py-2">
              Your recent questions will appear here for quick replay.
            </p>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-navy-800">
              {historyItems.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => loadFromHistory(item.id)}
                  className="w-full py-2.5 text-left group transition-colors"
                >
                  <p className="text-xs font-medium text-navy-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 line-clamp-2 leading-snug">
                    {item.question_text}
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                    <span className="uppercase font-semibold">{item.retriever_used}</span>
                    <span>&bull;</span>
                    <span>{item.execution_time_ms.toFixed(0)} ms</span>
                    {item.verification_label && (
                      <>
                        <span>&bull;</span>
                        <span className="text-indigo-600 dark:text-indigo-400 font-medium">
                          {item.verification_label.replace('_', ' ')}
                        </span>
                      </>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}
