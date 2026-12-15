import { arch, lantern, paving, tree, vessels, wall, warm } from './architecture.js'
import { cast } from '../characters/cast.js'
import { stand, tell } from '../characters/poses.js'
import { person } from '../characters/rig.js'
import { camera, parallax } from '../engine/camera.js'
import { drawPlate, gradient, line, plate, shape } from '../engine/draw.js'
import { easedTravel, gate, mix, smooth } from '../engine/math.js'
import { sunlight } from '../effects/lighting.js'
import { dust, paper } from '../effects/particles.js'

const stripWidth = 1550
const encounters = [
  [249, 671, 'rust', 1], [386, 700, 'plum', -1], [590, 680, 'plum', 1],
  [727, 699, 'sand', -1], [913, 685, 'sand', 1], [1047, 698, 'rust', -1],
  [1203, 673, 'rust', 1], [1339, 697, 'plum', -1]
]

function rooftops(ctx) {
  ctx.fillStyle = gradient(ctx, 0, 0, 0, 710, '#8c7182', '#d8a298', '#f9ca9f', '#886e79')
  ctx.fillRect(0, 0, stripWidth, 960)
  shape(ctx, 'M0 487L124 386 162 407 260 322 340 381 421 367 503 406 566 357 696 408 797 334 894 389 1015 353 1143 427 1290 349 1438 416 1550 365V680H0Z', '#ad8086')
  for (let i = 0; i < 23; i++) {
    const x = i * 67
    const y = 390 + Math.sin(i * 2.87) * 67
    ctx.fillStyle = i % 3 === 0 ? '#a17478' : '#b78a81'
    ctx.fillRect(x, y, 57, 330)
    line(ctx, [[x - 3, y], [x + 59, y]], '#dfaa91', 3)
    ctx.fillStyle = '#8f6874'
    ctx.fillRect(x + 12, y + 22, 9, 18)
    ctx.fillRect(x + 30, y + 22, 9, 18)
  }
}

function streetWalls(ctx) {
  paving(ctx, 624, stripWidth + 20, warm, 63, 650)
  const buildings = [
    [-20, 181, 213], [182, 337, 188], [362, 284, 180], [535, 355, 167],
    [692, 222, 241], [924, 306, 174], [1092, 259, 175], [1256, 344, 154], [1402, 214, 145]
  ]
  for (const [x, y, w] of buildings) {
    wall(ctx, x, y, w, 630 - y, warm, 50 + w)
    ctx.fillStyle = gradient(ctx, x, y, x + w, y, '#503c4b71', '#503c4b00')
    ctx.fillRect(x, y, w, 630 - y)
    line(ctx, [[x - 5, y], [x + w + 5, y]], '#704a51', 12)
    line(ctx, [[x - 5, y - 6], [x + w + 5, y - 6]], '#c99175', 3)
    arch(ctx, x + w * 0.51, 436, w * 0.51, 193, warm, { door: w % 2 === 1 })
    arch(ctx, x + w * 0.54, y + 34, 42, 79, warm)
    line(ctx, [[x + 8, 414], [x + w - 2, 412]], '#e0a580', 3)
    lantern(ctx, x + w * 0.83, 457, 0.72)
    vessels(ctx, x + w * 0.13, 641, 0.87, warm)
  }
  shape(ctx, 'M0 640L156 618 318 637 482 647 667 630 850 653 1073 628 1254 649 1550 638 1550 682 1271 712 977 684 751 707 494 680 237 705 0 679Z', '#543f4643')
}

function foreground(ctx) {
  // Narrow foreground piers cross the lens at a different speed from the doorways.
  for (const [x, w] of [[-45, 100], [522, 68], [1110, 30], [1738, 120]]) {
    wall(ctx, x, -15, w, 784, {
      ...warm, base: '#6b5258', deep: '#493945', light: '#886563', trim: '#ae8070'
    }, 83 + w)
    line(ctx, [[x + w, -5], [x + w, 760]], '#d1a28388', 2)
    vessels(ctx, x + w * 0.7, 839, 1.7, warm)
  }
}

