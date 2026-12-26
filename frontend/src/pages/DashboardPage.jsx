import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileText,
  Layers,
  MessageSquareText,
  ShieldCheck,
  ArrowRight,
  Cloud,
  Cpu,
  Clock,
  GitCompare,
  UploadCloud,
} from 'lucide-react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import { VerificationBadge, ModeBadge } from '../components/Badge'

const VER_COLORS = {
  SUPPORTED: '#10b981',
  CONTRADICTED: '#ef4444',
  INSUFFICIENT_EVIDENCE: '#f59e0b',
}

export default function DashboardPage() {
  const { user } = useAuth()
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const load = async () => {
      try {
        const data = await apiRequest('/api/analytics/dashboard')
        setStats(data)
      } catch (err) {
        setError(err.message || 'Failed to load dashboard metrics.')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="py-20">
        <LoadingSpinner label="Loading dashboard metrics..." size="lg" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
        {error}
      </div>
    )
  }

  const statCards = [
    { label: 'Documents', value: stats.total_documents, sub: `${stats.total_words.toLocaleString()} words`, icon: FileText },
    { label: 'Indexed Passages', value: stats.total_passages, sub: 'Ready for TF-IDF & BM25', icon: Layers },
    { label: 'Questions Asked', value: stats.total_questions, sub: `${stats.total_answers} extracted answers`, icon: MessageSquareText },
    { label: 'Verifications', value: stats.total_verifications, sub: `${stats.total_evaluations} eval runs saved`, icon: ShieldCheck },
  ]

  const retrieverData = [
    { name: 'TF-IDF', count: stats.retriever_usage.tfidf || 0, avgMs: stats.avg_retrieval_time_ms.tfidf || 0 },
    { name: 'BM25', count: stats.retriever_usage.bm25 || 0, avgMs: stats.avg_retrieval_time_ms.bm25 || 0 },
    { name: 'Both', count: stats.retriever_usage.both || 0, avgMs: 0 },
  ]

  const verificationPie = Object.entries(stats.verification_breakdown)
    .filter(([, count]) => count > 0)
    .map(([name, value]) => ({ name: name.replace('_', ' '), key: name, value }))

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white">
            Welcome back, {user?.full_name?.split(' ')[0] || 'Researcher'}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Live overview of your documents, lexical retrieval runs, and evidence verification activity.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/documents" className="btn-secondary">
            <UploadCloud className="h-4 w-4" /> Upload Docs
          </Link>
          <Link to="/ask" className="btn-primary">
            <MessageSquareText className="h-4 w-4" /> Ask a Question
          </Link>
        </div>
      </div>

      {/* Mode banner */}
      <div className="card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-l-4 border-l-indigo-600">
        <div className="flex items-start gap-3">
          {stats.operating_mode === 'cloud' && stats.cloud_consent ? (
            <Cloud className="h-5 w-5 text-indigo-600 dark:text-indigo-400 mt-0.5 shrink-0" />
          ) : (
            <Cpu className="h-5 w-5 text-slate-600 dark:text-slate-300 mt-0.5 shrink-0" />
          )}
          <div className="text-sm">
            <span className="font-semibold text-navy-900 dark:text-white">
              Active Mode:{' '}
              {stats.operating_mode === 'cloud' && stats.cloud_consent
                ? 'Cloud AI Mode (Colab BERT + MNLI)'
                : 'Lightweight Local Mode (TF-IDF + BM25)'}
            </span>
            <p className="text-slate-600 dark:text-slate-400 mt-0.5">
              {stats.operating_mode === 'cloud' && stats.cloud_consent
                ? stats.cloud_configured
                  ? 'Remote inference URL is configured. Test live connection health in Settings.'
                  : 'Consent enabled, but no Google Colab server URL is configured yet.'
                : 'All document processing and retrieval stay 100% local. No external data is transmitted.'}
            </p>
          </div>
        </div>
        <Link to="/settings" className="text-sm font-medium text-indigo-600 hover:text-indigo-500 dark:text-indigo-400 whitespace-nowrap">
          Configure Mode &rarr;
        </Link>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statCards.map(({ label, value, sub, icon: Icon }) => (
          <div key={label} className="card p-5">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-600 dark:text-slate-400">{label}</span>
              <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
                <Icon className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-3 text-3xl font-bold text-navy-900 dark:text-white">{value}</div>
            <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{sub}</div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-navy-900 dark:text-white">
              Retriever Usage (Actual Queries)
            </h2>
            <Link to="/compare" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400 flex items-center gap-1">
              <GitCompare className="h-3.5 w-3.5" /> Compare
            </Link>
          </div>
          {stats.total_questions === 0 ? (
            <EmptyState
              title="No queries yet"
              description="Ask a question against your documents to see real retrieval usage and latency."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={retrieverData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Queries" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-navy-900 dark:text-white">
              Verification Label Distribution
            </h2>
            <Link to="/verification" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              Verify Claim &rarr;
            </Link>
          </div>
          {verificationPie.length === 0 ? (
            <EmptyState
              title="No NLI verifications recorded"
              description="Connect Google Colab Cloud AI Mode to verify answers and independent claims with MNLI."
            />
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={verificationPie}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={85}
                    label
                  >
                    {verificationPie.map((entry) => (
                      <Cell key={entry.key} fill={VER_COLORS[entry.key] || '#64748b'} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Recent Questions + Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-navy-900 dark:text-white">Recent Questions</h2>
            <Link to="/history" className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400 flex items-center gap-1">
              View All <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {stats.recent_questions.length === 0 ? (
            <EmptyState
              icon={MessageSquareText}
              title="No questions asked yet"
              description="Upload a PDF, DOCX, TXT or paste text, then ask a question to inspect ranked passages."
              action={
                <Link to="/documents" className="btn-primary">
                  Add Your First Document
                </Link>
              }
            />
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-navy-800">
              {stats.recent_questions.map((q) => (
                <div key={q.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="min-w-0">
                    <Link
                      to={`/history?selected=${q.id}`}
                      className="text-sm font-medium text-navy-900 hover:text-indigo-600 dark:text-white dark:hover:text-indigo-400 line-clamp-1"
                    >
                      {q.question_text}
                    </Link>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                      <span className="uppercase font-medium">{q.retriever_used}</span>
                      <span>&bull;</span>
                      <span>{q.execution_time_ms.toFixed(1)} ms</span>
                      <span>&bull;</span>
                      <ModeBadge mode={q.mode_used} status={q.status} />
                    </div>
                  </div>
                  {q.verification_label && <VerificationBadge label={q.verification_label} />}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h2 className="text-base font-semibold text-navy-900 dark:text-white mb-4">Recent Activity</h2>
          {stats.recent_activity.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">No activity recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {stats.recent_activity.map((act) => (
                <div key={act.id} className="flex items-start gap-2.5 text-sm">
                  <Clock className="h-4 w-4 text-slate-400 mt-0.5 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-slate-700 dark:text-slate-200 leading-snug">{act.description}</p>
                    <p className="text-xs text-slate-400 mt-0.5">
                      {new Date(act.created_at).toLocaleString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
