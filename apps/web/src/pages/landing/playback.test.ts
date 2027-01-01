import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { night } from './night'
import { subtitles } from './subtitles'
import { readingTime, usePlayback } from './usePlayback'

const LINES = ['One', 'Two', 'Three']
const squash = (text: string) => text.replace(/\s/g, '')

beforeEach(() => void vi.useFakeTimers())
afterEach(() => void vi.useRealTimers())

const play = (isInView = true, isStill = false) =>
  renderHook((props) => usePlayback(LINES, props), { initialProps: { isInView, isStill } })
const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms))

test('subtitles keep every word and stay short', () => {
  const lines = subtitles(night.messages)
  night.messages.forEach(({ text }, i) => {
    const said = lines.filter(({ message }) => message === i).map((line) => line.text)
    expect(squash(said.join(''))).toBe(squash(text))
  })
  for (const { text } of lines) expect(text.length).toBeLessThanOrEqual(120)
  expect(lines.at(-1)?.end).toBe(1)
})

test('subtitles cut text without spaces too', () => {
  const lines = subtitles([{ speaker: 'Mia', text: 'a'.repeat(300) }])
  expect(lines.map(({ text }) => text.length)).toEqual([120, 120, 60])
})

test('plays to the end, and can be played again', () => {
  const { result } = play()
  wait(readingTime('One'))
  expect(result.current.line).toBe(1)
  wait(readingTime('Two'))
  expect(result.current).toMatchObject({ line: 2, isOver: true, isPlaying: false })
  act(() => result.current.toggle())
  expect(result.current).toMatchObject({ line: 0, isPlaying: true })
})

test('waits while it is out of view', () => {
  const { result, rerender } = play(false)
  wait(60_000)
  expect(result.current.line).toBe(0)
  rerender({ isInView: true, isStill: false })
  wait(readingTime('One'))
  expect(result.current.line).toBe(1)
})

test('stays where it was paused', () => {
  const { result } = play()
  act(() => result.current.toggle())
  wait(60_000)
  expect(result.current).toMatchObject({ line: 0, isPlaying: false })
})

test('starts at the end with reduced motion, and can still be played', () => {
  const { result } = play(true, true)
  expect(result.current.isOver).toBe(true)
  act(() => result.current.toggle())
  wait(readingTime('One'))
  expect(result.current.line).toBe(1)
})
