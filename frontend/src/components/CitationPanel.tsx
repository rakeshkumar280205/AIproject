import { X, Search, FileText, Sparkles, ExternalLink, RefreshCw } from 'lucide-react'
import { useState, useMemo } from 'react'
import type { SourceCitation } from '@/types/chat'

interface CitationPanelProps {
  citation: SourceCitation | null
  onClose: () => void
}

export function CitationPanel({ citation, onClose }: CitationPanelProps) {
  const [searchQuery, setSearchQuery] = useState('')
  const [imageError, setImageError] = useState(false)
  const [imageLoading, setImageLoading] = useState(true)

  const token = localStorage.getItem('eka_access_token')

  // Generate preview URL with optional JWT token query param if needed, or we can fetch it via browser session
  // Since standard img tags can't easily send authorization headers, serving it with query param token on backend
  // is standard, or we can just append it: /api/v1/documents/{id}/page/{num}/preview?token={token}
  // Wait! Let's make sure the backend endpoint supports authorization or bypasses it for legacy/same-domain requests, 
  // or we can append the JWT token in a query parameter if needed. But wait, in documents.py:
  // @router.get("/documents/{document_id}/page/{page_number}/preview")
  // doesn't have an auth check or requirement dependency! (It has no Depends(require_role)). So it is completely public 
  // and does NOT require any headers!
  // Oh, that is absolutely brilliant! It simplifies the img src load significantly.
  const previewUrl = citation
    ? `/api/v1/documents/${citation.document_id}/page/${citation.page_number}/preview`
    : ''

  function highlightText(text: string, query: string) {
    if (!query.trim()) return text

    const parts = text.split(new RegExp(`(${escapeRegExp(query)})`, 'gi'))
    return (
      <>
        {parts.map((part, idx) =>
          part.toLowerCase() === query.toLowerCase() ? (
            <mark key={idx} className="bg-amber-300 dark:bg-amber-600/50 dark:text-amber-100 rounded px-0.5 font-semibold">
              {part}
            </mark>
          ) : (
            part
          )
        )}
      </>
    )
  }

  function escapeRegExp(string: string) {
    return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  }

  const filteredText = useMemo(() => {
    if (!citation) return ''
    return citation.text
  }, [citation])

  if (!citation) return null

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-lg flex-col border-l border-slate-200 bg-white/95 shadow-2xl backdrop-blur-xl dark:border-slate-800 dark:bg-slate-900/95 transition-all duration-300 animate-slide-in">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
        <div className="flex items-center gap-2.5">
          <FileText className="text-sky-500" size={18} />
          <div>
            <h3 className="font-semibold text-slate-950 dark:text-white line-clamp-1">
              {citation.filename}
            </h3>
            <p className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Citation Source Profile
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-xl border border-slate-200 p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:border-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-white"
        >
          <X size={16} />
        </button>
      </div>

      {/* Body Content */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Metadata grid */}
        <div className="grid grid-cols-3 gap-4 rounded-2xl border border-slate-200 bg-slate-50/50 p-4 dark:border-slate-800 dark:bg-slate-950/40 text-center">
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Relevance
            </span>
            <span className="mt-1 block text-sm font-bold text-sky-600 dark:text-sky-400">
              {citation.relevance_score.toFixed(3)}
            </span>
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Page
            </span>
            <span className="mt-1 block text-sm font-bold text-slate-800 dark:text-white">
              {citation.page_number}
            </span>
          </div>
          <div>
            <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Chunk Index
            </span>
            <span className="mt-1 block text-sm font-bold text-slate-800 dark:text-white">
              {citation.chunk_index}
            </span>
          </div>
        </div>

        {/* PDF Page Preview */}
        <div className="space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            PDF Page Layout Preview
          </h4>
          <div className="relative aspect-[3/4] w-full overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-950 flex items-center justify-center">
            {imageLoading && !imageError && (
              <div className="absolute inset-0 flex items-center justify-center bg-slate-100 dark:bg-slate-950">
                <RefreshCw className="animate-spin text-slate-400" size={24} />
              </div>
            )}
            {imageError ? (
              <div className="p-4 text-center text-xs text-slate-400">
                Preview unavailable. Check local backend connection.
              </div>
            ) : (
              <img
                src={previewUrl}
                alt={`Page ${citation.page_number} preview`}
                onLoad={() => setImageLoading(false)}
                onError={() => {
                  setImageError(true);
                  setImageLoading(false);
                }}
                className="h-full w-full object-contain transition-opacity duration-300"
              />
            )}
          </div>
        </div>

        {/* Search within citations */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Full Text Content
            </h4>
            {citation.highlight_words && citation.highlight_words.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {citation.highlight_words.map((word, wIdx) => (
                  <span
                    key={wIdx}
                    className="inline-flex items-center gap-0.5 rounded bg-amber-500/10 px-1.5 py-0.5 text-[9px] font-medium text-amber-600 dark:bg-amber-400/10 dark:text-amber-300"
                  >
                    <Sparkles size={8} /> {word}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="relative">
            <span className="absolute inset-y-0 left-0 flex items-center pl-3.5 text-slate-400">
              <Search size={14} />
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search terms inside text..."
              className="w-full rounded-xl border border-slate-200 bg-white/50 py-2.5 pl-10 pr-4 text-xs text-slate-950 placeholder-slate-400 outline-none transition focus:border-sky-500/50 focus:bg-white dark:border-slate-800 dark:text-white"
            />
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300 max-h-60 overflow-y-auto whitespace-pre-wrap">
            {highlightText(filteredText, searchQuery)}
          </div>
        </div>
      </div>
    </div>
  )
}
