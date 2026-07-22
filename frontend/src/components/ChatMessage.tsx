import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Copy, Check, Bot, UserRound, RefreshCw, Zap, Clock, AlertTriangle, Terminal } from 'lucide-react'
import { useState } from 'react'

import { LoadingDots } from '@/components/LoadingDots'
import { SourceCitations } from '@/components/SourceCitations'
import type { ChatMessage as ChatMessageType, SourceCitation } from '@/types/chat'

interface ChatMessageProps {
  message: ChatMessageType
  onCopy: (content: string) => Promise<void>
  onRegenerate?: () => void
  onSelectCitation?: (citation: SourceCitation) => void
}

export function ChatMessage({ message, onCopy, onRegenerate, onSelectCitation }: ChatMessageProps) {
  const [copied, setCopied] = useState(false)
  const [copiedCodeId, setCopiedCodeId] = useState<string | null>(null)

  async function handleCopy(): Promise<void> {
    await onCopy(message.content)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1400)
  }

  async function handleCopyCode(codeText: string, id: string): Promise<void> {
    await onCopy(codeText)
    setCopiedCodeId(id)
    window.setTimeout(() => setCopiedCodeId(null), 1400)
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
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  code({ className, children, ...props }) {
                    const match = /language-(\w+)/.exec(className || '')
                    const codeString = String(children).replace(/\n$/, '')
                    const isBlock = codeString.includes('\n') || Boolean(match)
                    const uniqueId = `code_${codeString.slice(0, 15).replace(/[^a-zA-Z]/g, '')}_${codeString.length}`
                    
                    return isBlock && match ? (
                      <div className="my-4 overflow-hidden rounded-2xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950 shadow-sm font-mono text-xs text-slate-900 dark:text-slate-100">
                        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5 dark:border-slate-800 bg-slate-100/50 dark:bg-slate-900/50 text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                          <span className="flex items-center gap-1.5">
                            <Terminal size={12} className="text-sky-500" />
                            {match[1]}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleCopyCode(codeString, uniqueId)}
                            className="flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-slate-200 dark:hover:bg-slate-800 transition"
                          >
                            {copiedCodeId === uniqueId ? <Check size={11} /> : <Copy size={11} />}
                            {copiedCodeId === uniqueId ? 'Copied' : 'Copy'}
                          </button>
                        </div>
                        <div className="p-4 overflow-x-auto">
                          <code className="bg-transparent p-0 text-slate-900 dark:text-slate-50">{children}</code>
                        </div>
                      </div>
                    ) : (
                      <code className="rounded-md bg-slate-100 dark:bg-slate-800 text-sky-600 dark:text-sky-400 px-1.5 py-0.5 font-mono text-[13px] font-semibold" {...props}>
                        {children}
                      </code>
                    )
                  }
                }}
              >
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

        {message.role === 'assistant' && (
          <SourceCitations sources={message.sources} onSelectCitation={onSelectCitation} />
        )}
      </div>

      {message.role === 'user' && (
        <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white dark:bg-white dark:text-slate-900">
          <UserRound size={16} />
        </div>
      )}
    </article>
  )
}
