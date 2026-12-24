import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { Persona, Scenario } from '../../api/generated/types.gen'
import { More } from './More'

it('does not count a blank line as a mood', () => {
  const counterparts = [{ name: 'Tom', moods: ['tired'] }] as Persona[]
  const scenario = { counterparts, outcomes: [], limits: { max_turns: 16 } } as unknown as Scenario
  const change = vi.fn()
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  render(<More scenario={scenario} onChange={vi.fn()} onPersonChange={change} />)
  const box = screen.getByLabelText(/Moods Tom/)
  fireEvent.change(box, { target: { value: 'tired\n' } })
  expect(change).toHaveBeenLastCalledWith(0, { name: 'Tom', moods: ['tired'] })
  // The line break itself stays, so that the next mood can be typed.
  expect((box as HTMLTextAreaElement).value).toBe('tired\n')
})
