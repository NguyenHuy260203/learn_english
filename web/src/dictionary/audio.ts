/** Seam for audio playback so tests can mock/spy it (jsdom has no real playback). */
export function playAudio(url: string): void {
  void new Audio(url).play()?.catch(() => {});
}
