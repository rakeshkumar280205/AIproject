import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { SourceCitations } from '@/components/SourceCitations'
import type { SourceCitation } from '@/types/chat'

describe('SourceCitations component', () => {
  const mockSources: SourceCitation[] = [
    {
      chunk_id: 'c-1',
      document_id: 'd-1',
      filename: 'enterprise_guide.pdf',
      page_number: 14,
      chunk_index: 0,
      text: 'Enterprise Knowledge Assistant provides grounded answers.',
      relevance_score: 0.94,
      chunk_preview: 'Enterprise Knowledge Assistant provides...',
      highlight_words: ['enterprise', 'grounded'],
    },
  ]

  it('renders citation cards with filename, page number, relevance score', () => {
    render(<SourceCitations sources={mockSources} />)

    expect(screen.getByText('Retrieved Sources (1)')).toBeInTheDocument()
    expect(screen.getByText(/enterprise_guide\.pdf/)).toBeInTheDocument()
    expect(screen.getByText('Page 14')).toBeInTheDocument()
    expect(screen.getByText('Score 0.940')).toBeInTheDocument()
  })

  it('expands source snippet on card button click', () => {
    render(<SourceCitations sources={mockSources} />)

    const expandBtn = screen.getByText('Expand full chunk')
    fireEvent.click(expandBtn)

    expect(screen.getByText('Enterprise Knowledge Assistant provides grounded answers.')).toBeInTheDocument()
    expect(screen.getByText('enterprise')).toBeInTheDocument()
    expect(screen.getByText('grounded')).toBeInTheDocument()
  })

  it('returns null when sources list is empty', () => {
    const { container } = render(<SourceCitations sources={[]} />)
    expect(container.firstChild).toBeNull()
  })
})
