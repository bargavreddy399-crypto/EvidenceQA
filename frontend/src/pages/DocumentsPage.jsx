import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  UploadCloud,
  FileText,
  Trash2,
  Eye,
  Search,
  ClipboardPaste,
  X,
  Loader2,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react'
import { apiRequest } from '../api/client'
import { useToast } from '../context/ToastContext'
import LoadingSpinner from '../components/LoadingSpinner'
import EmptyState from '../components/EmptyState'
import ConfirmModal from '../components/ConfirmModal'

function formatBytes(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export default function DocumentsPage() {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [uploading, setUploading] = useState(false)
  const [dragActive, setDragActive] = useState(false)
  const [uploadReport, setUploadReport] = useState(null)

  const [pasteOpen, setPasteOpen] = useState(false)
  const [pasteTitle, setPasteTitle] = useState('')
  const [pasteText, setPasteText] = useState('')
  const [pasting, setPasting] = useState(false)

  const [previewDoc, setPreviewDoc] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState(null)

  const fileInputRef = useRef(null)
  const toast = useToast()

  const fetchDocuments = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (searchQuery.trim()) params.set('q', searchQuery.trim())
      if (typeFilter) params.set('file_type', typeFilter)
      const data = await apiRequest(`/api/documents?${params.toString()}`)
      setDocs(data)
    } catch (err) {
      toast.error(err.message || 'Failed to load documents.')
    } finally {
      setLoading(false)
    }
  }, [searchQuery, typeFilter, toast])

  useEffect(() => {
    const timer = setTimeout(fetchDocuments, 200)
    return () => clearTimeout(timer)
  }, [fetchDocuments])

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || [])
    if (files.length === 0) return

    const formData = new FormData()
    files.forEach((f) => formData.append('files', f))

    setUploading(true)
    setUploadReport(null)
    try {
      const res = await apiRequest('/api/documents/upload', {
        method: 'POST',
        body: formData,
      })
      setUploadReport(res)
      if (res.uploaded > 0) {
        toast.success(`Uploaded ${res.uploaded} document(s) successfully.`)
      }
      if (res.failed > 0) {
        toast.warning(`${res.failed} file(s) failed to process. See details below.`)
      }
      fetchDocuments()
    } catch (err) {
      toast.error(err.message || 'Upload failed.')
    } finally {
      setUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragActive(false)
    handleFiles(e.dataTransfer.files)
  }

  const handlePasteSubmit = async (e) => {
    e.preventDefault()
    if (!pasteTitle.trim() || pasteText.trim().length < 10) {
      return toast.warning('Please enter a title and at least 10 characters of text.')
    }
    setPasting(true)
    try {
      await apiRequest('/api/documents/text', {
        method: 'POST',
        body: { title: pasteTitle.trim(), text: pasteText },
      })
      toast.success('Pasted text document indexed successfully.')
      setPasteTitle('')
      setPasteText('')
      setPasteOpen(false)
      fetchDocuments()
    } catch (err) {
      toast.error(err.message || 'Failed to save pasted text.')
    } finally {
      setPasting(false)
    }
  }

  const openPreview = async (docId) => {
    setPreviewLoading(true)
    setPreviewDoc({ loading: true })
    try {
      const detail = await apiRequest(`/api/documents/${docId}`)
      setPreviewDoc(detail)
    } catch (err) {
      toast.error(err.message || 'Could not load document preview.')
      setPreviewDoc(null)
    } finally {
      setPreviewLoading(false)
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await apiRequest(`/api/documents/${deleteTarget.id}`, { method: 'DELETE' })
      toast.success(`Deleted '${deleteTarget.title}'.`)
      setDeleteTarget(null)
      if (previewDoc?.id === deleteTarget.id) setPreviewDoc(null)
      fetchDocuments()
    } catch (err) {
      toast.error(err.message || 'Delete failed.')
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Document Management</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Upload PDF, DOCX, or TXT files (max 5 MB each) or paste raw text. Every document is cleaned and segmented into searchable passages.
          </p>
        </div>
        <button onClick={() => setPasteOpen(true)} className="btn-secondary shrink-0">
          <ClipboardPaste className="h-4 w-4" /> Paste Text
        </button>
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragActive(true)
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
          dragActive
            ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/30'
            : 'border-slate-300 bg-white hover:border-indigo-400 dark:border-navy-700 dark:bg-navy-900 dark:hover:border-indigo-600'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        {uploading ? (
          <LoadingSpinner label="Extracting text and segmenting passages..." size="lg" />
        ) : (
          <div className="flex flex-col items-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/70 dark:text-indigo-400">
              <UploadCloud className="h-6 w-6" />
            </div>
            <p className="text-sm font-semibold text-navy-900 dark:text-white">
              Drag &amp; drop files here, or click to browse
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Supports multiple PDF, DOCX, and TXT files &bull; Max 5 MB per file &bull; Scanned image-only PDFs are clearly flagged
            </p>
          </div>
        )}
      </div>

      {/* Upload report */}
      {uploadReport && (
        <div className="card p-4 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-navy-900 dark:text-white">
              Upload Results: {uploadReport.uploaded} succeeded, {uploadReport.failed} failed
            </h3>
            <button onClick={() => setUploadReport(null)} className="text-slate-400 hover:text-slate-600">
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="space-y-1.5">
            {uploadReport.results.map((r, i) => (
              <div
                key={i}
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
                  r.success
                    ? 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300'
                    : 'bg-red-50 text-red-800 dark:bg-red-950/40 dark:text-red-300'
                }`}
              >
                {r.success ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
                ) : (
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                )}
                <span>
                  <strong>{r.filename}:</strong>{' '}
                  {r.success
                    ? `${r.document.word_count} words, ${r.document.passage_count} passages indexed.`
                    : r.error}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Search & Filter */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Search documents by title, filename, or content..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <select
          className="input-field sm:w-44"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
        >
          <option value="">All Formats</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
          <option value="txt">TXT</option>
          <option value="text">Pasted Text</option>
        </select>
      </div>

      {/* Document Table */}
      {loading ? (
        <div className="py-12">
          <LoadingSpinner label="Loading documents..." />
        </div>
      ) : docs.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents found"
          description="Upload a PDF, DOCX, or TXT file or paste text to start building your searchable corpus."
          action={
            <button onClick={() => setPasteOpen(true)} className="btn-primary">
              <ClipboardPaste className="h-4 w-4" /> Paste Sample Text
            </button>
          }
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 dark:divide-navy-800 text-sm">
              <thead className="bg-slate-50 dark:bg-navy-950/60 text-left text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-5 py-3">Document</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Words</th>
                  <th className="px-4 py-3">Passages</th>
                  <th className="px-4 py-3">Pages</th>
                  <th className="px-4 py-3">Size</th>
                  <th className="px-4 py-3">Uploaded</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
                {docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/80 dark:hover:bg-navy-800/40">
                    <td className="px-5 py-3.5 max-w-xs">
                      <div className="font-medium text-navy-900 dark:text-white truncate">
                        {doc.title}
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 truncate">
                        {doc.original_filename}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700 dark:bg-navy-800 dark:text-slate-300">
                        {doc.file_type}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-slate-700 dark:text-slate-300">
                      {doc.word_count.toLocaleString()}
                    </td>
                    <td className="px-4 py-3.5 text-slate-700 dark:text-slate-300">
                      {doc.passage_count}
                    </td>
                    <td className="px-4 py-3.5 text-slate-500 dark:text-slate-400">
                      {doc.page_count ?? '—'}
                    </td>
                    <td className="px-4 py-3.5 text-slate-500 dark:text-slate-400">
                      {formatBytes(doc.file_size_bytes)}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap">
                      {new Date(doc.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap space-x-1.5">
                      <button
                        onClick={() => openPreview(doc.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-navy-700 dark:text-slate-200 dark:hover:bg-navy-800"
                        title="Preview document & passages"
                      >
                        <Eye className="h-3.5 w-3.5" /> Preview
                      </button>
                      <button
                        onClick={() => setDeleteTarget(doc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:border-red-900 dark:text-red-400 dark:hover:bg-red-950/40"
                        title="Delete document"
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

      {/* Paste Text Modal */}
      {pasteOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
          <div className="card w-full max-w-2xl p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-navy-900 dark:text-white">Paste Text Document</h2>
              <button onClick={() => setPasteOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handlePasteSubmit} className="space-y-4">
              <div>
                <label className="label-text" htmlFor="paste-title">Document Title</label>
                <input
                  id="paste-title"
                  type="text"
                  required
                  className="input-field"
                  placeholder="e.g., Transformer Architecture Notes"
                  value={pasteTitle}
                  onChange={(e) => setPasteTitle(e.target.value)}
                />
              </div>
              <div>
                <label className="label-text" htmlFor="paste-body">Content Text</label>
                <textarea
                  id="paste-body"
                  rows={8}
                  required
                  className="input-field font-mono text-xs leading-relaxed"
                  placeholder="Paste your article, research abstract, or lecture notes here..."
                  value={pasteText}
                  onChange={(e) => setPasteText(e.target.value)}
                />
                <p className="mt-1 text-xs text-slate-500">
                  {pasteText.trim() ? pasteText.trim().split(/\s+/).length : 0} words
                </p>
              </div>
              <div className="flex justify-end gap-2.5">
                <button type="button" onClick={() => setPasteOpen(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={pasting} className="btn-primary">
                  {pasting && <Loader2 className="h-4 w-4 animate-spin" />}
                  Index Document
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Preview Drawer / Modal */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4">
          <div className="card w-full max-w-4xl max-h-[88vh] flex flex-col shadow-xl overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-navy-800 px-6 py-4">
              <div className="min-w-0">
                <h2 className="text-lg font-bold text-navy-900 dark:text-white truncate">
                  {previewDoc.title || 'Loading...'}
                </h2>
                {!previewLoading && (
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {previewDoc.original_filename} &bull; {previewDoc.word_count} words &bull;{' '}
                    {previewDoc.passage_count} passages
                    {previewDoc.page_count ? ` • ${previewDoc.page_count} pages` : ''}
                  </p>
                )}
              </div>
              <button onClick={() => setPreviewDoc(null)} className="text-slate-400 hover:text-slate-600 p-1">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="overflow-y-auto p-6 space-y-4">
              {previewLoading ? (
                <LoadingSpinner label="Loading extracted passages..." />
              ) : (
                <>
                  <h3 className="text-sm font-semibold text-navy-900 dark:text-white">
                    Segmented Passages ({previewDoc.passages?.length || 0})
                  </h3>
                  <div className="space-y-3">
                    {previewDoc.passages?.map((p) => (
                      <div
                        key={p.id}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-sm dark:border-navy-700 dark:bg-navy-950/60"
                      >
                        <div className="mb-1.5 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 font-medium">
                          <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                            Passage #{p.passage_index + 1}
                          </span>
                          {p.page_number != null && <span>Page {p.page_number}</span>}
                          <span>&bull; {p.word_count} words</span>
                        </div>
                        <p className="text-slate-700 dark:text-slate-200 leading-relaxed whitespace-pre-wrap">
                          {p.text}
                        </p>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={!!deleteTarget}
        title="Delete document?"
        message={`This will permanently remove "${deleteTarget?.title}" and all of its ${deleteTarget?.passage_count ?? 0} indexed passages.`}
        confirmLabel="Delete"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
