import { cleanup, render } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { Emphasis } from './Emphasis'

afterEach(cleanup)

const shown = (text: string) => render(<Emphasis text={text} />).container.innerHTML

it('stresses what a model put between stars', () => {
  expect(shown('I *really* need it')).toBe('I <em>really</em> need it')
  expect(shown('**No.** Not now')).toBe('<em>No.</em> Not now')
})

it('leaves other stars alone', () => {
  expect(shown('2 * 3 * 4')).toBe('2 * 3 * 4')
  expect(shown('Terms apply*')).toBe('Terms apply*')
})
