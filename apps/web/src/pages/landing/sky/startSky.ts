import type { Night } from '../night'
import { clockAt, css, inkAt, skyAt } from './colours'
import { clamp, mix, smooth } from './numbers'
import { createPainter } from './painter'
import { progressOf } from './progress'

const LOOP_STEPS = 5
const MAX_DENSITY = 2
const MIN_DENSITY = 0.75
/** Frames slower than this for a while lower the resolution. */
const SLOW_FRAME_S = 1 / 40
const FRAMES_PER_CHECK = 45
const STILL_TIME = 8

/** Places the labels on the ring, with the same tilt as in the shader. */
function onRing(step: number, mouse: { x: number; y: number }) {
  const angle = (step / LOOP_STEPS - 0.25) * Math.PI * 2
  const tilt = 0.95 + (mouse.y - 0.5) * 0.25
  const yaw = (mouse.x - 0.5) * 0.3
  const depth = Math.sin(angle) * Math.sin(tilt)
  const z = depth * Math.cos(yaw) - Math.cos(angle) * Math.sin(yaw)
  const scale = 3.2 / (3.2 + z)
  return {
    x: (Math.cos(angle) * Math.cos(yaw) + depth * Math.sin(yaw)) * scale,
    y: Math.sin(angle) * Math.cos(tilt) * scale,
  }
}

/**
 * Draws the night behind the page until the returned function is called. The page says what it
 * wants with data attributes: `data-stage` and `data-minute` on sections, and `data-sky` on the
 * places that the strings go to. Without WebGL the page gets `data-plain` and a simple gradient.
 */
