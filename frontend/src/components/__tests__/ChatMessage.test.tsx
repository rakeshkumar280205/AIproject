import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { ChatMessage } from '@/components/ChatMessage'
import type { ChatMessage as ChatMessageType } from '@/types/chat'

describe('ChatMessage component', () => {
  const userMessage: ChatMessageType = {
    id: 'msg-1',
    role: 'user',
    content: 'What is RAG pipeline?',
    timestamp: new Date().toISOString(),
  }

  const assistantMessage: ChatMessageType = {
    id: 'msg-2',
    role: 'assistant',
    content: 'RAG stands for Retrieval-Augmented Generation [1].',
    timestamp: new Date().toISOString(),
    confidenceScore: 0.92,
    totalRequestTimeSeconds: 1.25,
    retrievalTimeSeconds: 0.2,
    llmGenerationTimeSeconds: 0.95,
    sources: [],
  }

  it('renders user message correctly', () => {
    render(<ChatMessage message={userMessage} onCopy={vi.fn()} />)

    expect(screen.getByText('You')).toBeInTheDocument()
    expect(screen.getByText('What is RAG pipeline?')).toBeInTheDocument()
  })

  it('renders assistant message with copy & regenerate buttons', async () => {
    const onCopy = vi.fn().mockResolvedValue(undefined)
    const onRegenerate = vi.fn()

    render(
      <ChatMessage
        message={assistantMessage}
        onCopy={onCopy}
        onRegenerate={onRegenerate}
      />
    )

    expect(screen.getByText('Assistant')).toBeInTheDocument()
    expect(screen.getByText('RAG stands for Retrieval-Augmented Generation [1].')).toBeInTheDocument()
    expect(screen.getByText('Confidence: 92%')).toBeInTheDocument()
    expect(screen.getByText('Total: 1.25s')).toBeInTheDocument()

    // Copy button click
    const copyButton = screen.getByTitle('Copy response')
    fireEvent.click(copyButton)
    expect(onCopy).toHaveBeenCalledWith('RAG stands for Retrieval-Augmented Generation [1].')
    await waitFor(() => expect(screen.getByText('Copied')).toBeInTheDocument())

    // Regenerate button click
    const regenButton = screen.getByTitle('Regenerate answer')
    fireEvent.click(regenButton)
    expect(onRegenerate).toHaveBeenCalled()
  })

  it('renders streaming state loader when content is empty and isStreaming is true', () => {
    const streamingMessage: ChatMessageType = {
      id: 'msg-3',
      role: 'assistant',
      content: '',
      timestamp: new Date().toISOString(),
      isStreaming: true,
    }

    render(<ChatMessage message={streamingMessage} onCopy={vi.fn()} />)
    expect(screen.queryByText('RAG stands for')).not.toBeInTheDocument()
  })
})
