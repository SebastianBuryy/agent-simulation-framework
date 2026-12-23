import type { ProviderInfo } from '../api/generated/types.gen'

/** The first usable model. The scripted one comes last, since it only shows how things look. */
export function firstReady(providers: ProviderInfo[]): ProviderInfo | undefined {
  return providers.find((p) => p.ready && p.name !== 'fake') ?? providers.find((p) => p.ready)
}
