import React from 'react'

/**
 * Safely highlights matched keywords and/or an exact extracted answer span
 * without using dangerouslySetInnerHTML.
 */
export default function HighlightedText({
  text = '',
  terms = [],
  answerSpan = null, // { start, end, text }
  className = '',
}) {
  if (!text) return null

  // If an exact answer span is provided, highlight that exact substring prominently.
  if (answerSpan && answerSpan.text) {
    let start = typeof answerSpan.start === 'number' ? answerSpan.start : -1
    let end = typeof answerSpan.end === 'number' ? answerSpan.end : -1
    if (
      start < 0 ||
      end <= start ||
      text.slice(start, end).toLowerCase() !== answerSpan.text.toLowerCase()
    ) {
      const idx = text.toLowerCase().indexOf(answerSpan.text.toLowerCase())
      if (idx !== -1) {
        start = idx
        end = idx + answerSpan.text.length
      }
    }
    if (start >= 0 && end > start && end <= text.length) {
      return (
        <span className={className}>
          {text.slice(0, start)}
          <mark className="rounded bg-indigo-200 px-1 py-0.5 font-semibold text-indigo-950 dark:bg-indigo-700/70 dark:text-white">
            {text.slice(start, end)}
          </mark>
          {text.slice(end)}
        </span>
      )
    }
  }

  const cleanTerms = Array.from(
    new Set((terms || []).map((t) => String(t).trim()).filter((t) => t.length >= 2))
  )
  if (cleanTerms.length === 0) {
    return <span className={className}>{text}</span>
  }

  const escaped = cleanTerms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const regex = new RegExp(`\\b(${escaped.join('|')})\\b`, 'gi')
  const parts = text.split(regex)
  const lowerSet = new Set(cleanTerms.map((t) => t.toLowerCase()))

  return (
    <span className={className}>
      {parts.map((part, i) =>
        lowerSet.has(part.toLowerCase()) ? (
          <mark
            key={i}
            className="rounded bg-amber-200/90 px-0.5 font-medium text-navy-950 dark:bg-amber-500/35 dark:text-amber-100"
          >
            {part}
          </mark>
        ) : (
          <React.Fragment key={i}>{part}</React.Fragment>
        )
      )}
    </span>
  )
}
