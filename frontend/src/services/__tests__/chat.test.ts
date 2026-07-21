import { describe, it, expect, vi, beforeEach } from 'vitest'
import { sendChatRequest, streamChatRequest } from '@/services/chat'
import { api } from '@/services/api'

vi.mock('@/services/api', () => ({
  api: {
    post: vi.fn(),
    get: vi.fn(),
  },
}))

describe('chat service', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('sendChatRequest sends POST request to /chat', async () => {
    const mockResponse = {
      question: 'Test question',
      answer: 'Test answer',
      sources: [],
      confidence_score: 0.95,
      response_time_seconds: 0.5,
      retrieval_time_seconds: 0.1,
      prompt_build_time_seconds: 0.05,
      llm_generation_time_seconds: 0.35,
      total_request_time_seconds: 0.5,
      is_cached: false,
      model: 'qwen3',
    }
    vi.mocked(api.post).mockResolvedValueOnce({ data: mockResponse })

    const result = await sendChatRequest({ question: 'Test question' })

    expect(api.post).toHaveBeenCalledWith('/chat', { question: 'Test question' })
    expect(result).toEqual(mockResponse)
  })

  it('streamChatRequest processes SSE events (metadata, token, done)', async () => {
    const sseContent =
      'event: metadata\ndata: {"sources":[],"model":"qwen3"}\n\n' +
      'event: token\ndata: {"token":"Hello "}\n\n' +
      'event: token\ndata: {"token":"world"}\n\n' +
      'event: done\ndata: {"answer":"Hello world","confidence_score":0.99}\n\n'

    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(sseContent))
        controller.close()
      },
    })

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce({
        ok: true,
        body: stream,
      }),
    )

    const onMetadata = vi.fn()
    const onToken = vi.fn()
    const onDone = vi.fn()
    const onError = vi.fn()

    await streamChatRequest(
      { question: 'Stream test' },
      { onMetadata, onToken, onDone, onError },
    )

    expect(onMetadata).toHaveBeenCalledWith({ sources: [], model: 'qwen3' })
    expect(onToken).toHaveBeenCalledWith('Hello ')
    expect(onToken).toHaveBeenCalledWith('world')
    expect(onDone).toHaveBeenCalledWith({ answer: 'Hello world', confidence_score: 0.99 })
    expect(onError).not.toHaveBeenCalled()
  })

  it('streamChatRequest handles cancellation via AbortController', async () => {
    const controller = new AbortController()
    const abortErr = new Error('The user aborted a request.')
    abortErr.name = 'AbortError'

    const stream = new ReadableStream({
      start(ctrl) {
        ctrl.enqueue(new TextEncoder().encode('event: token\ndata: {"token":"Chunk"}\n\n'))
        controller.abort()
        ctrl.error(abortErr)
      },
    })

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce({
        ok: true,
        body: stream,
      }),
    )

    const onToken = vi.fn()
    const onError = vi.fn()

    await streamChatRequest(
      { question: 'Abort test' },
      { onToken, onError },
      controller.signal,
    )

    expect(onError).not.toHaveBeenCalled()
  })
})
