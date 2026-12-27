import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { History, Search, Trash2, Eye, X, Clock, Download, Upload, Loader2 } from 'lucide-react'
import { apiRequest, downloadFile } from '../api/client'
import { useToast } from '../context/ToastContext'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import { ModeBadge, VerificationBadge } from '../components/Badge'
import HighlightedText from '../components/HighlightedText'
import ConfirmModal from '../components/ConfirmModal'

export default function QuestionHistoryPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [q, setQ] = useState('')
  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [importing, setImporting] = useState(false)
  const importRef = useRef(null)
  const toast = useToast()

  const loadHistory = useCallback(async () => {
    setLoading(true)
    try {
      const params = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''
      const data = await apiRequest(`/api/qa/history${params}`)
      setItems(data)
    } catch (err) {
      toast.error(err.message || 'Failed to load question history.')
    } finally {
      setLoading(false)
    }
  }, [q, toast])

  useEffect(() => {
    const t = setTimeout(loadHistory, 200)
    return () => clearTimeout(t)
  }, [loadHistory])

  const openDetail = useCallback(
    async (id) => {
      setDetailLoading(true)
      setDetail({ loading: true })
      try {
        const d = await apiRequest(`/api/qa/history/${id}`)
        setDetail(d)
      } catch (err) {
        toast.error(err.message || 'Could not load question details.')
        setDetail(null)
      } finally {
        setDetailLoading(false)
      }
    },
    [toast]
  )

  useEffect(() => {
    const selected = searchParams.get('selected')
    if (selected) openDetail(selected)
  }, [searchParams, openDetail])

  const closeDetail = () => {
    setDetail(null)
    if (searchParams.get('selected')) {
      searchParams.delete('selected')
      setSearchParams(searchParams, { replace: true })
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await apiRequest(`/api/qa/history/${deleteTarget.id}`, { method: 'DELETE' })
      toast.success('Question deleted from history.')
      setDeleteTarget(null)
      if (detail?.question_id === deleteTarget.id) closeDetail()
      loadHistory()
    } catch (err) {
      toast.error(err.message || 'Failed to delete question.')
    }
  }

  const handleExportRequest = async () => {
    if (!detail?.question_id) return
    try {
      await downloadFile(
        `/api/qa/history/${detail.question_id}/export-ai-request`,
        `evidenceqa_ai_request_${detail.question_id}.json`
      )
      toast.success(`Exported evidenceqa_ai_request_${detail.question_id}.json.`)
    } catch (err) {
      toast.error(err.message || 'Failed to export AI request.')
    }
  }

  const handleImportResults = async (e) => {
    const file = e.target.files?.[0]
    if (!file || !detail?.question_id) return
    setImporting(true)
    try {
      const parsed = JSON.parse(await file.text())
      const updated = await apiRequest(
        `/api/qa/history/${detail.question_id}/import-ai-results`,
        { method: 'POST', body: parsed }
      )
      setDetail(updated)
      loadHistory()
      toast.success('Imported and verified real Colab AI results!')
    } catch (err) {
      toast.error(`Import rejected: ${err.message}`)
    } finally {
      setImporting(false)
      if (importRef.current) importRef.current.value = ''
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Question History</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Private, user-isolated archive of your past questions, ranked passages, extracted answers, and NLI verification verdicts.
        </p>
      </div>

      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input
          type="text"
          className="input-field pl-9"
          placeholder="Search your question history..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>

      {loading ? (
        <div className="py-12">
          <LoadingSpinner label="Loading history..." />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={History}
          title="No question history yet"
          description="Questions you submit on the Ask Questions page are automatically saved here."
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 dark:divide-navy-800 text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950/60 text-left text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-5 py-3">Question</th>
                  <th className="px-4 py-3">Mode</th>
                  <th className="px-4 py-3">Retriever</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Latency</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/80 dark:hover:bg-navy-800/40">
                    <td className="px-5 py-3.5 max-w-sm">
                      <div className="font-medium text-navy-900 dark:text-white line-clamp-2">
                        {item.question_text}
                      </div>
                      {item.best_answer_text && (
                        <div className="mt-0.5 text-xs text-indigo-600 dark:text-indigo-400 truncate">
                          Answer: &ldquo;{item.best_answer_text}&rdquo;
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <ModeBadge mode={item.mode_used} status={item.status} />
                    </td>
                    <td className="px-4 py-3.5 uppercase text-xs font-semibold text-slate-600 dark:text-slate-300">
                      {item.retriever_used}
                    </td>
                    <td className="px-4 py-3.5">
                      {item.verification_label ? (
                        <VerificationBadge label={item.verification_label} />
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs text-slate-600 dark:text-slate-300">
                      {item.execution_time_ms.toFixed(1)} ms
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap space-x-1.5">
                      <button
                        onClick={() => openDetail(item.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
                      >
                        <Eye className="h-3.5 w-3.5" /> View
                      </button>
                      <button
                        onClick={() => setDeleteTarget(item)}
                        className="inline-flex items-center rounded-lg border border-red-200 px-2 py-1.5 text-xs text-red-600 hover:bg-red-50 dark:border-red-900 dark:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {detail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
          <div className="card w-full max-w-4xl max-h-[88vh] flex flex-col shadow-xl overflow-hidden">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 dark:border-navy-800 px-6 py-4">
              <div className="min-w-0">
                <h2 className="text-lg font-bold text-navy-900 dark:text-white">
                  {detailLoading ? 'Loading...' : detail.question_text}
                </h2>
                {!detailLoading && (
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <ModeBadge mode={detail.mode_used} status={detail.status} />
                    <span className="uppercase">{detail.retriever_used}</span>
                    <span className="flex items-center gap-1">
                      <Clock className="h-3 w-3" /> {detail.execution_time_ms.toFixed(1)} ms
                    </span>
                  </div>
                )}
              </div>
              <button onClick={closeDetail} className="text-slate-400 hover:text-slate-600 p-1">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="overflow-y-auto p-6 space-y-5">
              {detailLoading ? (
                <LoadingSpinner label="Loading saved results..." />
              ) : (
                <>
                  {((detail.retrieved_bm25?.length || 0) + (detail.retrieved_tfidf?.length || 0)) > 0 && (
                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-2.5 dark:border-navy-700 dark:bg-navy-950/60">
                      <span className="text-xs text-slate-600 dark:text-slate-300">
                        Colab Batch AI Workflow (no tunnel needed)
                      </span>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={handleExportRequest}
                          className="btn-secondary text-xs py-1 px-2.5"
                        >
                          <Download className="h-3.5 w-3.5" /> Export AI Request
                        </button>
                        <input
                          ref={importRef}
                          type="file"
                          accept=".json"
                          className="hidden"
                          onChange={handleImportResults}
                        />
                        <button
                          type="button"
                          onClick={() => importRef.current?.click()}
                          disabled={importing}
                          className="btn-primary text-xs py-1 px-2.5"
                        >
                          {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                          {importing ? 'Validating...' : 'Import AI Results'}
                        </button>
                      </div>
                    </div>
                  )}

                  {detail.best_answer && (
                    <div className="rounded-lg border border-indigo-200 bg-indigo-50/40 p-4 dark:border-indigo-900 dark:bg-indigo-950/30">
                      <div className="text-xs font-semibold text-indigo-700 dark:text-indigo-300">
                        Extracted Answer ({(detail.best_answer.model_confidence * 100).toFixed(2)}% confidence)
                      </div>
                      <div className="mt-1 text-lg font-bold text-navy-900 dark:text-white">
                        &ldquo;{detail.best_answer.answer_text}&rdquo;
                      </div>
                    </div>
                  )}

                  {detail.verification ? (
                    <div className="rounded-lg border border-slate-200 p-4 dark:border-navy-800 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold uppercase text-slate-500">NLI Verdict</span>
                        <VerificationBadge label={detail.verification.label} />
                      </div>
                      <p className="text-sm font-medium text-navy-900 dark:text-white">
                        {detail.verification.claim_text}
                      </p>
                      <p className="text-xs text-slate-500">
                        Ent: {(detail.verification.entailment_prob * 100).toFixed(2)}% &bull; Con:{' '}
                        {(detail.verification.contradiction_prob * 100).toFixed(2)}% &bull; Neu:{' '}
                        {(detail.verification.neutral_prob * 100).toFixed(2)}%
                      </p>
                      <p className="text-xs text-slate-500">{detail.verification.explanation}</p>
                    </div>
                  ) : (
                    <div className="rounded-lg border border-dashed border-slate-300 px-4 py-3 text-xs text-slate-600 dark:border-navy-700 dark:text-slate-300 flex items-center justify-between">
                      <span>No real NLI verification has been imported for this question.</span>
                      <VerificationBadge label={detail.status === 'no_relevant_passages' ? 'NO_EVIDENCE_RETRIEVED' : 'AI verification unavailable'} />
                    </div>
                  )}

                  <div>
                    <h3 className="text-sm font-semibold text-navy-900 dark:text-white mb-2">
                      Retrieved Passages ({(detail.retrieved_bm25?.length || 0) + (detail.retrieved_tfidf?.length || 0)})
                    </h3>
                    <div className="space-y-2.5">
                      {[...(detail.retrieved_bm25 || []), ...(detail.retrieved_tfidf || [])].map((p) => (
                        <div key={`${p.algorithm}-${p.passage_id}`} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-navy-800">
                          <div className="flex justify-between font-medium mb-1 text-slate-600 dark:text-slate-300">
                            <span>
                              [{p.algorithm.toUpperCase()} #{p.rank_position}] {p.document_title}
                              {p.page_number != null ? ` (p.${p.page_number})` : ''}
                            </span>
                            <span className="font-mono">{p.score.toFixed(4)}</span>
                          </div>
                          <p className="text-slate-700 dark:text-slate-200 leading-relaxed">
                            <HighlightedText text={p.text} terms={p.matched_terms} />
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={!!deleteTarget}
        title="Delete question?"
        message="This will permanently remove this question, its saved retrieval rankings, and any attached answers/verifications."
        confirmLabel="Delete"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
