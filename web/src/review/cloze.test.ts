import { describe, expect, it } from 'vitest'
import { splitCloze } from './cloze'

describe('splitCloze', () => {
  it('splits around first match, keeping original casing', () => {
    expect(splitCloze('We Take Part in it and take part again', 'take part', true)).toEqual({
      before: 'We ',
      match: 'Take Part',
      after: ' in it and take part again',
    })
  })
  it('returns null when clozeMatch is false', () => {
    expect(splitCloze('take part', 'take part', false)).toBeNull()
  })
  it('returns null when term absent', () => {
    expect(splitCloze('nothing here', 'take part', true)).toBeNull()
  })
  it('handles term at start', () => {
    expect(splitCloze('Take part now', 'take part', true)).toEqual({ before: '', match: 'Take part', after: ' now' })
  })
  it('handles term at end', () => {
    expect(splitCloze('Please take part', 'take part', true)).toEqual({ before: 'Please ', match: 'take part', after: '' })
  })
  it('treats regex metacharacters literally', () => {
    expect(splitCloze('xaxb a.b y', 'a.b', true)).toEqual({ before: 'xaxb ', match: 'a.b', after: ' y' })
  })
})
