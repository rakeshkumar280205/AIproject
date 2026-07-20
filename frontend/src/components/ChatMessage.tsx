import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Copy, Check, Bot, UserRound } from 'lucide-react'
import { useState } from 'react'

import { LoadingDots } from '@/components/LoadingDots'
import { SourceCitations } from '@/components/SourceCitations'
import type { ChatMessage as ChatMessageType } from '@/types/chat'

interface ChatMessageProps {
  message: ChatMessageType
  onCopy: (content: string) => Promise<void>
}

export function ChatMessage({ message, onCopy }: ChatMessageProps) {
  const [copied, setCopied] = useState(false)

  async function handleCopy(): Promise<void> {
    await onCopy(message.content)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1400)
  }

  return (
    <article className={`group flex gap-3 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}>
      {message.role === 'assistant' && (
        <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-sky-500/15 text-sky-500 dark:bg-sky-400/15 dark:text-sky-300">
          <Bot size={16} />
        </div>
      )}

      <div
        className={`max-w-[min(100%,760px)] rounded-3xl border px-4 py-4 shadow-glow transition ${
          message.role === 'user'
            ? 'border-sky-500/20 bg-sky-500 text-white'
            : 'border-slate-200/80 bg-white/90 text-slate-900 dark:border-slate-800 dark:bg-slate-900/90 dark:text-slate-50'
        }`}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] opacity-70">
            {message.role === 'user' ? <UserRound size={14} /> : <Bot size={14} />}
            <span>{message.role === 'user' ? 'You' : 'Assistant'}</span>
            {message.model && <span className="rounded-full bg-white/10 px-2 py-0.5">{message.model}</span>}
          </div>

          {message.role === 'assistant' && (
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
            >
              {copied ? <Check size={14} /> : <Copy size={14} />}
              {copied ? 'Copied' : 'Copy response'}
            </button>
          )}
        </div>

        <div className="mt-3">
          {message.role === 'assistant' && message.isStreaming && message.content.length === 0 ? (
            <div className="py-2 text-sm text-slate-500 dark:text-slate-400">
              <LoadingDots />
            </div>
          ) : message.role === 'assistant' && message.content ? (
            <div className="markdown prose prose-slate max-w-none dark:prose-invert">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {message.content}
              </ReactMarkdown>
            </div>
          ) : (
            <p className="whitespace-pre-wrap text-sm leading-7">{message.content}</p>
          )}
        </div>

        {message.role === 'assistant' && message.isStreaming && message.content.length > 0 && (
          <div className="mt-3 text-xs text-slate-500 dark:text-slate-400">
            <LoadingDots />
          </div>
        )}

        {message.role === 'assistant' && typeof message.confidenceScore === 'number' && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="rounded-full border border-slate-200 px-2.5 py-1 dark:border-slate-800">
              Confidence {Math.round(message.confidenceScore * 100)}%
            </span>
            {typeof message.responseTimeSeconds === 'number' && (
              <span className="rounded-full border border-slate-200 px-2.5 py-1 dark:border-slate-800">
                {message.responseTimeSeconds.toFixed(2)}s
              </span>
            )}
          </div>
        )}

        {message.role === 'assistant' && <SourceCitations sources={message.sources} />}
      </div>

      {message.role === 'user' && (
        <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white dark:bg-white dark:text-slate-900">
          <UserRound size={16} />
        </div>
      )}
    </article>
  )
}
