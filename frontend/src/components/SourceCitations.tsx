import type { SourceCitation } from '@/types/chat'

interface SourceCitationsProps {
  sources: SourceCitation[]
}

export function SourceCitations({ sources }: SourceCitationsProps) {
  if (sources.length === 0) {
    return null
  }

  return (
    <section className="mt-4 rounded-2xl border border-slate-200/70 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-900/60">
      <div className="flex items-center justify-between gap-3">
        <h4 className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400">
          Sources
        </h4>
        <span className="text-xs text-slate-500 dark:text-slate-400">{sources.length} citations</span>
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {sources.map((source, index) => (
          <article
            key={`${source.chunk_id}-${index}`}
            className="rounded-xl border border-slate-200/70 bg-white p-3 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-950"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="rounded-full bg-sky-500/10 px-2.5 py-1 text-[11px] font-semibold text-sky-600 dark:text-sky-300">
                [{index + 1}] {source.filename}
              </span>
              <span className="text-[11px] text-slate-500 dark:text-slate-400">
                Score {source.relevance_score.toFixed(3)}
              </span>
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-600 dark:text-slate-300">
              <div>
                <dt className="text-slate-400">Page</dt>
                <dd>{source.page_number}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Chunk</dt>
                <dd>{source.chunk_index}</dd>
              </div>
            </dl>
            <p className="mt-3 max-h-24 overflow-hidden text-sm leading-6 text-slate-700 dark:text-slate-200">
              {source.text}
            </p>
          </article>
        ))}
      </div>
    </section>
  )
}