export function startSky(canvas: HTMLCanvasElement, page: HTMLElement, night: Night) {
  const all = (name: string) => [...page.querySelectorAll<HTMLElement>(`[data-sky='${name}']`)]
  const one = (name: string) => {
    const [element] = all(name)
    if (!element) throw new Error(`The page has no place for the ${name}`)
    return element
  }
  const sections = [...page.querySelectorAll<HTMLElement>('[data-stage]')]
  const places = {
    fan: one('fan'),
    solo: one('solo'),
    ring: one('ring'),
    horizon: one('horizon'),
    results: one('results'),
    clock: one('clock'),
    bar: one('bar'),
    groups: all('group'),
    labels: all('label'),
  }
  const isStill = matchMedia('(prefers-reduced-motion: reduce)').matches
  const playedIndex = night.runs.findIndex((run) => run.id === night.played)
  const pointer = { x: 0.5, y: 0.5 }
  const now = { stage: 0, minute: 0, spoken: 0, turn: 0, picking: 0, mouse: { ...pointer } }
  const pace = { seconds: 0, frames: 0, density: Math.min(MAX_DENSITY, devicePixelRatio || 1) }
  let paint: ReturnType<typeof createPainter> = null
  try {
    paint = createPainter(canvas, night.runs, night.played)
  } catch (error) {
    console.warn('The night is shown without strings.', error)
  }
  page.toggleAttribute('data-plain', !paint)

  const resize = () => {
    canvas.width = Math.round(innerWidth * pace.density)
    canvas.height = Math.round(innerHeight * pace.density)
  }
  const follow = (event: PointerEvent) => {
    pointer.x = event.clientX / innerWidth
    pointer.y = event.clientY / innerHeight
  }
  const lose = () => {
    paint = null
    page.toggleAttribute('data-plain', true)
  }
  const keepPace = (seconds: number) => {
    pace.seconds += seconds
    pace.frames += 1
    if (pace.frames < FRAMES_PER_CHECK) return
    if (pace.seconds / pace.frames > SLOW_FRAME_S && pace.density > MIN_DENSITY) {
      pace.density = Math.max(MIN_DENSITY, pace.density * 0.75)
      resize()
    }
    pace.seconds = 0
    pace.frames = 0
  }

  // Changing a style makes the browser look at the page again, so only real changes are written.
  const written = new Map<string, string>()
  const write = (name: string, value: string, apply: (value: string) => void) => {
    if (written.get(name) === value) return
    written.set(name, value)
    apply(value)
  }

  const born = performance.now()
  let last = born
  let request = 0

  function frame(ms: number) {
    const elapsed = Math.max(0, ms - last) / 1000
    last = ms
    // A long gap means that the tab was hidden, and not that the computer is slow.
    if (elapsed < 0.5) keepPace(elapsed)
    const time = isStill ? STILL_TIME : (ms - born) / 1000
    const lag = (speed: number) => (isStill ? 1 : 1 - Math.exp(-Math.min(0.1, elapsed) * speed))
    const width = innerWidth
    const height = innerHeight

    const target = progressOf(
      sections.map((section) => ({
        top: section.getBoundingClientRect().top,
        stage: Number(section.dataset.stage),
        minute: Number(section.dataset.minute),
      })),
      height,
    )
    now.stage = mix(now.stage, target.stage, lag(7))
    now.minute = mix(now.minute, target.minute, lag(7))
    now.spoken = mix(now.spoken, Number(places.solo.dataset.spoken), lag(0.9))
    now.mouse.x = mix(now.mouse.x, pointer.x, lag(3))
    now.mouse.y = mix(now.mouse.y, pointer.y, lag(3))
    const step = Number(places.ring.dataset.step)
    now.turn = mix(now.turn, step / LOOP_STEPS, lag(3.4))
    const picked = Number(places.results.dataset.picked ?? -1)
    now.picking = mix(now.picking, picked < 0 ? 0 : 1, lag(9))

    const sky = skyAt(now.minute)
    const ring = places.ring.getBoundingClientRect()
    const radius = Math.min(ring.width, ring.height * 1.25) * 0.42
    const centre = { x: ring.left + ring.width / 2, y: ring.top + ring.height / 2 }
    const isRingInView = ring.top < height * 0.8 && ring.bottom > height * 0.2
    const seen = isRingInView ? smooth(1 - Math.abs(now.stage - 3) * 3) : 0
    // Everything is measured before anything is changed, so the page is laid out once a frame.
    const widths = places.labels.map((label) => label.offsetWidth)
    const boxes = {
      fan: places.fan.getBoundingClientRect(),
      solo: places.solo.getBoundingClientRect(),
      horizon: places.horizon.getBoundingClientRect().top,
      groups: places.groups.map((group) => group.getBoundingClientRect()),
    }

    write('clock', clockAt(now.minute), (text) => (places.clock.textContent = text))
    write('ink', css(inkAt(now.minute)), (ink) => page.style.setProperty('--ink', ink))
    write('air', css(sky.middle), (air) => {
      page.style.backgroundColor = `rgb(${air})`
      places.bar.style.setProperty('--air', air)
    })
    places.labels.forEach((label, i) => {
      if (!seen) return write(`label ${i}`, '', () => (label.style.opacity = '0'))
      written.delete(`label ${i}`)
      const at = onRing(i, now.mouse)
      const edge = (widths[i] ?? 0) / 2 + 8
      const x = clamp(centre.x + at.x * radius, edge, width - edge)
      const y = centre.y + at.y * radius
      label.style.transform = `translate(${x}px, ${y}px)`
      label.style.opacity = String(seen)
    })

    if (paint) {
      const { fan, solo, horizon, groups } = boxes
      const risen = now.stage > 4.2 ? smooth((height * 1.05 - horizon) / (height * 0.4)) : 0
      paint({
        size: [width, height],
        time,
        sky,
        scroll: scrollY,
        sun: risen * smooth((horizon + height * 0.5) / (height * 0.7)),
        horizon,
        strings: {
          uStage: now.stage,
          uScale: width < 820 ? 0.8 : 1,
          uBirth: isStill ? 1 : smooth((time - 0.35) / 2.4),
          uSpoken: now.spoken,
          uMouse: [now.mouse.x, now.mouse.y],
          uGroups: groups.flatMap((box) => [box.left, box.top, box.width, box.height]),
          uSolo: [solo.top + solo.height / 2, solo.height * 0.62, night.messages.length],
          uPlayed: playedIndex,
          uRing: [centre.x, centre.y, radius],
          uFan: [fan.left - width * 0.03, fan.top],
          uSettle: 1 - risen,
          uTurn: (((now.turn - 0.25) % 1) + 1) % 1,
          uPicked: picked,
          uPicking: now.picking,
          uFade: 1 - smooth((now.minute - 430) / 30),
        },
      })
    } else {
      const { top, middle, bottom } = sky
      page.style.setProperty(
        '--sky',
        `linear-gradient(rgb(${css(top)}), rgb(${css(middle)}) 55%, rgb(${css(bottom)}))`,
      )
    }
    request = requestAnimationFrame(frame)
  }

  resize()
  addEventListener('resize', resize)
  addEventListener('pointermove', follow)
  canvas.addEventListener('webglcontextlost', lose)
  request = requestAnimationFrame(frame)
  return () => {
    cancelAnimationFrame(request)
    removeEventListener('resize', resize)
    removeEventListener('pointermove', follow)
    canvas.removeEventListener('webglcontextlost', lose)
  }
}