function fabric(ctx, t, x, y, color) {
  ctx.save()
  ctx.translate(x, y)
  const wave = Math.sin(t * 2.5 + x) * 0.06
  ctx.rotate(wave)
  shape(ctx, 'M0 0Q56 24 109 17L189 5', null, '#593f47', 1.2)
  shape(ctx, 'M29 8Q61 17 91 17L91 74Q77 65 62 73L30 61Z', color, '#764a50', 0.85)
  shape(ctx, 'M35 16L36 60M81 23L82 68M33 54Q63 65 86 63', null, '#f2c28d82', 1.35)
  shape(ctx, 'M114 17L164 10 164 50Q150 43 139 56L117 53Z', '#6d7778', '#563f49', 0.9)
  ctx.restore()
}

export function streets(scale) {
  const sky = plate(scale, stripWidth, 960, rooftops)
  const houses = plate(scale, stripWidth, 960, streetWalls)
  const near = plate(scale, 1870, 960, foreground)
  return (ctx, time) => {
    const t = time - 7
    const progress = easedTravel(-0.65, 9.65, t, 0.145)
    const offset = progress * 1000
    const flightX = 251 + progress * 1080
    const flightY = 495 + Math.sin(t * 1.68) * 20 + 72 * smooth(5.55, 9.2, t)
    const storm = smooth(5.1, 8.55, t)
    ctx.save()
    camera(ctx, { zoom: 1.037 + 0.032 * smooth(1.2, 8.55, t), y: mix(0, 24, storm) })
    parallax(ctx, offset, 0.34, () => drawPlate(ctx, sky, stripWidth, 960))
    parallax(ctx, offset, 1, () => {
      drawPlate(ctx, houses, stripWidth, 960)
      for (const x of [99, 404, 704, 1040, 1360]) {
        if (x - offset > -205 && x - offset < 560) fabric(ctx, time, x, 329 + (x % 83), x % 2 ? '#a65852' : '#a17c52')
      }
      for (const [x, scale, seed] of [[442, 1.14, 32], [1096, 1.28, 53]]) {
        if (x - offset > -155 && x - offset < 685) tree(ctx, x, 641, scale, time, seed)
      }
      encounters.forEach(([x, y, id, facing], i) => {
        if (x - offset < -125 || x - offset > 665) return
        const active = (x - 263) / 124
        const pass = gate(active - 0.35, active + 1.35, t, 0.5)
        const gestures = tell(t, active - 0.2, active + 1.41)
        person(ctx, cast[id], {
          x, y, scale: i % 2 ? 1.02 : 0.91, t: time, facing, phase: i, shade: storm * 0.36,
          pose: stand(time, {
            ...gestures, tilt: pass * (i % 2 ? -0.07 : 0.13),
            head: gestures.head - 0.16 * smooth(122, 20, Math.abs(flightX - x)),
            lift: gestures.lift * (i % 2 ? 0.46 : 0.91)
          })
        })
      })
    })
    parallax(ctx, offset, 1.28, () => drawPlate(ctx, near, 1870, 960))
    parallax(ctx, offset, 1, () => paper(ctx, time, flightX, flightY,
      { opacity: mix(0.97, 0.54, storm), spread: mix(0.68, 1.12, storm), count: 33 }))
    ctx.restore()
    sunlight(ctx, time, 421 - offset * 0.13, 298, mix(0.69, 0.23, storm))
    dust(ctx, time, mix(0.54, 0.16, storm))
    ctx.save()
    ctx.globalAlpha = storm * 0.46
    ctx.fillStyle = gradient(ctx, 0, 0, 260, 870, '#314557e8', '#45596654', '#25414b55')
    ctx.fillRect(0, 0, 540, 960)
    ctx.restore()
  }
}
