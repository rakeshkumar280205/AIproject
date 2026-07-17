export interface SourceCitation {
  chunk_id: string
  document_id: string
  filename: string
  page_number: number
  chunk_index: number
  text: string
  relevance_score: number
  metadata: Record<string, string>
}

export interface ChatRequest {
  question: string
  top_k?: number
  metadata_filter?: Record<string, string> | null
}

export interface ChatResponse {
  question: string
  answer: string
  sources: SourceCitation[]
  confidence_score: number
  response_time_seconds: number
  model: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources: SourceCitation[]
  confidenceScore?: number
  responseTimeSeconds?: number
  model?: string
  isStreaming?: boolean
  createdAt: string
}

export interface Conversation {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messages: ChatMessage[]
}

export interface ChatHistoryState {
  conversations: Conversation[]
  activeConversationId: string | null
  theme: 'dark' | 'light'
}
