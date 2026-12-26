import React, { useEffect, useState } from 'react'
import {
  Settings,
  Save,
  Cloud,
  Cpu,
  Wifi,
  WifiOff,
  Loader2,
  ShieldAlert,
  SlidersHorizontal,
} from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../context/ToastContext'

export default function SettingsPage() {
  const { settings, setSettings } = useAuth()
  const { theme, setTheme } = useTheme()
  const toast = useToast()

  const [form, setForm] = useState({
    operating_mode: 'lightweight',
    cloud_ai_consent: false,
    cloud_base_url: '',
    cloud_api_key: '',
    clear_cloud_api_key: false,
    default_retriever: 'bm25',
    top_k: 10,
    entailment_threshold: 0.6,
    contradiction_threshold: 0.6,
    min_margin: 0.1,
    theme: theme,
  })
  const [saving, setSaving] = useState(false)
  const [checking, setChecking] = useState(false)
  const [health, setHealth] = useState(null)

  useEffect(() => {
    if (settings) {
      setForm({
        operating_mode: settings.operating_mode,
        cloud_ai_consent: settings.cloud_ai_consent,
        cloud_base_url: settings.cloud_base_url || '',
        cloud_api_key: '',
        clear_cloud_api_key: false,
        default_retriever: settings.default_retriever,
        top_k: settings.top_k,
        entailment_threshold: settings.entailment_threshold,
        contradiction_threshold: settings.contradiction_threshold,
        min_margin: settings.min_margin,
        theme: settings.theme || theme,
      })
    }
  }, [settings, theme])

  const handleSave = async (e) => {
    e.preventDefault()
    if (form.operating_mode === 'cloud' && !form.cloud_ai_consent) {
      return toast.warning('Please grant explicit privacy consent before activating Cloud AI Mode.')
    }
    setSaving(true)
    try {
      const payload = {
        operating_mode: form.operating_mode,
        cloud_ai_consent: form.cloud_ai_consent,
        cloud_base_url: form.cloud_base_url.trim(),
        clear_cloud_api_key: form.clear_cloud_api_key,
        default_retriever: form.default_retriever,
        top_k: Number(form.top_k),
        entailment_threshold: Number(form.entailment_threshold),
        contradiction_threshold: Number(form.contradiction_threshold),
        min_margin: Number(form.min_margin),
        theme: form.theme,
      }
      if (form.cloud_api_key.trim()) {
        payload.cloud_api_key = form.cloud_api_key.trim()
      }
      const updated = await apiRequest('/api/settings', {
        method: 'PUT',
        body: payload,
      })
      setSettings(updated)
      setTheme(updated.theme)
      setForm((prev) => ({ ...prev, cloud_api_key: '', clear_cloud_api_key: false }))
      toast.success('Settings saved successfully.')
    } catch (err) {
      toast.error(err.message || 'Failed to save settings.')
    } finally {
      setSaving(false)
    }
  }

  const testConnection = async () => {
    setChecking(true)
    setHealth(null)
    try {
      const data = await apiRequest('/api/settings/cloud-health')
      setHealth(data)
      if (data.reachable) toast.success('Connected to Google Colab inference server!')
      else toast.warning(data.message)
    } catch (err) {
      toast.error(err.message || 'Health check failed.')
    } finally {
      setChecking(false)
    }
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Settings</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Switch between Lightweight Local Mode and Google Colab Cloud AI Mode, manage privacy consent, and tune NLI verification thresholds.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Operating Mode */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
            <Settings className="h-4 w-4 text-indigo-600 dark:text-indigo-400" /> Operating Mode
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label
              className={`cursor-pointer rounded-xl border p-4 transition-colors ${
                form.operating_mode === 'lightweight'
                  ? 'border-indigo-600 bg-indigo-50/60 dark:border-indigo-500 dark:bg-indigo-950/30'
                  : 'border-slate-200 dark:border-navy-700'
              }`}
            >
              <div className="flex items-center gap-2">
                <input
                  type="radio"
                  name="operating_mode"
                  checked={form.operating_mode === 'lightweight'}
                  onChange={() => setForm({ ...form, operating_mode: 'lightweight' })}
                />
                <Cpu className="h-4 w-4 text-slate-700 dark:text-slate-300" />
                <span className="font-semibold text-sm text-navy-900 dark:text-white">
                  Lightweight Mode
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">
                100% local. TF-IDF, BM25, document management, history, and retrieval analytics. Zero external network traffic.
              </p>
            </label>

            <label
              className={`cursor-pointer rounded-xl border p-4 transition-colors ${
                form.operating_mode === 'cloud'
                  ? 'border-indigo-600 bg-indigo-50/60 dark:border-indigo-500 dark:bg-indigo-950/30'
                  : 'border-slate-200 dark:border-navy-700'
              }`}
            >
              <div className="flex items-center gap-2">
                <input
                  type="radio"
                  name="operating_mode"
                  checked={form.operating_mode === 'cloud'}
                  onChange={() => setForm({ ...form, operating_mode: 'cloud' })}
                />
                <Cloud className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                <span className="font-semibold text-sm text-navy-900 dark:text-white">
                  Cloud AI Mode (HF Spaces / Colab)
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">
                Enables real transformer answer extraction and NLI hallucination detection via your Hugging Face Spaces CPU server or Google Colab GPU server.
              </p>
            </label>
          </div>

          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 dark:border-amber-900 dark:bg-amber-950/40">
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 rounded text-indigo-600"
                checked={form.cloud_ai_consent}
                onChange={(e) => {
                  const checked = e.target.checked
                  setForm({
                    ...form,
                    cloud_ai_consent: checked,
                    operating_mode: !checked && form.operating_mode === 'cloud' ? 'lightweight' : form.operating_mode,
                  })
                }}
              />
              <span className="text-xs text-amber-900 dark:text-amber-200 leading-relaxed">
                <strong className="flex items-center gap-1">
                  <ShieldAlert className="h-3.5 w-3.5" /> Explicit Privacy Consent
                </strong>
                I explicitly allow EvidenceQA&apos;s local backend to send only the retrieved top passages (never full private archives) to my configured Google Colab inference URL when Cloud AI Mode is requested.
              </span>
            </label>
          </div>
        </div>

        {/* Cloud AI Connection */}
        <div className="card p-6 space-y-4">
          <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 p-3.5 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/30 dark:text-indigo-200 leading-relaxed">
            <strong>No credit card / zero tunnel option:</strong> You do <em>not</em> need a live URL to use your real Colab models. Use the <strong>Export AI Request → Run 1 Colab Cell → Import AI Results</strong> buttons directly on <strong>Ask Questions</strong> or <strong>Question History</strong>.
          </div>

          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
              <Cloud className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              Remote AI Inference Endpoint (HF Spaces or Colab)
            </div>
            <button
              type="button"
              onClick={testConnection}
              disabled={checking}
              className="btn-secondary text-xs py-1.5"
            >
              {checking ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Wifi className="h-3.5 w-3.5" />}
              Test Connection
            </button>
          </div>

          <div>
            <label className="label-text" htmlFor="cloud-url">Inference Server Public URL (HTTPS)</label>
            <input
              id="cloud-url"
              type="url"
              className="input-field font-mono text-xs"
              placeholder="https://username-evidenceqa-inference.hf.space"
              value={form.cloud_base_url}
              onChange={(e) => setForm({ ...form, cloud_base_url: e.target.value })}
            />
            <p className="mt-1 text-xs text-slate-500">
              Use your Hugging Face Space URL (<code>hf_space/README.md</code>) or ngrok URL from{' '}
              <code>notebooks/EvidenceQA_Colab_Inference_Server.ipynb</code>.
            </p>
          </div>

          <div>
            <label className="label-text" htmlFor="cloud-key">
              API Key (stored server-side only; never exposed to browser JS)
            </label>
            <input
              id="cloud-key"
              type="password"
              className="input-field font-mono text-xs"
              placeholder={settings?.has_cloud_api_key ? '•••••••• (key saved — leave blank to keep)' : 'Paste your Colab API key'}
              value={form.cloud_api_key}
              onChange={(e) => setForm({ ...form, cloud_api_key: e.target.value })}
            />
            {settings?.has_cloud_api_key && (
              <label className="mt-2 inline-flex items-center gap-1.5 text-xs text-red-600 dark:text-red-400 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.clear_cloud_api_key}
                  onChange={(e) => setForm({ ...form, clear_cloud_api_key: e.target.checked })}
                />
                Remove saved API key on save
              </label>
            )}
          </div>

          {health && (
            <div
              className={`rounded-lg border p-3.5 text-xs flex items-start gap-2.5 ${
                health.reachable
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300'
                  : 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200'
              }`}
            >
              {health.reachable ? (
                <Wifi className="h-4 w-4 shrink-0 mt-0.5" />
              ) : (
                <WifiOff className="h-4 w-4 shrink-0 mt-0.5" />
              )}
              <div>
                <div className="font-semibold uppercase">Status: {health.status}</div>
                <p className="mt-0.5">{health.message}</p>
                {health.latency_ms != null && <p className="mt-0.5 font-mono">Latency: {health.latency_ms} ms</p>}
              </div>
            </div>
          )}
        </div>

        {/* Retrieval & NLI Thresholds */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold text-navy-900 dark:text-white">
            <SlidersHorizontal className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            Retrieval &amp; Verification Thresholds
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="label-text" htmlFor="def-ret">Default Retriever</label>
              <select
                id="def-ret"
                className="input-field"
                value={form.default_retriever}
                onChange={(e) => setForm({ ...form, default_retriever: e.target.value })}
              >
                <option value="bm25">Okapi BM25</option>
                <option value="tfidf">TF-IDF Cosine</option>
              </select>
            </div>
            <div>
              <label className="label-text" htmlFor="def-topk">Default Top-K</label>
              <input
                id="def-topk"
                type="number"
                min={1}
                max={25}
                className="input-field"
                value={form.top_k}
                onChange={(e) => setForm({ ...form, top_k: e.target.value })}
              />
            </div>
            <div>
              <label className="label-text" htmlFor="def-theme">Theme</label>
              <select
                id="def-theme"
                className="input-field"
                value={form.theme}
                onChange={(e) => setForm({ ...form, theme: e.target.value })}
              >
                <option value="light">Light Mode</option>
                <option value="dark">Dark Mode</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
            <div>
              <label className="label-text" htmlFor="ent-thr">
                Entailment Threshold ({Number(form.entailment_threshold).toFixed(2)})
              </label>
              <input
                id="ent-thr"
                type="number"
                step="0.01"
                min="0.1"
                max="0.99"
                className="input-field font-mono"
                value={form.entailment_threshold}
                onChange={(e) => setForm({ ...form, entailment_threshold: e.target.value })}
              />
            </div>
            <div>
              <label className="label-text" htmlFor="con-thr">
                Contradiction Threshold ({Number(form.contradiction_threshold).toFixed(2)})
              </label>
              <input
                id="con-thr"
                type="number"
                step="0.01"
                min="0.1"
                max="0.99"
                className="input-field font-mono"
                value={form.contradiction_threshold}
                onChange={(e) => setForm({ ...form, contradiction_threshold: e.target.value })}
              />
            </div>
            <div>
              <label className="label-text" htmlFor="min-mar">
                Min Margin ({Number(form.min_margin).toFixed(2)})
              </label>
              <input
                id="min-mar"
                type="number"
                step="0.01"
                min="0.0"
                max="0.5"
                className="input-field font-mono"
                value={form.min_margin}
                onChange={(e) => setForm({ ...form, min_margin: e.target.value })}
              />
            </div>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Thresholds should be tuned empirically on the FEVER development split rather than chosen arbitrarily. See <code>docs/RESEARCH_EVALUATION_GUIDE.md</code>.
          </p>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary px-6 py-2.5">
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Settings
          </button>
        </div>
      </form>
    </div>
  )
}
