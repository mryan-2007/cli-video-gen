import { gate, mix, smooth, TAU } from '../engine/math.js'

export function sit(t, options = {}) {
  return {
    seated: 1, tilt: 0.035, head: 0, reach: 0, lift: 0, speech: 0,
    shift: Math.sin(t * 1.9), ...options
  }
}

export function stand(t, options = {}) {
  return {
    seated: 0, tilt: 0, head: 0, reach: 0, lift: 0, speech: 0,
    shift: Math.sin(t * 1.9), ...options
  }
}

export function tell(t, start, end) {
  const active = gate(start, end, t, 0.55)
  const beat = (t - start) / (end - start)
  const accent = gate(0.09, 0.63, beat, 0.23) + 0.48 * gate(0.57, 0.96, beat, 0.17)
  const syllable = (0.5 + 0.5 * Math.sin(t * 14 + Math.sin(t * 3.7))) ** 1.8
  return {
    reach: active * 0.34 + accent * 0.52,
    lift: active * 0.19 + accent * 0.53,
    speech: active * (0.1 + syllable * 0.79),
    head: active * Math.sin(t * 3) * 0.036 - accent * 0.055
  }
}

export function walk(t, amount = 1, cycle = 1.4) {
  const phase = t * TAU * cycle
  return stand(t, {
    gait: Math.sin(phase) * amount,
    footA: Math.max(0, Math.cos(phase)) ** 1.5 * amount,
    footB: Math.max(0, -Math.cos(phase)) ** 1.5 * amount,
    bob: Math.cos(phase * 2) * 2 * amount,
    tilt: 0.07 * amount,
    head: Math.sin(phase) * 0.035 * amount
  })
}

export function apologize(t) {
  const bow = gate(27.55, 30.28, t, 0.86)
  return stand(t, {
    tilt: bow * 0.22,
    head: bow * 0.24,
    reach: bow * -0.16,
    lift: bow * 0.98,
    speech: gate(27.9, 29.55, t, 0.35) * (0.45 + 0.39 * Math.sin(t * 19))
  })
}

export function withdrawn(t) {
  const glance = gate(28.55, 30.85, t, 0.85)
  return sit(t, {
    tilt: mix(0.21, 0.125, glance),
    head: mix(0.34, 0.04, glance) + 0.035 * smooth(17, 20, t),
    reach: -0.48, lift: 0.13, somber: 1 - glance
  })
}
