import { Menu, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { ChatComposer } from '@/components/ChatComposer'
import { ChatMessage } from '@/components/ChatMessage'
import { ChatSidebar } from '@/components/ChatSidebar'
import { LoadingDots } from '@/components/LoadingDots'
import { useChat } from '@/hooks/useChat'

export function ChatPage() {
  const chat = useChat()
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)
  const messagesEndRef = useRef<HTMLDivElement | null>(null)

  const activeMessages = chat.activeConversation?.messages ?? []
  const lastMessageContent = activeMessages[activeMessages.length - 1]?.content ?? ''

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [activeMessages.length, chat.isSending, lastMessageContent])

  return (
    <div className="relative min-h-screen overflow-hidden bg-[linear-gradient(180deg,rgba(15,23,42,0.98),rgba(2,6,23,1))] text-slate-50">
      <div className="absolute inset-0 bg-radial-glow opacity-100" />

      <div className="relative mx-auto flex min-h-screen max-w-[1800px] flex-col lg:grid lg:grid-cols-[320px_minmax(0,1fr)]">
        <div className={`${mobileSidebarOpen ? 'fixed inset-0 z-40 block' : 'hidden'} lg:static lg:block`}>
          <div className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm lg:hidden" onClick={() => setMobileSidebarOpen(false)} />
          <div className="relative z-10 h-full w-80 max-w-[85vw] lg:w-auto">
            <ChatSidebar
              conversations={chat.conversations}
              activeConversationId={chat.activeConversationId}
              onNewChat={() => {
                chat.startNewConversation()
                setMobileSidebarOpen(false)
              }}
              onSelectConversation={(conversationId) => {
                chat.selectConversation(conversationId)
                setMobileSidebarOpen(false)
              }}
              onClose={() => setMobileSidebarOpen(false)}
            />
          </div>
        </div>

        <main className="flex min-h-screen flex-col">
          <header className="flex items-center justify-between gap-3 border-b border-white/10 bg-slate-950/60 px-4 py-4 backdrop-blur-xl sm:px-6 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(true)}
                className="inline-flex h-10 w-10 items-center justify-center rounded-2xl border border-white/10 bg-white/5 text-slate-100 lg:hidden"
              >
                <Menu size={18} />
              </button>
              <div>
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.28em] text-sky-300">
                  <Sparkles size={14} />
                  Enterprise Knowledge Assistant
                </div>
                <h1 className="mt-1 text-lg font-semibold sm:text-xl">Local RAG Assistant</h1>
              </div>
            </div>
            <div className="hidden items-center gap-2 text-xs text-slate-300 sm:flex">
              <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">SSE Streaming</span>
              <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">5m TTL Cache</span>
              <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">Source Citations</span>
            </div>
          </header>

          <section className="flex min-h-0 flex-1 flex-col">
            <div className="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
              <div className="mx-auto flex w-full max-w-4xl flex-col gap-4">
                {activeMessages.length === 0 ? (
                  <div className="mt-12 rounded-3xl border border-white/10 bg-white/5 p-8 text-center shadow-glow backdrop-blur-xl">
                    <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-sky-500/15 text-sky-300">
                      <Sparkles size={24} />
                    </div>
                    <h2 className="mt-5 text-2xl font-semibold">Ask a question</h2>
                    <p className="mt-3 text-sm leading-7 text-slate-300 sm:text-base">
                      Search the uploaded documents, get grounded answers with citations, and keep the conversation history in one place.
                    </p>
                    <div className="mt-6 flex flex-wrap justify-center gap-2 text-xs text-slate-300">
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Top-K retrieval</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Markdown rendering</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Copy & Regenerate</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Dark mode</span>
                    </div>
                  </div>
                ) : (
                  activeMessages.map((message) => (
                    <ChatMessage
                      key={message.id}
                      message={message}
                      onCopy={chat.copyText}
                      onRegenerate={
                        message.role === 'assistant'
                          ? () => void chat.regenerateAnswer(message.id)
                          : undefined
                      }
                    />
                  ))
                )}

                {chat.isSending && activeMessages.length > 0 && activeMessages[activeMessages.length - 1]?.role !== 'assistant' && (
                  <div className="flex items-center gap-2 px-4 py-2 text-sm text-slate-300">
                    <LoadingDots />
                    Searching documents & initializing stream...
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>
            </div>

            <ChatComposer
              value={chat.input}
              isSending={chat.isSending}
              onChange={chat.setInput}
              onSubmit={() => void chat.submitQuestion(chat.input)}
              onStop={chat.stopGeneration}
              onNewChat={() => chat.startNewConversation()}
              onToggleTheme={chat.toggleTheme}
              backendOnline={chat.backendOnline}
            />
          </section>
        </main>
      </div>
    </div>
  )
}
