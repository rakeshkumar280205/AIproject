import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { checkHealth, streamChatRequest } from '@/services/chat'
import type { ChatMessage, Conversation, ChatHistoryState, SourceCitation } from '@/types/chat'

const STORAGE_KEY = 'eka.chat.history.v2'
const THEME_KEY = 'eka.theme.v1'

function createId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : String(Date.now() + Math.random())
}

function loadHistory(): ChatHistoryState {
  if (typeof window === 'undefined') {
    return { conversations: [], activeConversationId: null, theme: 'dark' }
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    const theme = (window.localStorage.getItem(THEME_KEY) as 'dark' | 'light' | null) ?? 'dark'
    if (!raw) {
      return { conversations: [], activeConversationId: null, theme }
    }
    const parsed = JSON.parse(raw) as ChatHistoryState
    return { ...parsed, theme }
  } catch {
    return { conversations: [], activeConversationId: null, theme: 'dark' }
  }
}

function makeConversationTitle(question: string): string {
  const trimmed = question.trim()
  return trimmed.length > 48 ? `${trimmed.slice(0, 45)}...` : trimmed
}

function updateConversation(
  conversations: Conversation[],
  conversationId: string,
  updater: (conversation: Conversation) => Conversation,
): Conversation[] {
  return conversations.map((conversation) => (conversation.id === conversationId ? updater(conversation) : conversation))
}

function replaceMessage(
  conversation: Conversation,
  messageId: string,
  updater: (message: ChatMessage) => ChatMessage,
): Conversation {
  return {
    ...conversation,
    messages: conversation.messages.map((message) => (message.id === messageId ? updater(message) : message)),
    updatedAt: new Date().toISOString(),
  }
}

