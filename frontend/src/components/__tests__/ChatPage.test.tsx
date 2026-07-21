import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { ChatPage } from '@/pages/ChatPage'

vi.mock('@/hooks/useChat', () => ({
  useChat: () => ({
    conversations: [
      {
        id: 'conv-1',
        title: 'New Chat',
        messages: [],
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
      },
    ],
    activeConversationId: 'conv-1',
    activeConversation: {
      id: 'conv-1',
      title: 'New Chat',
      messages: [],
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    },
    input: '',
    isSending: false,
    backendOnline: true,
    setInput: vi.fn(),
    submitQuestion: vi.fn(),
    stopGeneration: vi.fn(),
    regenerateAnswer: vi.fn(),
    copyText: vi.fn(),
    startNewConversation: vi.fn(),
    selectConversation: vi.fn(),
    toggleTheme: vi.fn(),
  }),
}))

describe('ChatPage component', () => {
  it('renders application header and empty chat prompt', () => {
    render(<ChatPage />)

    expect(screen.getByText('Enterprise Knowledge Assistant')).toBeInTheDocument()
    expect(screen.getByText('Local RAG Assistant')).toBeInTheDocument()
    expect(screen.getByText('Ask a question')).toBeInTheDocument()
    expect(screen.getByText(/Search the uploaded documents/i)).toBeInTheDocument()
  })
})
