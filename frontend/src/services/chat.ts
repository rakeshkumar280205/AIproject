import { api } from '@/services/api'
import type { ChatRequest, ChatResponse } from '@/types/chat'

export async function sendChatRequest(payload: ChatRequest): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>('/chat', payload)
  return response.data
}

export async function checkHealth(): Promise<boolean> {
  await api.get('/health')
  return true
}
