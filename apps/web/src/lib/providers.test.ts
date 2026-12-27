import { expect, test } from 'vitest'
import type { ProviderInfo } from '../api/generated/types.gen'
import { aboutModel, chosenOr } from './providers'

const local: ProviderInfo = {
  name: 'ollama',
  model: 'gemma4',
  kind: 'local',
  recommended: false,
  ready: true,
  problem: null,
  max_runs_per_strategy: 50,
  is_priced: false,
}
const hosted: ProviderInfo = { ...local, name: 'openrouter', kind: 'hosted', recommended: true }
const demo: ProviderInfo = { ...local, name: 'fake' }

test('starts on the free model, whatever is recommended', () => {
  expect(chosenOr([demo, hosted, local], '')).toBe(local)
  expect(chosenOr([demo, { ...local, ready: false }, hosted], '')).toBe(hosted)
  expect(chosenOr([{ ...hosted, ready: false }, demo], '')).toBe(demo)
})

test('keeps to the model you picked, as long as it is still there', () => {
  expect(chosenOr([local, hosted], 'openrouter')).toBe(hosted)
  expect(chosenOr([local], 'openrouter')).toBe(local)
})

test('says which model is recommended, and who sees what you write', () => {
  expect(aboutModel(hosted)).toBe('Recommended. Hosted by openrouter, which sees what you write')
  expect(aboutModel(local)).toBe('Free and private, on this computer')
})

test('says what is wrong with a model that cannot be used', () => {
  expect(aboutModel({ ...hosted, ready: false, problem: 'Set the key.' })).toBe(
    'Recommended. Set the key.',
  )
  expect(aboutModel({ ...local, ready: false, problem: 'Start it.' })).toBe('Start it.')
})
