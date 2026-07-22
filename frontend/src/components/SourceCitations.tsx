import { useState } from 'react'
import { ChevronDown, ChevronUp, FileText, Sparkles } from 'lucide-react'
import type { SourceCitation } from '@/types/chat'

interface SourceCitationsProps {
  sources: SourceCitation[]
  onSelectCitation?: (citation: SourceCitation) => void
}

export function SourceCitations({ sources, onSelectCitation }: SourceCitationsProps) {
  const [isExpanded, setIsExpanded] = useState(true)
  const [expandedChunkId, setExpandedChunkId] = useState<string | null>(null)

  if (!sources || sources.length === 0) {
    return null
  }

  return (
    <section className="mt-4 rounded-2xl border border-slate-200/80 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-900/60">
      <div className="flex items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setIsExpanded(!isExpanded)}
          className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-slate-600 transition hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
        >
          <FileText size={14} className="text-sky-500" />
          <span>Retrieved Sources ({sources.length})</span>
          {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        </button>

        <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
          Top Score: {Math.max(...sources.map((s) => s.relevance_score)).toFixed(3)}
        </span>
      </div>

      {isExpanded && (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {sources.map((source, index) => {
            const isFullShown = expandedChunkId === `${source.chunk_id}-${index}`
            return (
              <article
                key={`${source.chunk_id}-${index}`}
                onClick={() => onSelectCitation?.(source)}
                className={`flex flex-col justify-between rounded-xl border border-slate-200/70 bg-white p-3 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-950 ${
                  onSelectCitation ? 'cursor-pointer hover:border-sky-500/50' : ''
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-sky-600 dark:bg-sky-400/10 dark:text-sky-300">
                      [{index + 1}] {source.filename}
                    </span>
                    <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      Score {source.relevance_score.toFixed(3)}
                    </span>
                  </div>

                  <div className="mt-2 flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
                    <span>Page {source.page_number}</span>
                    <span>•</span>
                    <span>Chunk {source.chunk_index}</span>
                  </div>

                  {source.highlight_words && source.highlight_words.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {source.highlight_words.slice(0, 4).map((word, wIdx) => (
                        <span
                          key={wIdx}
                          className="inline-flex items-center gap-0.5 rounded bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-600 dark:bg-amber-400/10 dark:text-amber-300"
                        >
                          <Sparkles size={10} /> {word}
                        </span>
                      ))}
                    </div>
                  )}

                  <p className="mt-2.5 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                    {onSelectCitation
                      ? source.chunk_preview || source.text.slice(0, 150) + '...'
                      : isFullShown
                        ? source.text
                        : source.chunk_preview || source.text.slice(0, 150) + '...'}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={(e) => {
                    if (onSelectCitation) {
                      e.stopPropagation()
                      onSelectCitation(source)
                    } else {
                      setExpandedChunkId(isFullShown ? null : `${source.chunk_id}-${index}`)
                    }
                  }}
                  className="mt-3 text-left text-[11px] font-medium text-sky-600 hover:underline dark:text-sky-400"
                >
                  {onSelectCitation ? 'View full citation' : isFullShown ? 'Show Preview' : 'Expand full chunk'}
                </button>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
