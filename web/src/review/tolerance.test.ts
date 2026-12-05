import { describe, expect, it } from 'vitest'
import { isAcceptable, normalizeAnswer } from './tolerance'

describe('normalizeAnswer', () => {
  it('casefolds, trims, strips edge punctuation, keeps internal comma', () => {
    expect(normalizeAnswer('  Hello, World!  ')).toBe('hello, world')
  })
  it('collapses internal whitespace', () => {
    expect(normalizeAnswer('a   b')).toBe('a b')
  })
  it('preserves Vietnamese diacritics', () => {
    expect(normalizeAnswer('Điều')).toBe('điều')
  })
})

describe('isAcceptable', () => {
  it('accepts exact match', () => {
    expect(isAcceptable('hello world', 'hello world')).toBe(true)
  })
  it('accepts case, trailing punctuation and extra space differences', () => {
    expect(isAcceptable('  Hello   World. ', 'hello world')).toBe(true)
  })
  it('rejects different diacritics', () => {
    expect(isAcceptable('dieu', 'điều')).toBe(false)
  })
  it('rejects empty or whitespace-only typed', () => {
    expect(isAcceptable('', 'hello')).toBe(false)
    expect(isAcceptable('   ', '')).toBe(false)
  })
})
