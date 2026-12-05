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

describe('NFC handling', () => {
  const nfc = 'điều'
  const nfd = 'điều'.normalize('NFD')
  it('NFD input normalizes equal to NFC', () => {
    expect(nfd).not.toBe(nfc)
    expect(normalizeAnswer(nfd)).toBe(nfc)
  })
  it('keeps a trailing combining mark at the edge', () => {
    expect(normalizeAnswer('là'.normalize('NFD'))).toBe('là')
  })
  it('accepts NFD typed vs NFC expected', () => {
    expect(isAcceptable(nfd, nfc)).toBe(true)
  })
  it('still rejects a wrong tone', () => {
    expect(isAcceptable('diều', nfc)).toBe(false)
    expect(isAcceptable('điêu', nfc)).toBe(false)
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
