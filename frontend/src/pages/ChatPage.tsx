import { Menu, Sparkles, Download, ChevronDown, Sun, Moon, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { ChatComposer } from '@/components/ChatComposer'
import { ChatMessage } from '@/components/ChatMessage'
import { ChatSidebar } from '@/components/ChatSidebar'
import { CitationPanel } from '@/components/CitationPanel'
import { LoadingDots } from '@/components/LoadingDots'
import { useChat } from '@/hooks/useChat'
import type { SourceCitation } from '@/types/chat'

export function ChatPage() {
  const chat = useChat()
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)
  const [selectedCitation, setSelectedCitation] = useState<SourceCitation | null>(null)
  const [exportMenuOpen, setExportMenuOpen] = useState(false)
  const [isDragOver, setIsDragOver] = useState(false)
  const [uploadStatus, setUploadStatus] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement | null>(null)
  const composerRef = useRef<HTMLTextAreaElement | null>(null)
  const exportMenuRef = useRef<HTMLDivElement | null>(null)

  const activeMessages = chat.activeConversation?.messages ?? []
  const lastMessageContent = activeMessages[activeMessages.length - 1]?.content ?? ''

  // Auto-scroll on new content
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [activeMessages.length, chat.isSending, lastMessageContent])

  // Keyboard shortcuts
  useEffect(() => {
    function handleKeydown(e: KeyboardEvent) {
      // Ctrl+N → new chat
      if ((e.ctrlKey || e.metaKey) && e.key === 'n') {
        e.preventDefault()
        chat.startNewConversation()
      }
      // Ctrl+K → focus composer
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault()
        composerRef.current?.focus()
      }
      // Escape → close panels
      if (e.key === 'Escape') {
        setSelectedCitation(null)
        setExportMenuOpen(false)
        setMobileSidebarOpen(false)
      }
    }

    window.addEventListener('keydown', handleKeydown)
    return () => window.removeEventListener('keydown', handleKeydown)
  }, [chat])

  // Close export menu on outside click
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target as Node)) {
        setExportMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  // Drag-and-Drop PDF ingestion
  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    if (e.dataTransfer.types.includes('Files')) {
      setIsDragOver(true)
    }
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    // Only deactivate if leaving the root element
    if (!e.currentTarget.contains(e.relatedTarget as Node)) {
      setIsDragOver(false)
    }
  }, [])

  const handleDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)

    const files = Array.from(e.dataTransfer.files).filter((f) => f.type === 'application/pdf')
    if (files.length === 0) {
      setUploadStatus('⚠️ Only PDF files are supported.')
      setTimeout(() => setUploadStatus(null), 3000)
      return
    }

    setUploadStatus(`⏳ Uploading ${files.length} PDF${files.length > 1 ? 's' : ''}...`)

    try {
      const token = localStorage.getItem('eka_access_token')
      const results = await Promise.allSettled(
        files.map(async (file) => {
          const formData = new FormData()
          formData.append('file', file)
          const res = await fetch('/api/v1/ingest', {
            method: 'POST',
            body: formData,
            headers: token ? { Authorization: `Bearer ${token}` } : {},
          })
          if (!res.ok) throw new Error(`${file.name}: HTTP ${res.status}`)
          return file.name
        })
      )

      const succeeded = results.filter((r) => r.status === 'fulfilled').length
      const failed = results.filter((r) => r.status === 'rejected').length
      setUploadStatus(
        failed === 0
          ? `✅ ${succeeded} PDF${succeeded > 1 ? 's' : ''} ingested successfully.`
          : `⚠️ ${succeeded} succeeded, ${failed} failed.`
      )
    } catch {
      setUploadStatus('❌ Upload failed. Check backend connection.')
    } finally {
      setTimeout(() => setUploadStatus(null), 5000)
    }
  }, [])

  return (
    <div
      className="relative min-h-screen overflow-hidden bg-[linear-gradient(180deg,rgba(15,23,42,0.98),rgba(2,6,23,1))] text-slate-50"
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <div className="absolute inset-0 bg-radial-glow opacity-100" />

      {/* Drag-and-Drop overlay */}
      {isDragOver && (
        <div className="absolute inset-0 z-[100] flex flex-col items-center justify-center bg-sky-950/90 backdrop-blur-lg border-4 border-dashed border-sky-400/70 rounded-none pointer-events-none">
          <Upload size={48} className="text-sky-300 mb-4 animate-bounce" />
          <h2 className="text-2xl font-semibold text-sky-100">Drop PDF to ingest</h2>
          <p className="mt-2 text-sm text-sky-300">Files will be automatically chunked and indexed</p>
        </div>
      )}

      {/* Upload Status Toast */}
      {uploadStatus && (
        <div className="absolute bottom-28 left-1/2 z-50 -translate-x-1/2 rounded-2xl border border-white/10 bg-slate-900 px-5 py-3 text-sm font-medium text-white shadow-2xl backdrop-blur-xl transition">
          {uploadStatus}
        </div>
      )}

      <div className="relative mx-auto flex min-h-screen max-w-[1800px] flex-col lg:grid lg:grid-cols-[320px_minmax(0,1fr)]">
        {/* Sidebar */}
        <div className={`${mobileSidebarOpen ? 'fixed inset-0 z-40 block' : 'hidden'} lg:static lg:block`}>
          <div
            className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm lg:hidden"
            onClick={() => setMobileSidebarOpen(false)}
          />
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
              onTogglePin={chat.togglePin}
              onClose={() => setMobileSidebarOpen(false)}
            />
          </div>
        </div>

        {/* Main chat area */}
        <main className="flex min-h-screen flex-col">
          <header className="flex items-center justify-between gap-3 border-b border-white/10 bg-slate-950/60 px-4 py-4 backdrop-blur-xl sm:px-6 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(true)}
                className="inline-flex h-10 w-10 items-center justify-center rounded-2xl border border-white/10 bg-white/5 text-slate-100 lg:hidden"
                aria-label="Open sidebar"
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

            <div className="flex items-center gap-2">
              {/* Feature pills (desktop) */}
              <div className="hidden items-center gap-2 text-xs text-slate-300 sm:flex">
                <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">SSE Streaming</span>
                <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">5m TTL Cache</span>
                <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1">Source Citations</span>
              </div>

              {/* Theme toggle */}
              <button
                type="button"
                onClick={chat.toggleTheme}
                title={`Switch to ${chat.theme === 'dark' ? 'light' : 'dark'} mode`}
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-slate-200 hover:bg-white/10 transition"
              >
                {chat.theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
              </button>

              {/* Export conversation */}
              {chat.activeConversation && (
                <div className="relative" ref={exportMenuRef}>
                  <button
                    type="button"
                    onClick={() => setExportMenuOpen((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-white/10 transition"
                    aria-label="Export conversation"
                  >
                    <Download size={14} />
                    <span className="hidden sm:inline">Export</span>
                    <ChevronDown size={12} />
                  </button>
                  {exportMenuOpen && (
                    <div className="absolute right-0 top-full z-50 mt-1 w-44 overflow-hidden rounded-2xl border border-white/10 bg-slate-900 shadow-2xl">
                      <button
                        type="button"
                        onClick={() => { chat.exportConversation('markdown'); setExportMenuOpen(false) }}
                        className="w-full px-4 py-3 text-left text-sm text-slate-200 hover:bg-white/5 transition"
                      >
                        📄 Export as Markdown
                      </button>
                      <button
                        type="button"
                        onClick={() => { chat.exportConversation('json'); setExportMenuOpen(false) }}
                        className="w-full border-t border-white/5 px-4 py-3 text-left text-sm text-slate-200 hover:bg-white/5 transition"
                      >
                        🔧 Export as JSON
                      </button>
                    </div>
                  )}
                </div>
              )}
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
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Hybrid BM25 + Embedding retrieval</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Markdown rendering</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Citation side panel</span>
                      <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5">Drag & Drop PDF upload</span>
                    </div>
                    <div className="mt-4 flex flex-wrap justify-center gap-3 text-[11px] text-slate-500">
                      <kbd className="rounded border border-white/10 bg-white/5 px-2 py-1">Ctrl+N</kbd>
                      <span>New chat</span>
                      <kbd className="rounded border border-white/10 bg-white/5 px-2 py-1">Ctrl+K</kbd>
                      <span>Focus input</span>
                      <kbd className="rounded border border-white/10 bg-white/5 px-2 py-1">Esc</kbd>
                      <span>Close panel</span>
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
                      onSelectCitation={setSelectedCitation}
                    />
                  ))
                )}

                {chat.isSending &&
                  activeMessages.length > 0 &&
                  activeMessages[activeMessages.length - 1]?.role !== 'assistant' && (
                    <div className="flex items-center gap-2 px-4 py-2 text-sm text-slate-300">
                      <LoadingDots />
                      Searching documents &amp; initializing stream...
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
              activeCollection={chat.activeCollection}
              onCollectionChange={chat.onCollectionChange}
            />
          </section>
        </main>
      </div>

      {/* Citation Side Panel */}
      {selectedCitation && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-sm"
            onClick={() => setSelectedCitation(null)}
          />
          <div className="fixed inset-y-0 right-0 z-50 w-full max-w-lg">
            <CitationPanel
              citation={selectedCitation}
              onClose={() => setSelectedCitation(null)}
            />
          </div>
        </>
      )}
    </div>
  )
}
