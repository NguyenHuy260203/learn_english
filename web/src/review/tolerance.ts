/** Casefold, collapse whitespace, strip edge non-letter/number chars. Keeps diacritics. */
export function normalizeAnswer(s: string): string {
  return s
    .normalize('NFC')
    .toLowerCase()
    .replace(/\s+/gu, ' ')
    .replace(/^[^\p{L}\p{N}\p{M}]+|[^\p{L}\p{N}\p{M}]+$/gu, '')
}

export function isAcceptable(typed: string, expected: string): boolean {
  const t = normalizeAnswer(typed)
  if (t === '') return false
  return t === normalizeAnswer(expected)
}
