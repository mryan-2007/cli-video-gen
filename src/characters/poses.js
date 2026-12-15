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
  return {
    reach: active * (0.7 + Math.sin(t * 5.4) * 0.24),
    lift: active * (0.55 + Math.sin(t * 4.5) * 0.25),
    speech: active * (0.5 + Math.sin(t * 17) * 0.45),
    head: active * Math.sin(t * 4.2) * 0.075
  }
}

export function walk(t, amount = 1, cycle = 1.4) {
  const phase = t * TAU * cycle
  return stand(t, {
    gait: Math.sin(phase) * amount,
    footA: Math.max(0, Math.cos(phase)) * amount,
    footB: Math.max(0, -Math.cos(phase)) * amount,
    bob: Math.cos(phase * 2) * 3 * amount,
    tilt: 0.07 * amount,
    head: Math.sin(phase) * 0.035 * amount
  })
}

export function apologize(t) {
  const bow = gate(27.55, 29.8, t, 0.62)
  return stand(t, {
    tilt: bow * 0.22,
    head: bow * 0.24,
    reach: bow * -0.16,
    lift: bow * 1.3,
    speech: gate(27.9, 29.55, t, 0.35) * (0.45 + 0.39 * Math.sin(t * 19))
  })
}

export function withdrawn(t) {
  const glance = gate(28.55, 30.85, t, 0.85)
  return sit(t, {
    tilt: mix(0.21, 0.125, glance),
    head: mix(0.34, 0.04, glance) + 0.035 * smooth(17, 20, t),
    reach: -0.48, lift: 0.13, somber: glance < 0.6
  })
}
