export function splitCloze(
  example: string,
  term: string,
  clozeMatch: boolean,
): { before: string; match: string; after: string } | null {
  if (!clozeMatch || term === '') return null
  const idx = example.toLowerCase().indexOf(term.toLowerCase())
  if (idx < 0) return null
  const end = idx + term.length
  return { before: example.slice(0, idx), match: example.slice(idx, end), after: example.slice(end) }
}
