import { render, screen } from '@testing-library/react'
import { Tooltip } from 'radix-ui'
import { expect, it } from 'vitest'
import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Moods } from './Moods'

it('leaves out the blank moods that older scenarios can have', () => {
  const counterparts = [{ name: 'Tom', moods: ['tired', ''] }]
  const simulation = { scenario: { counterparts } } as unknown as SimulationDetail
  const runs = [
    { success: true, moods: { Tom: 'tired' } },
    { success: true, moods: { Tom: '' } },
  ] as unknown as RunSummary[]
  render(
    <Tooltip.Provider>
      <Moods simulation={simulation} runs={runs} />
    </Tooltip.Provider>,
  )
  expect(screen.getAllByRole('listitem')).toHaveLength(1)
})
