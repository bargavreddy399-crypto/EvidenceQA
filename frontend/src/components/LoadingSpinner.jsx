import React from 'react'
import { Loader2 } from 'lucide-react'

export default function LoadingSpinner({ label = 'Loading...', size = 'md' }) {
  const dim = size === 'sm' ? 'h-4 w-4' : size === 'lg' ? 'h-8 w-8' : 'h-6 w-6'
  return (
    <div className="flex items-center justify-center gap-2.5 text-slate-600 dark:text-slate-300">
      <Loader2 className={`${dim} animate-spin text-indigo-600 dark:text-indigo-400`} />
      {label && <span className="text-sm font-medium">{label}</span>}
    </div>
  )
}
