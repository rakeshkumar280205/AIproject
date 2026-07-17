import { SendHorizonal, SunMoon, Plus } from 'lucide-react'
import { KeyboardEvent } from 'react'

interface ChatComposerProps {
  value: string
  isSending: boolean
  onChange: (value: string) => void
  onSubmit: () => void
  onNewChat: () => void
  onToggleTheme: () => void
  backendOnline: boolean | null
}

export function ChatComposer({ value, isSending, onChange, onSubmit, onNewChat, onToggleTheme, backendOnline }: ChatComposerProps) {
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
              className={`inline-flex h-2.5 w-2.5 rounded-full ${backendOnline ? 'bg-emerald-500' : backendOnline === false ? 'bg-rose-500' : 'bg-slate-400'}`}
            />
            <span>{backendOnline === true ? 'Backend online' : backendOnline === false ? 'Backend offline' : 'Checking backend'}</span>
          </div>
          <div className="flex items-center gap-2">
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
            <button
              type="button"
              onClick={onSubmit}
              disabled={isSending || !value.trim()}
              className="inline-flex items-center gap-2 rounded-2xl bg-sky-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <SendHorizonal size={16} />
              {isSending ? 'Sending...' : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
