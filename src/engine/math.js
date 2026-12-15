export const WIDTH = 540
export const HEIGHT = 960
export const clamp = (value, low = 0, high = 1) => Math.max(low, Math.min(high, value))
export const mix = (a, b, weight) => a + (b - a) * weight
export const smooth = (a, b, t) => {
  const x = clamp((t - a) / (b - a))
  return x * x * (3 - 2 * x)
}
export const gate = (a, b, t, fade = 0.5) => smooth(a, a + fade, t) * (1 - smooth(b - fade, b, t))
export const fract = x => x - Math.floor(x)
export const TAU = 2 * Math.PI

export function rng(seed) {
  let state = seed >>> 0
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0
    return state / 4294967296
  }
}
