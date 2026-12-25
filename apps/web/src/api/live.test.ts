import { describe, expect, it } from 'vitest'
import type { Report, RunSummary, SimulationDetail } from './generated/types.gen'
import { applyEvent, type LiveState } from './live'

const report = { strategies: [] } as unknown as Report
const run = (id: string, success = false) => ({ id, success, strategy: 'A' }) as RunSummary
const turn = (index: number, text = 'hi') => ({ index, speaker: 'Sam', text })
const state = (runs: RunSummary[] = []): LiveState => ({
  simulation: { status: 'running', runs, runs_finished: runs.length, successes: 0, report } as unknown as SimulationDetail,
  active: {},
})

describe('applyEvent', () => {
  it('replaces everything with a snapshot', () => {
    const { simulation } = state()
    const active = [{ id: 'a-000', strategy: 'A', traits: {}, turns: [turn(0)] }]
    const next = applyEvent(undefined, { type: 'snapshot', simulation, active })
    expect(next?.active['a-000']?.turns).toHaveLength(1)
  })

  it('adds turns in order and ignores repeats', () => {
    let s = applyEvent(state(), { type: 'run_started', run_id: 'a-000', strategy: 'A', traits: {} })
    s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: turn(0) })
    s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: turn(0) })
    s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: turn(1) })
    expect(s?.active['a-000']?.turns.map((t) => t.index)).toEqual([0, 1])
  })

  it('keeps the message that follows a note with the same index', () => {
    let s = applyEvent(state(), { type: 'run_started', run_id: 'a-000', strategy: 'A', traits: {} })
    const note = { index: 6, speaker: 'system', text: 'Priya joins the conversation.' }
    s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: note })
    s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: turn(6) })
    expect(s?.active['a-000']?.turns).toHaveLength(2)
  })

  it('moves a finished run out of the active ones and counts it once', () => {
    let s = applyEvent(state(), { type: 'run_started', run_id: 'a-000', strategy: 'A', traits: {} })
    s = applyEvent(s, { type: 'run_finished', run: run('a-000', true), report })
    s = applyEvent(s, { type: 'run_finished', run: run('a-000', true), report })
    expect(s?.active).toEqual({})
    expect(s?.simulation.runs_finished).toBe(1)
    expect(s?.simulation.successes).toBe(1)
    expect(s?.simulation.compromises).toBe(0)
  })

  it('counts only the runs that got a result as scored', () => {
    let s = applyEvent(state(), { type: 'run_finished', run: run('a-000', false), report })
    s = applyEvent(s, { type: 'run_finished', run: { ...run('a-001'), success: null }, report })
    expect(s?.simulation.runs_finished).toBe(2)
    expect(s?.simulation.runs_scored).toBe(1)
  })

  it('keeps both notes when two people join at once', () => {
    let s = applyEvent(state(), { type: 'run_started', run_id: 'a-000', strategy: 'A', traits: {} })
    for (const text of ['Priya joins the conversation.', 'Tom joins the conversation.']) {
      s = applyEvent(s, { type: 'turn', run_id: 'a-000', turn: { index: 6, speaker: 'system', text } })
    }
    expect(s?.active['a-000']?.turns).toHaveLength(2)
  })

  it('does not revive a run that already finished', () => {
    const s = applyEvent(state([run('a-000')]), { type: 'run_started', run_id: 'a-000', strategy: 'A', traits: {} })
    expect(s?.active).toEqual({})
  })
})
