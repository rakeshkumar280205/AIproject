import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Copy, Check, Bot, UserRound, RefreshCw, Zap, Clock, AlertTriangle } from 'lucide-react'
import { useState } from 'react'

import { LoadingDots } from '@/components/LoadingDots'
import { SourceCitations } from '@/components/SourceCitations'
import type { ChatMessage as ChatMessageType } from '@/types/chat'

interface ChatMessageProps {
  message: ChatMessageType
  onCopy: (content: string) => Promise<void>
  onRegenerate?: () => void
}

export function ChatMessage({ message, onCopy, onRegenerate }: ChatMessageProps) {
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
        className={`max-w-[min(100%,780px)] rounded-3xl border px-4 py-4 shadow-glow transition ${
          message.role === 'user'
            ? 'border-sky-500/20 bg-sky-500 text-white'
            : 'border-slate-200/80 bg-white/90 text-slate-900 dark:border-slate-800 dark:bg-slate-900/90 dark:text-slate-50'
        }`}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] opacity-75">
            {message.role === 'user' ? <UserRound size={14} /> : <Bot size={14} />}
            <span>{message.role === 'user' ? 'You' : 'Assistant'}</span>

            {message.model && (
              <span className="rounded-full border border-sky-500/20 bg-sky-500/10 px-2 py-0.5 text-[10px] font-semibold text-sky-600 dark:text-sky-300">
                {message.model}
              </span>
            )}

            {message.isCached && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold text-amber-600 dark:bg-amber-400/10 dark:text-amber-300">
                <Zap size={10} /> Cached
              </span>
            )}
          </div>

          {message.role === 'assistant' && (
            <div className="flex items-center gap-2">
              {onRegenerate && !message.isStreaming && (
                <button
                  type="button"
                  onClick={onRegenerate}
                  title="Regenerate answer"
                  className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
                >
                  <RefreshCw size={12} />
                  <span className="hidden sm:inline">Regenerate</span>
                </button>
              )}

              <button
                type="button"
                onClick={handleCopy}
                title="Copy response"
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 dark:hover:border-slate-600 dark:hover:text-white"
              >
                {copied ? <Check size={14} /> : <Copy size={14} />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          )}
        </div>

        {/* Error Alert */}
        {message.error && (
          <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-300">
            <AlertTriangle size={16} className="mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold">Generation Notice</p>
              <p className="mt-0.5">{message.error}</p>
            </div>
          </div>
        )}

        {/* Message Content */}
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
              {message.isStreaming && <span className="inline-block h-4 w-1.5 animate-pulse bg-sky-500" />}
            </div>
          ) : (
            <p className="whitespace-pre-wrap text-sm leading-7">{message.content}</p>
          )}
        </div>

        {/* Performance Timing Metrics */}
        {message.role === 'assistant' && !message.isStreaming && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400">
            {typeof message.confidenceScore === 'number' && (
              <span className="rounded-full border border-slate-200/80 px-2.5 py-1 font-medium dark:border-slate-800">
                Confidence: {Math.round(message.confidenceScore * 100)}%
              </span>
            )}

            {typeof message.totalRequestTimeSeconds === 'number' && (
              <span
                className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 px-2.5 py-1 font-medium dark:border-slate-800"
                title={`Retrieval: ${message.retrievalTimeSeconds?.toFixed(2) ?? '0.00'}s | Prompt Build: ${message.promptBuildTimeSeconds?.toFixed(2) ?? '0.00'}s | LLM Gen: ${message.llmGenerationTimeSeconds?.toFixed(2) ?? '0.00'}s`}
              >
                <Clock size={11} /> Total: {message.totalRequestTimeSeconds.toFixed(2)}s
              </span>
            )}

            {typeof message.llmGenerationTimeSeconds === 'number' && (
              <span className="hidden sm:inline-block rounded-full border border-slate-200/80 px-2.5 py-1 text-[10px] dark:border-slate-800">
                Ret: {message.retrievalTimeSeconds?.toFixed(2)}s | Gen: {message.llmGenerationTimeSeconds.toFixed(2)}s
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
