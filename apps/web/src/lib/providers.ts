import type { ProviderInfo } from '../api/generated/types.gen'

/**
 * The model you picked, or else the first usable one. One on this computer comes first, because
 * it is free. The scripted one comes last, since it only shows how things look.
 */
export function chosenOr(providers: ProviderInfo[], chosen: string): ProviderInfo | undefined {
  const ready = providers.filter((p) => p.ready)
  const models = ready.filter((p) => p.name !== 'fake')
  return (
    providers.find((p) => p.name === chosen) ??
    models.find((p) => p.kind === 'local') ??
    models[0] ??
    ready[0]
  )
}

export function modelName({ name, model }: ProviderInfo): string {
  return name === 'fake' ? 'Demo' : model
}

/** What is wrong with a model or, if nothing is, where it runs. */
export function aboutModel(provider: ProviderInfo): string {
  const about = provider.problem ?? whereItRuns(provider)
  return provider.recommended ? `Recommended. ${about}` : about
}

function whereItRuns({ name, kind }: ProviderInfo): string {
  if (name === 'fake') return 'Scripted replies, no model needed'
  return kind === 'local'
    ? 'Free and private, on this computer'
    : `Hosted by ${name}, which sees what you write`
}
