import { cleanup, render, screen } from '@testing-library/react'
import { Tooltip } from 'radix-ui'
import { afterEach, expect, it } from 'vitest'
import type { RunSummary, SimulationDetail } from '../../api/generated/types.gen'
import { Moods } from './Moods'

afterEach(cleanup)

it('leaves out the blank moods that older scenarios can have', () => {
  const counterparts = [{ name: 'Tom', moods: ['tired', ''] }]
  const simulation = {
    scenario: { counterparts },
    report: { telling_moods: ['Tom'] },
  } as unknown as SimulationDetail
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

it('says in one line that a mood made no clear difference', () => {
  const counterparts = [{ name: 'Tom', moods: ['tired', 'calm'] }]
  const simulation = {
    scenario: { counterparts },
    report: { telling_moods: [] },
  } as unknown as SimulationDetail
  const runs = [{ success: true, moods: { Tom: 'tired' } }] as unknown as RunSummary[]
  render(<Moods simulation={simulation} runs={runs} />)
  screen.getByText(/Tom’s mood made no clear difference/)
  expect(screen.queryByRole('listitem')).toBeNull()
})
