import type { NightRun } from '../night'
import type { Sky } from './colours'
import { createMesh, createProgram } from './gl'
import { clamp } from './numbers'
import { SKY_FRAGMENT, SKY_VERTEX, STRING_FRAGMENT, stringVertex } from './shaders'

const SEGMENTS = 260
/** A message this long swings as far as it can. */
const FULL_SWING = 420
const GOLDEN = 0.61803

/** All measures are in CSS pixels, from the top left of the window. */
export type Frame = {
  size: [number, number]
  time: number
  sky: Sky
  scroll: number
  sun: number
  horizon: number
  strings: Record<string, number | readonly number[]>
}

/** Draws the sky and the strings. Returns null where WebGL 2 is missing. */
export function createPainter(canvas: HTMLCanvasElement, runs: NightRun[], played: string) {
  const gl = canvas.getContext('webgl2', {
    alpha: false,
    // The strings are soft already, and smoothing every pixel four times costs a lot.
    antialias: false,
    powerPreference: 'high-performance',
  })
  if (!gl || gl.isContextLost()) return null

  const placeInGroup = runs.map(
    (run, i) => runs.slice(0, i).filter((other) => other.approach === run.approach).length,
  )
  const longest = Math.max(...runs.map((run) => run.swings.length))
  const sky = createProgram(gl, SKY_VERTEX, SKY_FRAGMENT)
  const string = createProgram(
    gl,
    stringVertex(runs.length, Math.max(...placeInGroup) + 1),
    STRING_FRAGMENT,
  )

  const skyMesh = createMesh(gl, sky, [
    { name: 'corner', size: 2, data: new Float32Array([-1, -1, 3, -1, -1, 3]) },
  ])
  const ribbon = Array.from({ length: SEGMENTS + 1 }, (_, i) => i / SEGMENTS)
  const stringMesh = createMesh(gl, string, [
    { name: 'along', size: 2, data: new Float32Array(ribbon.flatMap((x) => [x, -1, x, 1])) },
    {
      name: 'run',
      size: 4,
      isPerCopy: true,
      data: new Float32Array(
        runs.flatMap((run, i) => [
          i,
          run.ending === 'full_plan' ? 1 : 0,
          run.approach,
          placeInGroup[i] ?? 0,
        ]),
      ),
    },
    {
      name: 'detail',
      size: 3,
      isPerCopy: true,
      data: new Float32Array(
        runs.flatMap((run, i) => [run.swings.length, (i * GOLDEN) % 1, run.id === played ? 1 : 0]),
      ),
    },
  ])

  const swings = new Float32Array(longest * runs.length)
  runs.forEach((run, row) => {
    run.swings.forEach((length, i) => {
      swings[row * longest + i] =
        Math.sign(length) * clamp(Math.abs(length) / FULL_SWING, 0.12, 1)
    })
  })
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture())
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.R32F, longest, runs.length, 0, gl.RED, gl.FLOAT, swings)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST)

  return ({ size, time, sky: colours, scroll, sun, horizon, strings }: Frame) => {
    gl.viewport(0, 0, canvas.width, canvas.height)
    gl.disable(gl.BLEND)
    gl.bindVertexArray(skyMesh)
    sky.set({
      uTop: colours.top,
      uMiddle: colours.middle,
      uBottom: colours.bottom,
      uStars: colours.stars,
      uSize: size,
      uTime: time,
      uScroll: scroll,
      uSun: sun,
      uHorizon: 1 - horizon / size[1],
    })
    gl.drawArrays(gl.TRIANGLES, 0, 3)

    gl.enable(gl.BLEND)
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR)
    gl.bindVertexArray(stringMesh)
    string.set({ uSize: size, uTime: time, uHorizon: horizon, ...strings })
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, ribbon.length * 2, runs.length)
  }
}
