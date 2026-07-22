import { SendHorizonal, SunMoon, Plus, Square } from 'lucide-react'
import { KeyboardEvent } from 'react'

interface ChatComposerProps {
  value: string
  isSending: boolean
  onChange: (value: string) => void
  onSubmit: () => void
  onStop?: () => void
  onNewChat: () => void
  onToggleTheme: () => void
  backendOnline: boolean | null
  activeCollection: string
  onCollectionChange: (collection: string) => void
}

export function ChatComposer({
  value,
  isSending,
  onChange,
  onSubmit,
  onStop,
  onNewChat,
  onToggleTheme,
  backendOnline,
  activeCollection,
  onCollectionChange,
}: ChatComposerProps) {
  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      if (!isSending && value.trim()) {
        onSubmit()
      }
    }
  }

  return (
    <div className="border-t border-slate-200/80 bg-white/90 p-4 backdrop-blur-xl dark:border-slate-800 dark:bg-slate-950/90">
      <div className="mx-auto flex max-w-4xl flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex h-2.5 w-2.5 rounded-full transition-colors ${
                backendOnline === true
                  ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.6)]'
                  : backendOnline === false
                    ? 'bg-rose-500 shadow-[0_0_8px_rgba(244,63,94,0.6)]'
                    : 'bg-slate-400'
              }`}
            />
            <span>
              {backendOnline === true
                ? 'Backend online'
                : backendOnline === false
                  ? 'Backend offline (Ollama/FastAPI)'
                  : 'Checking connection...'}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={activeCollection}
              onChange={(e) => onCollectionChange(e.target.value)}
              className="rounded-full border border-slate-200 bg-white px-3 py-1.5 font-medium text-slate-600 outline-none transition hover:border-slate-300 hover:text-slate-950 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
            >
              <option value="Engineering">Engineering Collection</option>
              <option value="HR">HR Collection</option>
              <option value="Finance">Finance Collection</option>
              <option value="Operations">Operations Collection</option>
            </select>

            <button
              type="button"
              onClick={onNewChat}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3 py-1.5 font-medium text-slate-600 transition hover:border-slate-300 hover:text-slate-950 dark:border-slate-700 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
            >
              <Plus size={14} />
              New chat
            </button>
            <button
              type="button"
              onClick={onToggleTheme}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 px-3 py-1.5 font-medium text-slate-600 transition hover:border-slate-300 hover:text-slate-950 dark:border-slate-700 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
            >
              <SunMoon size={14} />
              Theme
            </button>
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200/80 bg-white/95 p-3 shadow-glow dark:border-slate-800 dark:bg-slate-900/95">
          <textarea
            value={value}
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about your documents..."
            rows={3}
            className="max-h-48 w-full resize-none bg-transparent px-3 py-2 text-sm leading-7 text-slate-950 outline-none placeholder:text-slate-400 dark:text-slate-50"
          />

          <div className="mt-3 flex items-center justify-between gap-3">
            <p className="px-3 text-xs text-slate-500 dark:text-slate-400">
              Shift+Enter for a new line. Enter to send.
            </p>

            {isSending && onStop ? (
              <button
                type="button"
                onClick={onStop}
                className="inline-flex items-center gap-2 rounded-2xl bg-rose-500 px-4 py-2 text-sm font-semibold text-white transition hover:bg-rose-600 shadow-sm"
              >
                <Square size={14} className="fill-current" />
                Stop
              </button>
            ) : (
              <button
                type="button"
                onClick={onSubmit}
                disabled={isSending || !value.trim()}
                className="inline-flex items-center gap-2 rounded-2xl bg-sky-500 px-4 py-2 text-sm font-semibold text-white transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50 shadow-sm"
              >
                <SendHorizonal size={16} />
                Send
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
