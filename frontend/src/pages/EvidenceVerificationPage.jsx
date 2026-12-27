import { useOutletContext } from 'react-router-dom'
import { infer } from './BrowserAnswer'
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ShieldCheck, Loader2, Trash2, AlertCircle, BookOpen } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { VerificationBadge } from '../components/Badge'
import HighlightedText from '../components/HighlightedText'
import EmptyState from '../components/EmptyState'
import LoadingSpinner from '../components/LoadingSpinner'

export default function EvidenceVerificationPage() {
  const { settings } = useAuth()
  const toast = useToast()

  const {browserAI, setBrowserAI} = useOutletContext()
  const [claim, setClaim] = useState('')
  const [retriever, setRetriever] = useState('bm25')
  const [topK, setTopK] = useState(5)
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [loadingHistory, setLoadingHistory] = useState(true)

  const loadHistory = async () => {
    try {
      const data = await apiRequest('/api/verification/history')
      setHistory(data)
    } catch {
      // ignore
    } finally {
      setLoadingHistory(false)
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  const handleVerify = async (e) => {
    e.preventDefault()
    if (claim.trim().length < 5) {
      return toast.warning('Enter a factual claim of at least 5 characters.')
    }
    setSubmitting(true)
    setResult(null)
    try {
      const body = { claim: claim.trim(), retriever, top_k: Number(topK), browser_only: browserAI }
      const request = payload => apiRequest('/api/verification/claim',{method:'POST',body:payload})
      let data = await request(body)
      if (browserAI && data.retrieved_evidence?.length) {
        if (data.status !== 'browser_pending') throw new Error('Restart the updated backend for Browser AI.')
        const source = data.retrieved_evidence[0]
        const out = await infer(body.claim,[source],true)
        data = await request({...body,browser_scores:{passage_id:source.passage_id,...out.scores}})
      }
      setResult(data)
      if (data.status === 'verified') {
        toast.success(`Claim verified: ${data.verification?.label || 'Done'}`)
        loadHistory()
      }
    } catch (err) {
      toast.error(err.message || 'Verification request failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (id) => {
    try {
      await apiRequest(`/api/verification/${id}`, { method: 'DELETE' })
      setHistory((prev) => prev.filter((item) => item.id !== id))
      toast.success('Verification record removed.')
    } catch (err) {
      toast.error(err.message || 'Could not delete record.')
    }
  }

  const isCloudReady = settings?.operating_mode === 'cloud' && settings?.cloud_ai_consent

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Evidence Verification</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Enter any factual statement to retrieve supporting evidence from your documents and classify it using a pretrained MNLI model in Browser AI or Cloud AI Mode.
        </p>
      </div>

      {!isCloudReady && !browserAI && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200 flex items-start gap-2.5">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <div>
            <strong>Enable Browser AI below for local verification.</strong> Submitting a claim will retrieve candidate evidence passages locally, but will <em>not</em> fabricate an NLI verdict.{' '}
            <Link to="/settings" className="underline font-semibold">
              Configure Hugging Face Spaces or Google Colab in Settings
            </Link>{' '}
            for real MNLI verification.
          </div>
        </div>
      )}

      {/* Form */}
      <form onSubmit={handleVerify} className="card p-6 space-y-4">
          <label className="block text-sm"><input type="checkbox" disabled={submitting} checked={browserAI} onChange={e=>{setBrowserAI(e.target.checked);setResult(null)}} /> Browser AI · Download MobileBERT on demand and check the first 180 words of the top passage locally.</label>
        <div>
          <label className="label-text" htmlFor="claim-input">Factual Claim to Verify</label>
          <textarea
            id="claim-input"
            rows={3}
            required
            className="input-field resize-none"
            placeholder="e.g., The Transformer architecture relies entirely on self-attention without recurrence."
            value={claim}
            onChange={(e) => setClaim(e.target.value)}
          />
        </div>

        <div className="flex flex-col sm:flex-row gap-4 items-end">
          <div className="w-full sm:w-52">
            <label className="label-text" htmlFor="ver-retriever">Evidence Retriever</label>
            <select
              id="ver-retriever"
              className="input-field"
              value={retriever}
              onChange={(e) => setRetriever(e.target.value)}
            >
              <option value="bm25">Okapi BM25</option>
              <option value="tfidf">TF-IDF Cosine</option>
            </select>
          </div>
          <div className="w-full sm:w-36">
            <label className="label-text" htmlFor="ver-topk">Top Passages</label>
            <input
              id="ver-topk"
              type="number"
              min={1}
              max={10}
              className="input-field"
              value={topK}
              onChange={(e) => setTopK(e.target.value)}
            />
          </div>
          <div className="flex-1 flex justify-end w-full">
            <button type="submit" disabled={submitting} className="btn-primary w-full sm:w-auto px-6 py-2.5">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {submitting ? 'Checking Evidence...' : 'Verify Claim'}
            </button>
          </div>
        </div>

        <p className="text-xs text-slate-500 dark:text-slate-400">
          Active thresholds — Entailment ≥ <strong>{settings?.entailment_threshold ?? 0.6}</strong>, Contradiction ≥{' '}
          <strong>{settings?.contradiction_threshold ?? 0.6}</strong>, Min Margin ≥{' '}
          <strong>{settings?.min_margin ?? 0.1}</strong> (adjustable in Settings).
        </p>
      </form>

      {/* Current Result */}
      {result && (
        <div className="space-y-4">
          <div className="card p-5 border-l-4 border-l-indigo-600">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-sm text-slate-700 dark:text-slate-200">{result.message}</div>
              <VerificationBadge
                label={result.verification?.label || result.verification_status || 'AI verification unavailable'}
                size="lg"
              />
            </div>

            {result.verification && (
              <div className="mt-4 pt-4 border-t border-slate-200 dark:border-navy-800 space-y-3">
                <div className="text-sm font-semibold text-navy-900 dark:text-white">
                  Claim: &ldquo;{result.verification.claim_text}&rdquo;
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {[
                    { k: 'Entailment', v: result.verification.entailment_prob, cls: 'text-emerald-600 dark:text-emerald-400' },
                    { k: 'Contradiction', v: result.verification.contradiction_prob, cls: 'text-red-600 dark:text-red-400' },
                    { k: 'Neutral', v: result.verification.neutral_prob, cls: 'text-amber-600 dark:text-amber-400' },
                  ].map((m) => (
                    <div key={m.k} className="rounded-lg bg-slate-50 p-3 dark:bg-navy-950/70">
                      <div className="text-xs text-slate-500 dark:text-slate-400">{m.k} Probability</div>
                      <div className={`text-2xl font-bold font-mono ${m.cls}`}>{(m.v * 100).toFixed(2)}%</div>
                      <div className="h-2 rounded bg-slate-200 overflow-hidden"><div className={'h-full '+(m.k==='Entailment'?'bg-emerald-500':m.k==='Contradiction'?'bg-red-500':'bg-amber-500')} style={{width:(m.v*100)+'%'}} /></div>
                    </div>
                  ))}
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{result.verification.explanation}</p>
              </div>
            )}
          </div>

          {result.retrieved_evidence?.length > 0 && (
            <div className="card p-5 space-y-3">
              <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
                <BookOpen className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                Candidate Evidence Passages
              </div>
              {result.retrieved_evidence.map((ev) => {
                const pv = result.passage_verifications?.find((v) => v.passage_id === ev.passage_id)
                return (
                  <div key={ev.passage_id} className="rounded-lg border border-slate-200 p-4 dark:border-navy-800">
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-navy-900 px-2 py-0.5 font-mono text-white dark:bg-indigo-600">
                          #{ev.rank_position}
                        </span>
                        <span className="font-semibold text-navy-900 dark:text-white">{ev.document_title}</span>
                        {ev.page_number != null && <span className="text-slate-500">Page {ev.page_number}</span>}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-slate-500">Score: {ev.score.toFixed(4)}</span>
                        {pv && <VerificationBadge label={pv.label} />}
                      </div>
                    </div>
                    <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
                      <HighlightedText text={ev.text} terms={ev.matched_terms} />
                    </p>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* Verification History */}
      <div className="card p-6">
        <h2 className="text-lg font-bold text-navy-900 dark:text-white mb-4">Verification History</h2>
        {loadingHistory ? (
          <LoadingSpinner label="Loading verification records..." />
        ) : history.length === 0 ? (
          <EmptyState
            icon={ShieldCheck}
            title="No verification verdicts yet"
            description="Once you run claim verification or QA verification in Browser AI or Cloud AI Mode, every NLI record is stored here."
          />
        ) : (
          <div className="space-y-3">
            {history.map((item) => (
              <div
                key={item.id}
                className="rounded-lg border border-slate-200 p-4 dark:border-navy-800 flex flex-col gap-2"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1 flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <VerificationBadge label={item.label} />
                      <span className="text-[11px] uppercase tracking-wider font-medium text-slate-500 dark:text-slate-400">
                        {item.is_independent_claim ? 'Independent Claim' : 'QA Verification'}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-navy-900 dark:text-white">{item.claim_text}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Source: {item.source_document_title}
                      {item.page_number != null ? ` • Page ${item.page_number}` : ''} &bull; Ent:{' '}
                      {(item.entailment_prob * 100).toFixed(1)}% &bull; Con:{' '}
                      {(item.contradiction_prob * 100).toFixed(1)}% &bull; Neu:{' '}
                      {(item.neutral_prob * 100).toFixed(1)}%
                    </p>
                  </div>
                  <button
                    onClick={() => handleDelete(item.id)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
