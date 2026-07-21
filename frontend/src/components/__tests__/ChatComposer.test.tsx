import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { ChatComposer } from '@/components/ChatComposer'

describe('ChatComposer component', () => {
  it('handles user input typing and form submission', () => {
    const onChange = vi.fn()
    const onSubmit = vi.fn()

    render(
      <ChatComposer
        value="Initial question"
        isSending={false}
        onChange={onChange}
        onSubmit={onSubmit}
        onStop={vi.fn()}
        onNewChat={vi.fn()}
        onToggleTheme={vi.fn()}
        backendOnline={true}
      />
    )

    const textarea = screen.getByPlaceholderText('Ask a question about your documents...')
    fireEvent.change(textarea, { target: { value: 'How does ChromaDB store vectors?' } })
    expect(onChange).toHaveBeenCalledWith('How does ChromaDB store vectors?')

    const sendButton = screen.getByRole('button', { name: /Send/i })
    fireEvent.click(sendButton)
    expect(onSubmit).toHaveBeenCalled()
  })

  it('renders Stop Generation button while sending and handles onStop click', () => {
    const onStop = vi.fn()

    render(
      <ChatComposer
        value="Searching..."
        isSending={true}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        onStop={onStop}
        onNewChat={vi.fn()}
        onToggleTheme={vi.fn()}
        backendOnline={true}
      />
    )

    const stopButton = screen.getByRole('button', { name: /Stop/i })
    expect(stopButton).toBeInTheDocument()

    fireEvent.click(stopButton)
    expect(onStop).toHaveBeenCalled()
  })
})
