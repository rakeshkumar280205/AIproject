import { useEffect, useMemo, useRef, useState } from 'react'

import { checkHealth, sendChatRequest } from '@/services/chat'
import type { ChatMessage, Conversation, ChatHistoryState, SourceCitation } from '@/types/chat'

const STORAGE_KEY = 'eka.chat.history.v1'
const THEME_KEY = 'eka.theme.v1'

function createId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : String(Date.now() + Math.random())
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

function updateConversation(conversations: Conversation[], conversationId: string, updater: (conversation: Conversation) => Conversation): Conversation[] {
  return conversations.map((conversation) => (conversation.id === conversationId ? updater(conversation) : conversation))
}

function insertMessage(conversation: Conversation, message: ChatMessage): Conversation {
  return {
    ...conversation,
    messages: [...conversation.messages, message],
    updatedAt: new Date().toISOString(),
  }
}

function replaceMessage(conversation: Conversation, messageId: string, updater: (message: ChatMessage) => ChatMessage): Conversation {
  return {
    ...conversation,
    messages: conversation.messages.map((message) => (message.id === messageId ? updater(message) : message)),
    updatedAt: new Date().toISOString(),
  }
}

function buildAssistantMessage(params: { id: string; createdAt: string }): ChatMessage {
  return {
    id: params.id,
    role: 'assistant',
    content: '',
    sources: [],
    isStreaming: true,
    createdAt: params.createdAt,
  }
}

function streamText(nextText: string, onUpdate: (value: string) => void, onComplete: () => void): number | null {
  let index = 0
  const totalLength = nextText.length
  if (!totalLength) {
    onUpdate('')
    onComplete()
    return null
  }

  const step = Math.max(2, Math.ceil(totalLength / 50))
  const timer = window.setInterval(() => {
    index = Math.min(totalLength, index + step)
    onUpdate(nextText.slice(0, index))
    if (index >= totalLength) {
      window.clearInterval(timer)
      onComplete()
    }
  }, 18)

  return timer
}

export function useChat() {
  const initialState = useMemo(loadHistory, [])
  const [conversations, setConversations] = useState<Conversation[]>(initialState.conversations)
  const [activeConversationId, setActiveConversationId] = useState<string | null>(initialState.activeConversationId)
  const [theme, setTheme] = useState<'dark' | 'light'>(initialState.theme)
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const streamAbortRef = useRef<number | null>(null)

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
          if (mounted) {
            setBackendOnline(true)
          }
        })
        .catch(() => {
          if (mounted) {
            setBackendOnline(false)
          }
        })
    }

    verifyHealth()
    const timer = window.setInterval(verifyHealth, 5000)

    return () => {
      mounted = false
      window.clearInterval(timer)
    }
  }, [])

  useEffect(
    () => () => {
      if (streamAbortRef.current !== null) {
        window.clearInterval(streamAbortRef.current)
      }
    },
    [],
  )

  const activeConversation = useMemo(() => {
    if (!activeConversationId) {
      return null
    }
    return conversations.find((conversation) => conversation.id === activeConversationId) ?? null
  }, [activeConversationId, conversations])

  async function submitQuestion(question: string): Promise<void> {
    const trimmedQuestion = question.trim()
    if (!trimmedQuestion || isSending) {
      return
    }

    const conversationId = activeConversationId ?? createId()
    const userMessage: ChatMessage = {
      id: createId(),
      role: 'user',
      content: trimmedQuestion,
      sources: [],
      createdAt: new Date().toISOString(),
    }
    const assistantMessageId = createId()
    const assistantPlaceholder = buildAssistantMessage({ id: assistantMessageId, createdAt: new Date().toISOString() })

    setConversations((current) => {
      const existing = current.find((conversation) => conversation.id === conversationId)
      if (!existing) {
        return [
          {
            id: conversationId,
            title: makeConversationTitle(trimmedQuestion),
            createdAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
            messages: [userMessage, assistantPlaceholder],
          },
          ...current,
        ]
      }

      return updateConversation(current, conversationId, (conversation) =>
        insertMessage(insertMessage(conversation, userMessage), assistantPlaceholder),
      )
    })

    setActiveConversationId(conversationId)
    setInput('')
    setIsSending(true)

    try {
      const response = await sendChatRequest({ question: trimmedQuestion })
      const answer = response.answer

      await new Promise<void>((resolve) => {
        if (streamAbortRef.current !== null) {
          window.clearInterval(streamAbortRef.current)
        }
        streamAbortRef.current = streamText(
          answer,
          (visibleText) => {
            setConversations((current) =>
              updateConversation(current, conversationId, (conversation) =>
                replaceMessage(conversation, assistantMessageId, (message) => ({
                  ...message,
                  content: visibleText,
                  sources: response.sources as SourceCitation[],
                  confidenceScore: response.confidence_score,
                  responseTimeSeconds: response.response_time_seconds,
                  model: response.model,
                  isStreaming: true,
                })),
              ),
            )
          },
          () => {
            if (streamAbortRef.current !== null) {
              window.clearInterval(streamAbortRef.current)
              streamAbortRef.current = null
            }
            setConversations((current) =>
              updateConversation(current, conversationId, (conversation) =>
                replaceMessage(conversation, assistantMessageId, (message) => ({
                  ...message,
                  content: answer,
                  sources: response.sources as SourceCitation[],
                  confidenceScore: response.confidence_score,
                  responseTimeSeconds: response.response_time_seconds,
                  model: response.model,
                  isStreaming: false,
                })),
              ),
            )
            resolve()
          },
        )
      })

      if (activeConversationId === null) {
        setActiveConversationId(conversationId)
      }
      setConversations((current) =>
        updateConversation(current, conversationId, (conversation) => ({
          ...conversation,
          title: conversation.messages.length > 0 ? conversation.title : makeConversationTitle(trimmedQuestion),
        })),
      )
    } catch {
      setConversations((current) =>
        updateConversation(current, conversationId, (conversation) =>
          replaceMessage(conversation, assistantMessageId, (message) => ({
            ...message,
            content: 'I could not reach the backend service.',
            isStreaming: false,
          })),
        ),
      )
    } finally {
      setIsSending(false)
    }
  }

  function startNewConversation(): void {
    setActiveConversationId(null)
  }

  function selectConversation(conversationId: string): void {
    setActiveConversationId(conversationId)
  }

  function toggleTheme(): void {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }

  function copyText(value: string): Promise<void> {
    return navigator.clipboard.writeText(value)
  }

  return {
    conversations,
    activeConversation,
    activeConversationId,
    backendOnline,
    input,
    isSending,
    theme,
    setInput,
    submitQuestion,
    startNewConversation,
    selectConversation,
    toggleTheme,
    copyText,
  }
}
