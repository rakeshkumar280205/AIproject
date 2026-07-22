import { api } from '@/services/api'
import type { ChatRequest, ChatResponse, SourceCitation } from '@/types/chat'

export async function sendChatRequest(payload: ChatRequest): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>('/chat', payload)
  return response.data
}

export async function checkHealth(): Promise<boolean> {
  await api.get('/health')
  return true
}

export interface StreamChatCallbacks {
  onMetadata?: (data: {
    sources: SourceCitation[]
    retrieval_time_seconds?: number
    prompt_build_time_seconds?: number
    model: string
  }) => void
  onToken?: (token: string) => void
  onDone?: (data: {
    answer: string
    confidence_score: number
    total_request_time_seconds?: number
    retrieval_time_seconds?: number
    prompt_build_time_seconds?: number
    llm_generation_time_seconds?: number
    is_cached?: boolean
  }) => void
  onError?: (error: string) => void
}

export async function streamChatRequest(
  payload: ChatRequest,
  callbacks: StreamChatCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const token = localStorage.getItem('eka_access_token')
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    const errorText = await response.text().catch(() => 'Server error')
    callbacks.onError?.(errorText || `HTTP error ${response.status}`)
    return
  }

  if (!response.body) {
    callbacks.onError?.('No response body received')
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let currentEvent = 'message'

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed) continue

        if (trimmed.startsWith('event:')) {
          currentEvent = trimmed.slice(6).trim()
        } else if (trimmed.startsWith('data:')) {
          const rawData = trimmed.slice(5).trim()
          try {
            const parsed = JSON.parse(rawData)
            if (currentEvent === 'metadata') {
              callbacks.onMetadata?.(parsed)
            } else if (currentEvent === 'token') {
              callbacks.onToken?.(parsed.token ?? '')
            } else if (currentEvent === 'done') {
              callbacks.onDone?.(parsed)
            } else if (currentEvent === 'error') {
              callbacks.onError?.(parsed.error || parsed.detail || 'Streaming error')
            }
          } catch {
            if (currentEvent === 'token') {
              callbacks.onToken?.(rawData)
            }
          }
        }
      }
    }
  } catch (err: unknown) {
    if (
      err instanceof Error &&
      (err.name === 'AbortError' || err.name === 'DOMException' || err.message === 'Aborted' || err.message.includes('aborted'))
    ) {
      return
    }
    if (typeof err === 'object' && err !== null && 'name' in err && (err as { name: string }).name === 'AbortError') {
      return
    }
    callbacks.onError?.(err instanceof Error ? err.message : 'Unknown stream error')
  }
}
