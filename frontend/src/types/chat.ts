export interface SourceCitation {
  chunk_id: string
  document_id: string
  filename: string
  page_number: number
  chunk_index: number
  text: string
  relevance_score: number
  chunk_preview?: string
  highlight_words?: string[]
  metadata: Record<string, string>
}

export interface ChatRequest {
  question: string
  top_k?: number
  metadata_filter?: Record<string, string> | null
  collection?: string
  chat_id?: string
}

export interface ChatResponse {
  question: string
  answer: string
  sources: SourceCitation[]
  confidence_score: number
  response_time_seconds: number
  retrieval_time_seconds?: number
  prompt_build_time_seconds?: number
  llm_generation_time_seconds?: number
  total_request_time_seconds?: number
  is_cached?: boolean
  model: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources: SourceCitation[]
  confidenceScore?: number
  responseTimeSeconds?: number
  retrievalTimeSeconds?: number
  promptBuildTimeSeconds?: number
  llmGenerationTimeSeconds?: number
  totalRequestTimeSeconds?: number
  isCached?: boolean
  model?: string
  isStreaming?: boolean
  createdAt: string
  error?: string
}

export interface Conversation {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messages: ChatMessage[]
  pinned?: boolean
}

export interface ChatHistoryState {
  conversations: Conversation[]
  activeConversationId: string | null
  theme: 'dark' | 'light'
}
