import React, { useState } from 'react'
import { GitCompare, Loader2, Search, Clock } from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts'
import { apiRequest } from '../api/client'
import { useToast } from '../context/ToastContext'
import HighlightedText from '../components/HighlightedText'
import EmptyState from '../components/EmptyState'

export default function RetrievalComparisonPage() {
  const [query, setQuery] = useState('')
  const [topK, setTopK] = useState(10)
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState(null)
  const toast = useToast()

  const handleCompare = async (e) => {
    e.preventDefault()
    if (query.trim().length < 2) {
      return toast.warning('Enter a search query (at least 2 characters).')
    }
    setLoading(true)
    setData(null)
    try {
      const res = await apiRequest('/api/retrieval/search', {
        method: 'POST',
        body: { query: query.trim(), algorithm: 'both', top_k: Number(topK) },
      })
      setData(res)
    } catch (err) {
      toast.error(err.message || 'Retrieval comparison failed.')
    } finally {
      setLoading(false)
    }
  }

  const latencyData = data
    ? [
        { algorithm: 'TF-IDF (Cosine)', ms: data.tfidf?.execution_time_ms || 0 },
        { algorithm: 'BM25 (k1=1.5, b=0.75)', ms: data.bm25?.execution_time_ms || 0 },
      ]
    : []

  const tfidfIds = new Set((data?.tfidf?.results || []).map((r) => r.passage_id))
  const bm25Ids = new Set((data?.bm25?.results || []).map((r) => r.passage_id))

  const renderList = (block, otherSet) => (
    <div className="card p-5 space-y-4">
      <div className="border-b border-slate-200 dark:border-navy-800 pb-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-lg font-bold text-navy-900 dark:text-white uppercase">
            {block.algorithm}
          </h2>
          <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-mono font-medium text-slate-700 dark:bg-navy-800 dark:text-slate-300">
            <Clock className="h-3 w-3" /> {block.execution_time_ms.toFixed(3)} ms
          </span>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{block.score_type}</p>
        <p className="mt-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
          {block.score_note}
        </p>
      </div>

      {block.results.length === 0 ? (
        <EmptyState title="No matches" description="Zero passages contained the query keywords." />
      ) : (
        <div className="space-y-3">
          {block.results.map((r) => {
            const shared = otherSet.has(r.passage_id)
            return (
              <div
                key={r.passage_id}
                className={`rounded-lg border p-3.5 text-sm ${
                  shared
                    ? 'border-emerald-300 bg-emerald-50/30 dark:border-emerald-800 dark:bg-emerald-950/15'
                    : 'border-slate-200 bg-slate-50/60 dark:border-navy-800 dark:bg-navy-950/40'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5 text-xs">
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-navy-900 px-1.5 py-0.5 font-mono font-semibold text-white dark:bg-indigo-600">
                      #{r.rank_position}
                    </span>
                    <span className="font-semibold text-navy-900 dark:text-white truncate max-w-[180px]">
                      {r.document_title}
                    </span>
                    {r.page_number != null && <span className="text-slate-500">p.{r.page_number}</span>}
                    {shared && (
                      <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        BOTH
                      </span>
                    )}
                  </div>
                  <span className="font-mono font-semibold text-indigo-700 dark:text-indigo-300">
                    {r.score.toFixed(4)}
                  </span>
                </div>
                <p className="text-xs text-slate-700 dark:text-slate-200 leading-relaxed">
                  <HighlightedText text={r.text} terms={r.matched_terms} />
                </p>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Retrieval Comparison</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Compare TF-IDF (sublinear TF, L2 norm, cosine similarity) against Okapi BM25 (k1=1.5, b=0.75) side by side on your uploaded documents.
        </p>
      </div>

      <form onSubmit={handleCompare} className="card p-5 flex flex-col sm:flex-row gap-3 items-end">
        <div className="flex-1 w-full">
          <label className="label-text" htmlFor="compare-query">Search Query</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              id="compare-query"
              type="text"
              required
              className="input-field pl-9"
              placeholder="Enter keywords or a question to compare rankings..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </div>
        <div className="w-full sm:w-28">
          <label className="label-text" htmlFor="compare-topk">Top-K</label>
          <input
            id="compare-topk"
            type="number"
            min={1}
            max={25}
            className="input-field"
            value={topK}
            onChange={(e) => setTopK(e.target.value)}
          />
        </div>
        <button type="submit" disabled={loading} className="btn-primary w-full sm:w-auto px-5 py-2.5">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <GitCompare className="h-4 w-4" />}
          Compare
        </button>
      </form>

      {data && (
        <div className="space-y-6">
          {/* Summary metrics */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Passages Searched</div>
              <div className="mt-1 text-2xl font-bold text-navy-900 dark:text-white">
                {data.total_passages_searched}
              </div>
            </div>
            <div className="card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Top-{data.top_k} Overlap</div>
              <div className="mt-1 text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {data.overlap_count ?? 0} passages
              </div>
            </div>
            <div className="card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Jaccard Similarity</div>
              <div className="mt-1 text-2xl font-bold text-indigo-600 dark:text-indigo-400 font-mono">
                {(data.jaccard_overlap ?? 0).toFixed(3)}
              </div>
            </div>
            <div className="card p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Latency Diff</div>
              <div className="mt-1 text-lg font-bold text-navy-900 dark:text-white font-mono">
                TF-IDF {data.tfidf?.execution_time_ms.toFixed(2)}ms vs BM25 {data.bm25?.execution_time_ms.toFixed(2)}ms
              </div>
            </div>
          </div>

          {/* Latency chart */}
          <div className="card p-5">
            <h3 className="text-sm font-semibold text-navy-900 dark:text-white mb-3">
              Execution Time Comparison (ms)
            </h3>
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={latencyData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                  <XAxis type="number" tick={{ fontSize: 12 }} unit=" ms" />
                  <YAxis type="category" dataKey="algorithm" width={160} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="ms" name="Latency (ms)" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Side-by-side columns */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {data.tfidf && renderList(data.tfidf, bm25Ids)}
            {data.bm25 && renderList(data.bm25, tfidfIds)}
          </div>
        </div>
      )}
    </div>
  )
}