export function useChat() {
  const initialState = useMemo(loadHistory, [])
  const [conversations, setConversations] = useState<Conversation[]>(initialState.conversations)
  const [activeConversationId, setActiveConversationId] = useState<string | null>(initialState.activeConversationId)
  const [theme, setTheme] = useState<'dark' | 'light'>(initialState.theme)
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const [collection, setCollection] = useState('Engineering')

  const abortControllerRef = useRef<AbortController | null>(null)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    window.localStorage.setItem(THEME_KEY, theme)
  }, [theme])

  useEffect(() => {
    window.localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ conversations, activeConversationId, theme } satisfies ChatHistoryState),
    )
  }, [activeConversationId, conversations, theme])

  useEffect(() => {
    let mounted = true
    const verifyHealth = () => {
      checkHealth()
        .then(() => {
          if (mounted) setBackendOnline(true)
        })
        .catch(() => {
          if (mounted) setBackendOnline(false)
        })
    }

    verifyHealth()
    const timer = window.setInterval(verifyHealth, 5000)

    return () => {
      mounted = false
      window.clearInterval(timer)
    }
  }, [])

  const activeConversation = useMemo(() => {
    if (!activeConversationId) return null
    return conversations.find((conversation) => conversation.id === activeConversationId) ?? null
  }, [activeConversationId, conversations])

  const stopGeneration = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
      setIsSending(false)
    }
  }, [])

  const submitQuestion = useCallback(
    async (questionText: string) => {
      const trimmed = questionText.trim()
      if (!trimmed || isSending) return

      stopGeneration()

      const controller = new AbortController()
      abortControllerRef.current = controller

      const targetConvId = activeConversationId ?? createId()
      const userMsgId = createId()
      const assistantMsgId = createId()

      const userMessage: ChatMessage = {
        id: userMsgId,
        role: 'user',
        content: trimmed,
        sources: [],
        createdAt: new Date().toISOString(),
      }

      const assistantMessage: ChatMessage = {
        id: assistantMsgId,
        role: 'assistant',
        content: '',
        sources: [],
        isStreaming: true,
        createdAt: new Date().toISOString(),
      }

      setConversations((current) => {
        const existing = current.find((c) => c.id === targetConvId)
        if (!existing) {
          return [
            {
              id: targetConvId,
              title: makeConversationTitle(trimmed),
              createdAt: new Date().toISOString(),
              updatedAt: new Date().toISOString(),
              messages: [userMessage, assistantMessage],
            },
            ...current,
          ]
        }
        return updateConversation(current, targetConvId, (c) => ({
          ...c,
          messages: [...c.messages, userMessage, assistantMessage],
          updatedAt: new Date().toISOString(),
        }))
      })

      setActiveConversationId(targetConvId)
      setInput('')
      setIsSending(true)

      let streamedText = ''

      try {
        await streamChatRequest(
          {
            question: trimmed,
            collection,
            chat_id: targetConvId,
          },
          {
            onMetadata: (data) => {
              setConversations((current) =>
                updateConversation(current, targetConvId, (c) =>
                  replaceMessage(c, assistantMsgId, (m) => ({
                    ...m,
                    sources: data.sources as SourceCitation[],
                    retrievalTimeSeconds: data.retrieval_time_seconds,
                    promptBuildTimeSeconds: data.prompt_build_time_seconds,
                    model: data.model,
                  })),
                ),
              )
            },
            onToken: (token) => {
              streamedText += token
              setConversations((current) =>
                updateConversation(current, targetConvId, (c) =>
                  replaceMessage(c, assistantMsgId, (m) => ({
                    ...m,
                    content: streamedText,
                    isStreaming: true,
                  })),
                ),
              )
            },
            onDone: (data) => {
              setConversations((current) =>
                updateConversation(current, targetConvId, (c) =>
                  replaceMessage(c, assistantMsgId, (m) => ({
                    ...m,
                    content: data.answer || streamedText,
                    confidenceScore: data.confidence_score,
                    totalRequestTimeSeconds: data.total_request_time_seconds,
                    retrievalTimeSeconds: data.retrieval_time_seconds ?? m.retrievalTimeSeconds,
                    promptBuildTimeSeconds: data.prompt_build_time_seconds ?? m.promptBuildTimeSeconds,
                    llmGenerationTimeSeconds: data.llm_generation_time_seconds,
                    isCached: data.is_cached,
                    isStreaming: false,
                  })),
                ),
              )
            },
            onError: (errMessage) => {
              setConversations((current) =>
                updateConversation(current, targetConvId, (c) =>
                  replaceMessage(c, assistantMsgId, (m) => ({
                    ...m,
                    content: m.content || 'Error: Unable to generate response.',
                    error: errMessage,
                    isStreaming: false,
                  })),
                ),
              )
            },
          },
          controller.signal,
        )
      } catch (err: unknown) {
        if (!(err instanceof Error && err.name === 'AbortError')) {
          setConversations((current) =>
            updateConversation(current, targetConvId, (c) =>
              replaceMessage(c, assistantMsgId, (m) => ({
                ...m,
                content: 'Failed to connect to local backend.',
                isStreaming: false,
              })),
            ),
          )
        }
      } finally {
        setIsSending(false)
        abortControllerRef.current = null
      }
    },
    [activeConversationId, isSending, stopGeneration, collection],
  )

  const regenerateAnswer = useCallback(
    async (assistantMessageId?: string) => {
      if (!activeConversation || isSending) return

      let userMsgText = ''
      if (assistantMessageId) {
        const msgIdx = activeConversation.messages.findIndex((m) => m.id === assistantMessageId)
        if (msgIdx > 0 && activeConversation.messages[msgIdx - 1].role === 'user') {
          userMsgText = activeConversation.messages[msgIdx - 1].content
        }
      }

      if (!userMsgText) {
        const lastUserMsg = [...activeConversation.messages].reverse().find((m) => m.role === 'user')
        if (lastUserMsg) userMsgText = lastUserMsg.content
      }

      if (userMsgText) {
        await submitQuestion(userMsgText)
      }
    },
    [activeConversation, isSending, submitQuestion],
  )

  function startNewConversation(): void {
    stopGeneration()
    setActiveConversationId(null)
  }

  function selectConversation(conversationId: string): void {
    stopGeneration()
    setActiveConversationId(conversationId)
  }

  function toggleTheme(): void {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }

  function copyText(value: string): Promise<void> {
    return navigator.clipboard.writeText(value)
  }

  function togglePin(conversationId: string): void {
    setConversations((current) =>
      current.map((c) => (c.id === conversationId ? { ...c, pinned: !c.pinned } : c))
    )
  }

  function exportConversation(format: 'json' | 'markdown' = 'markdown'): void {
    if (!activeConversation) return

    let content = ''
    let filename = ''
    let mimeType = ''

    if (format === 'json') {
      content = JSON.stringify(activeConversation, null, 2)
      filename = `conversation-${activeConversation.id.slice(0, 8)}.json`
      mimeType = 'application/json'
    } else {
      const lines: string[] = [
        `# ${activeConversation.title}`,
        ``,
        `_Exported on ${new Date().toLocaleString()}_`,
        ``,
        `---`,
        ``,
      ]
      for (const msg of activeConversation.messages) {
        lines.push(`## ${msg.role === 'user' ? '🧑 You' : '🤖 Assistant'}`)
        lines.push(``)
        lines.push(msg.content)
        lines.push(``)
        if (msg.sources && msg.sources.length > 0) {
          lines.push(`**Sources:**`)
          for (const s of msg.sources) {
            lines.push(`- ${s.filename} (page ${s.page_number}, score ${s.relevance_score.toFixed(3)})`)
          }
          lines.push(``)
        }
        lines.push(`---`)
        lines.push(``)
      }
      content = lines.join('\n')
      filename = `conversation-${activeConversation.id.slice(0, 8)}.md`
      mimeType = 'text/markdown'
    }

    const blob = new Blob([content], { type: mimeType })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  }

  return {
    conversations,
    activeConversation,
    activeConversationId,
    backendOnline,
    input,
    isSending,
    theme,
    activeCollection: collection,
    onCollectionChange: setCollection,
    setInput,
    submitQuestion,
    stopGeneration,
    regenerateAnswer,
    startNewConversation,
    selectConversation,
    toggleTheme,
    togglePin,
    exportConversation,
    copyText,
  }
}
