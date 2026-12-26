import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  BarChart3,
  Upload,
  Download,
  Trash2,
  FileJson,
  FileSpreadsheet,
  FileText,
  Info,
  AlertTriangle,
  Database,
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import { apiRequest, downloadFile } from '../api/client'
import { useToast } from '../context/ToastContext'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'

function humanLabel(raw = '') {
  const cleaned = String(raw).replace(/_/g, ' ').replace(/\s+/g, ' ').trim()
  if (cleaned.toUpperCase() === 'INSUFFICIENT EVIDENCE') return 'Insufficient Evidence'
  if (cleaned.toUpperCase() === 'SUPPORTED') return 'Supported'
  if (cleaned.toUpperCase() === 'CONTRADICTED') return 'Contradicted'
  return cleaned
}

function formatPercent(value) {
  if (typeof value === 'number' && !Number.isNaN(value)) {
    if (value >= 0 && value <= 1) return `${(value * 100).toFixed(2)}%`
    return value.toFixed(2)
  }
  return String(value ?? '—')
}

function toPercentNum(value) {
  if (typeof value !== 'number' || Number.isNaN(value)) return 0
  return value >= 0 && value <= 1 ? Number((value * 100).toFixed(2)) : Number(value.toFixed(2))
}

function extractSampleSize(run) {
  const match = String(run?.run_name || '').match(/\bn\s*=\s*(\d+)/i)
  return match ? Number(match[1]) : null
}

function isMnliNotFever(run) {
  const ds = String(run?.dataset_name || '').toUpperCase()
  return ds.includes('MNLI')
}

function CustomPercentTooltip({ active, payload, label }) {
  if (!active || !payload || payload.length === 0) return null
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg dark:border-navy-700 dark:bg-navy-900">
      <div className="font-semibold text-navy-900 dark:text-white mb-1">{label}</div>
      {payload.map((entry) => (
        <div key={entry.dataKey || entry.name} className="flex items-center justify-between gap-4 py-0.5">
          <span className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <span
              className="h-2.5 w-2.5 rounded-sm inline-block"
              style={{ backgroundColor: entry.color }}
            />
            {entry.name}
          </span>
          <span className="font-mono font-bold text-navy-900 dark:text-white">
            {Number(entry.value).toFixed(2)}%
          </span>
        </div>
      ))}
    </div>
  )
}

