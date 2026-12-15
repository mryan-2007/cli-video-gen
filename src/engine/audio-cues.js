import { gate, smooth } from './math.js'

export const SAMPLE_RATE = 48_000

export const FOOTSTEPS = [
  ...Array.from({ length: 8 }, (_, i) => [15.47 + i / 2.95, -0.17, 0.53]),
  ...Array.from({ length: 9 }, (_, i) => [18.52 + i / 2.95, 0.22, 0.73]),
  ...Array.from({ length: 4 }, (_, i) => [21.34 + i / 2.56, -0.5, 0.64]),
  ...Array.from({ length: 4 }, (_, i) => [24.56 + i / 2.95, -0.62, 0.33]),
  ...Array.from({ length: 5 }, (_, i) => [25.56 + i / 2.56, -0.36 + i * 0.05, 0.74])
].sort((a, b) => a[0] - b[0])

export function ambienceLevels(t) {
  const end = 1 - smooth(35, 39.95, t)
  return {
    wind: (0.57 + 0.27 * Math.sin(t * 0.52)) * end * smooth(0, 0.32, t),
    courtyard: (1 - smooth(6, 8.3, t)) * smooth(0, 1.2, t),
    street: gate(6.25, 16.05, t, 2),
    flutter: gate(5.9, 15.77, t, 1.25),
    rain: smooth(13.7, 16.6, t) * (1 - smooth(28.16, 35.15, t)) * end
  }
}
