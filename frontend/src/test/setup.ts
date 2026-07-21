import '@testing-library/jest-dom/vitest'
import { vi } from 'vitest'

// Mock DOM APIs missing in JSDOM environment
window.scrollTo = vi.fn()
Element.prototype.scrollIntoView = vi.fn()

// Mock Clipboard API
Object.defineProperty(navigator, 'clipboard', {
  writable: true,
  value: {
    writeText: vi.fn().mockResolvedValue(undefined),
  },
})