function ConfusionHeatmap({ cm }) {
  if (!cm || !Array.isArray(cm.labels) || !Array.isArray(cm.matrix)) return null
  const labels = cm.labels.map(humanLabel)
  const total = cm.matrix.reduce((acc, r) => acc + r.reduce((s, c) => s + Number(c || 0), 0), 0)
  const diagonal = cm.matrix.reduce((acc, r, i) => acc + Number(r[i] || 0), 0)

  const getCellStyle = (val, rowTotal, isDiag) => {
    const ratio = rowTotal > 0 ? Math.min(1, val / rowTotal) : 0
    if (isDiag) {
      const alpha = 0.18 + ratio * 0.72
      return {
        backgroundColor: `rgba(16, 185, 129, ${alpha.toFixed(2)})`,
        color: ratio > 0.55 ? '#064e3b' : '#065f46',
      }
    }
    if (val === 0) {
      return { backgroundColor: 'rgba(148, 163, 184, 0.08)' }
    }
    const alpha = 0.12 + ratio * 0.72
    return {
      backgroundColor: `rgba(239, 68, 68, ${alpha.toFixed(2)})`,
      color: ratio > 0.45 ? '#7f1d1d' : '#991b1b',
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-navy-900 dark:text-white">
          Confusion Matrix Heatmap (Rows: True Label, Columns: Predicted Label)
        </h3>
        <div className="flex items-center gap-3 text-[11px] text-slate-600 dark:text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="h-3 w-3 rounded bg-emerald-500/70 inline-block" /> Correct ({diagonal}/{total})
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-3 w-3 rounded bg-red-500/60 inline-block" /> Misclassified ({total - diagonal}/{total})
          </span>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-max border-collapse text-xs rounded-lg overflow-hidden">
          <thead>
            <tr>
              <th className="border border-slate-200 dark:border-navy-700 bg-navy-900 text-white px-4 py-2.5 text-left font-semibold">
                True \ Predicted
              </th>
              {labels.map((lbl) => (
                <th
                  key={lbl}
                  className="border border-slate-200 dark:border-navy-700 bg-navy-900 text-white px-4 py-2.5 font-semibold"
                >
                  {lbl}
                </th>
              ))}
              <th className="border border-slate-200 dark:border-navy-700 bg-slate-100 dark:bg-navy-800 px-3 py-2.5 font-semibold text-slate-700 dark:text-slate-200">
                Row Total
              </th>
            </tr>
          </thead>
          <tbody>
            {cm.matrix.map((row, ri) => {
              const rowTotal = row.reduce((s, c) => s + Number(c || 0), 0)
              return (
                <tr key={ri}>
                  <td className="border border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900 px-4 py-3 font-semibold text-navy-900 dark:text-white">
                    {labels[ri]}
                  </td>
                  {row.map((cell, ci) => {
                    const num = Number(cell || 0)
                    const pct = rowTotal > 0 ? (num / rowTotal) * 100 : 0
                    const isDiag = ri === ci
                    return (
                      <td
                        key={ci}
                        style={getCellStyle(num, rowTotal, isDiag)}
                        className="border border-slate-200 dark:border-navy-700 px-5 py-3 text-center transition-colors"
                      >
                        <div className="text-base font-bold font-mono dark:text-white">{num}</div>
                        <div className="text-[11px] font-medium font-mono opacity-90 dark:text-slate-100">
                          {pct.toFixed(1)}%
                        </div>
                      </td>
                    )
                  })}
                  <td className="border border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900 px-3 py-3 text-center font-mono font-semibold text-slate-700 dark:text-slate-300">
                    {rowTotal}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function ResearchAnalyticsPage() {
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [importing, setImporting] = useState(false)
  const fileRef = useRef(null)
  const toast = useToast()

  const loadRuns = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await apiRequest('/api/evaluation')
      setRuns(data)
    } catch (err) {
      const msg = err.message || 'Failed to load evaluation results.'
      setError(msg)
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRuns()
  }, [])

  const handleImportFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setImporting(true)
    try {
      const text = await file.text()
      const parsed = JSON.parse(text)
      const items = Array.isArray(parsed) ? parsed : [parsed]
      let ok = 0
      for (const item of items) {
        if (!item.run_name || !item.dataset_name || !item.category || !item.metrics) {
          throw new Error('JSON must contain run_name, dataset_name, category, and metrics fields.')
        }
        await apiRequest('/api/evaluation/import', {
          method: 'POST',
          body: {
            run_name: item.run_name,
            dataset_name: item.dataset_name,
            category: item.category,
            metrics: item.metrics,
            confusion_matrix: item.confusion_matrix || null,
            notes: item.notes || '',
            source_filename: file.name,
          },
        })
        ok++
      }
      toast.success(`Imported ${ok} evaluation run(s) from ${file.name}.`)
      loadRuns()
    } catch (err) {
      toast.error(`Import failed: ${err.message}`)
    } finally {
      setImporting(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const handleDelete = async (id) => {
    try {
      await apiRequest(`/api/evaluation/${id}`, { method: 'DELETE' })
      setRuns((prev) => prev.filter((r) => r.id !== id))
      toast.success('Evaluation run deleted.')
    } catch (err) {
      toast.error(err.message || 'Failed to delete run.')
    }
  }

  // Grouped TF-IDF vs BM25 chart built strictly from real imported runs
  const retrievalComparison = useMemo(() => {
    const tfidfRun = runs.find(
      (r) => r.category === 'retrieval' && r.run_name.toLowerCase().includes('tf-idf')
    )
    const bm25Run = runs.find(
      (r) => r.category === 'retrieval' && r.run_name.toLowerCase().includes('bm25')
    )
    if (!tfidfRun || !bm25Run) return null
    const preferredOrder = ['Precision@1', 'Recall@1', 'Precision@5', 'Recall@5', 'Precision@10', 'Recall@10', 'MRR']
    const keys = preferredOrder.filter(
      (k) => typeof tfidfRun.metrics?.[k] === 'number' || typeof bm25Run.metrics?.[k] === 'number'
    )
    if (keys.length === 0) return null
    return {
      dataset: tfidfRun.dataset_name,
      sampleSize: extractSampleSize(tfidfRun) || extractSampleSize(bm25Run),
      data: keys.map((k) => ({
        metric: humanLabel(k),
        'TF-IDF': toPercentNum(tfidfRun.metrics?.[k]),
        BM25: toPercentNum(bm25Run.metrics?.[k]),
      })),
    }
  }, [runs])

  // BERT Gold Context vs Retrieved Context comparison chart built from real imported QA run
  const qaComparison = useMemo(() => {
    const qaRun = runs.find((r) => r.category === 'qa')
    if (!qaRun?.metrics) return null
    const m = qaRun.metrics
    const hasGold = typeof m.Gold_Context_EM === 'number' || typeof m.Gold_Context_F1 === 'number'
    const hasRet = typeof m.Retrieved_BM25_EM === 'number' || typeof m.Retrieved_BM25_F1 === 'number'
    if (!hasGold || !hasRet) return null
    return {
      runName: qaRun.run_name,
      dataset: qaRun.dataset_name,
      sampleSize: extractSampleSize(qaRun),
      data: [
        {
          metric: 'Exact Match (EM)',
          'Gold Context': toPercentNum(m.Gold_Context_EM),
          'Retrieved Context (BM25)': toPercentNum(m.Retrieved_BM25_EM),
        },
        {
          metric: 'Token F1 Score',
          'Gold Context': toPercentNum(m.Gold_Context_F1),
          'Retrieved Context (BM25)': toPercentNum(m.Retrieved_BM25_F1),
        },
      ],
    }
  }, [runs])

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Research Analytics</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Real experimental metrics imported from Google Colab notebooks — displayed as percentages with zero fabricated numbers.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <input
            ref={fileRef}
            type="file"
            accept=".json"
            className="hidden"
            onChange={handleImportFile}
          />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={importing}
            className="btn-primary"
          >
            <Upload className="h-4 w-4" />
            {importing ? 'Importing...' : 'Import Colab JSON'}
          </button>
          <button
            onClick={() =>
              downloadFile('/api/evaluation/export/pdf', 'evidenceqa_research_report.pdf').catch((e) =>
                toast.error(e.message)
              )
            }
            disabled={runs.length === 0}
            className="btn-secondary"
            title="Download PDF research report"
          >
            <FileText className="h-4 w-4" /> PDF Report
          </button>
          <button
            onClick={() =>
              downloadFile('/api/evaluation/export/csv', 'evidenceqa_evaluations.csv').catch((e) =>
                toast.error(e.message)
              )
            }
            disabled={runs.length === 0}
            className="btn-secondary"
            title="Download CSV metrics"
          >
            <FileSpreadsheet className="h-4 w-4" /> CSV
          </button>
          <button
            onClick={() =>
              downloadFile('/api/evaluation/export/json', 'evidenceqa_evaluations.json').catch((e) =>
                toast.error(e.message)
              )
            }
            disabled={runs.length === 0}
            className="btn-secondary"
            title="Download JSON export"
          >
            <FileJson className="h-4 w-4" /> JSON
          </button>
        </div>
      </div>

      {/* Honest integrity notice */}
      <div className="card p-4 border-l-4 border-l-indigo-500 flex items-start gap-3 text-sm text-slate-700 dark:text-slate-200">
        <Info className="h-5 w-5 text-indigo-600 dark:text-indigo-400 shrink-0 mt-0.5" />
        <div>
          <strong>Academic Integrity Notice:</strong> No benchmark results are hardcoded. All charts below come strictly from real JSON exports of{' '}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs dark:bg-navy-800">
            notebooks/EvidenceQA_Research_Evaluation.ipynb
          </code>
          . Note that <strong>MNLI validation_matched</strong> evaluations test 3-class NLI using EvidenceQA&apos;s label schema and are distinct from actual <strong>FEVER</strong> dataset evaluations.
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12">
          <LoadingSpinner label="Loading evaluation runs..." />
        </div>
      ) : runs.length === 0 ? (
        <EmptyState
          icon={BarChart3}
          title="No evaluation runs imported yet"
          description="Execute the SQuAD v1.1 and MNLI evaluation notebook in Google Colab and import the resulting JSON file to generate real research charts here."
          action={
            <button onClick={() => fileRef.current?.click()} className="btn-primary">
              <Download className="h-4 w-4 rotate-180" /> Import Evaluation JSON
            </button>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Grouped Comparison Charts Row */}
          {(retrievalComparison || qaComparison) && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {retrievalComparison && (
                <div className="card p-6 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h2 className="text-base font-bold text-navy-900 dark:text-white">
                        TF-IDF vs Okapi BM25 Retrieval
                      </h2>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        Dataset: <strong>{retrievalComparison.dataset}</strong>
                        {retrievalComparison.sampleSize != null
                          ? ` • Sample size: n=${retrievalComparison.sampleSize}`
                          : ''}
                      </p>
                    </div>
                  </div>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={retrievalComparison.data} margin={{ top: 10, right: 12, left: 0, bottom: 18 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                        <XAxis dataKey="metric" tick={{ fontSize: 10 }} angle={-18} textAnchor="end" interval={0} height={48} />
                        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                        <Tooltip content={<CustomPercentTooltip />} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="TF-IDF" fill="#64748b" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="BM25" fill="#4f46e5" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              {qaComparison && (
                <div className="card p-6 space-y-3">
                  <div>
                    <h2 className="text-base font-bold text-navy-900 dark:text-white">
                      BERT QA: Gold vs Retrieved Context
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Dataset: <strong>{qaComparison.dataset}</strong>
                      {qaComparison.sampleSize != null
                        ? ` • Sample size: n=${qaComparison.sampleSize}`
                        : ''}
                    </p>
                  </div>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={qaComparison.data} margin={{ top: 10, right: 12, left: 0, bottom: 8 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                        <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                        <Tooltip content={<CustomPercentTooltip />} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="Gold Context" fill="#10b981" radius={[5, 5, 0, 0]} />
                        <Bar dataKey="Retrieved Context (BM25)" fill="#4f46e5" radius={[5, 5, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Individual Evaluation Run Cards */}
          {runs.map((run) => {
            const sampleSize = extractSampleSize(run)
            const mnliBadge = isMnliNotFever(run)
            const chartData = Object.entries(run.metrics || {})
              .filter(([, v]) => typeof v === 'number' && !Number.isNaN(v))
              .map(([name, value]) => ({
                name: humanLabel(name),
                percent: toPercentNum(value),
              }))

            return (
              <div key={run.id} className="card p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 dark:border-navy-800 pb-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-bold text-navy-900 dark:text-white">{run.run_name}</h2>
                      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                        <Database className="h-3 w-3" /> {run.dataset_name === 'MNLI/FEVER-Schema' ? 'MNLI (validation_matched)' : run.dataset_name}
                      </span>
                      {sampleSize != null && (
                        <span className="rounded-full bg-navy-900 px-2.5 py-0.5 text-xs font-mono font-semibold text-white dark:bg-indigo-700">
                          n = {sampleSize}
                        </span>
                      )}
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium uppercase text-slate-700 dark:bg-navy-800 dark:text-slate-300">
                        {humanLabel(run.category)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Imported {new Date(run.created_at).toLocaleString()}
                      {run.source_filename ? ` • ${run.source_filename}` : ''}
                    </p>
                    {run.notes && (
                      <p className="text-sm text-slate-600 dark:text-slate-300">{run.notes}</p>
                    )}
                    {mnliBadge && (
                      <div className="mt-1 inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                        Evaluated on <strong>MNLI (validation_matched)</strong> mapped to EvidenceQA&apos;s 3 labels — <strong>not</strong> the actual FEVER dataset.
                      </div>
                    )}
                  </div>
                  <button
                    onClick={() => handleDelete(run.id)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                    title="Delete evaluation run"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>

                {/* Metric chips in readable percentage format */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  {Object.entries(run.metrics || {}).map(([k, v]) => (
                    <div key={k} className="rounded-lg bg-slate-50 p-3.5 dark:bg-navy-950/70 border border-slate-100 dark:border-navy-800">
                      <div className="text-xs font-medium text-slate-500 dark:text-slate-400 truncate" title={humanLabel(k)}>
                        {humanLabel(k)}
                      </div>
                      <div className="mt-1 text-xl font-bold font-mono text-navy-900 dark:text-white">
                        {formatPercent(v)}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Individual Bar Chart */}
                {chartData.length > 0 && (
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 16 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                        <XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} angle={chartData.length > 4 ? -15 : 0} textAnchor={chartData.length > 4 ? 'end' : 'middle'} height={chartData.length > 4 ? 46 : 28} />
                        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                        <Tooltip content={<CustomPercentTooltip />} />
                        <Legend wrapperStyle={{ fontSize: 12 }} />
                        <Bar dataKey="percent" name={`${run.run_name} (%)`} fill="#4f46e5" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}

                {/* Color-coded Confusion Matrix Heatmap */}
                {run.confusion_matrix && <ConfusionHeatmap cm={run.confusion_matrix} />}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
