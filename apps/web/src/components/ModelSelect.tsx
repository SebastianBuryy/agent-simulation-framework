import type { ProviderInfo } from '../api/generated/types.gen'
import { aboutModel, modelName } from '../lib/providers'
import { Select } from './Controls'

export function ModelSelect({
  providers,
  value,
  onChange,
}: {
  providers: ProviderInfo[]
  value: string
  onChange: (name: string) => void
}) {
  return (
    <Select
      label="Model"
      value={value}
      options={providers.map((provider) => ({
        value: provider.name,
        label: modelName(provider),
        detail: aboutModel(provider),
      }))}
      onChange={onChange}
    />
  )
}
