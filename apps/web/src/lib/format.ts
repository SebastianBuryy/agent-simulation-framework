/** Turns an engine name such as `final_raise_percent` into words. */
export function words(name: string): string {
  const text = name.replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function percent(share: number): string {
  return `${Math.round(share * 100)}%`
}

export function duration(seconds: number): string {
  if (seconds < 1) return 'a moment'
  if (seconds < 90) return `about ${Math.max(5, Math.round(seconds / 5) * 5)} seconds`
  return `about ${Math.round(seconds / 60)} minutes`
}

export function money(usd: number): string {
  if (usd > 0 && usd < 0.01) return 'under $0.01'
  return `$${usd.toFixed(2)}`
}

export function when(iso: string): string {
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso))
}

/** Run ids end in a zero-based number: `impact-first-002` is the third conversation. */
export function runNumber(runId: string): number {
  return Number(runId.slice(runId.lastIndexOf('-') + 1)) + 1
}

/** The model as the user knows it. The scripted provider is not a real one. */
export function modelName(model: string): string {
  return model === 'fake' ? 'the scripted demo' : model
}
