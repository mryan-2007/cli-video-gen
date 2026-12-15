import { arch, lantern, paving, tree, vessels, wall, warm } from './architecture.js'
import { cast } from '../characters/cast.js'
import { sit, tell } from '../characters/poses.js'
import { person } from '../characters/rig.js'
import { camera, moveCamera } from '../engine/camera.js'
import { drawPlate, ellipse, gradient, line, plate, shape } from '../engine/draw.js'
import { smooth } from '../engine/math.js'
import { sunlight } from '../effects/lighting.js'
import { dust, paper } from '../effects/particles.js'

function townPlate(ctx) {
  ctx.fillStyle = gradient(ctx, 0, 0, 0, 760, '#756574', '#c18987', '#fbd2a0', '#cfa180')
  ctx.fillRect(0, 0, 540, 960)
  ellipse(ctx, 423, 247, 49, 49, '#ffdb9f')
  shape(ctx, 'M0 227Q105 230 190 257T530 293L540 302Q428 297 347 290T0 244Z', '#f1b6a47f')
  shape(ctx, 'M0 329Q99 303 188 341Q283 328 445 343L540 350 540 368 0 353Z', '#f6c79d8c')
  shape(ctx, 'M0 427L65 380 105 380 154 342 205 380 250 383 301 424 350 411 412 377 451 396 510 353 540 371V641H0Z', '#aa7c80')
  shape(ctx, 'M0 457L65 417 118 438 161 414 199 440 258 416 297 444 353 412 411 434 467 403 540 425V650H0Z', '#8e6d77')
  wall(ctx, -8, 472, 565, 178, warm, 5)
  wall(ctx, -8, 318, 190, 333, warm, 7)
  shape(ctx, 'M0 326L171 345 186 314 150 304 0 291Z', '#72505a', '#573f4e', 1.2)
  for (let x = -8; x < 167; x += 12) line(ctx, [[x, 295 + x * 0.1], [x - 8, 325 + x * 0.12]], '#b6806f', 1.1)
  arch(ctx, 58, 412, 100, 240, warm, { door: true })
  arch(ctx, 136, 371, 37, 81, warm)
  arch(ctx, 311, 364, 229, 286, warm, { opening: true })
  wall(ctx, 455, 292, 105, 359, warm, 23)
  arch(ctx, 508, 337, 54, 108, warm)
  lantern(ctx, 475, 489, 1.12)
  lantern(ctx, 158, 507, 0.92)
  paving(ctx, 642, 565, warm, 31)
  shape(ctx, 'M0 747L109 717 480 692 540 712 540 754 235 795 0 846Z', '#4c384138')
  shape(ctx, 'M57 682L444 649 479 664 479 714 83 747 57 723Z', '#825d57', '#694b52', 1.2)
  shape(ctx, 'M54 667L443 637 481 655 477 673 84 708 53 686Z', '#d0a486', '#7a5552', 1.5)
  shape(ctx, 'M54 677L84 699 477 663M112 706L112 730M216 699L216 726M330 689L330 715M441 678L441 705', null, '#8f6761', 1.6)
  vessels(ctx, 485, 720, 1.4, warm)
  vessels(ctx, 102, 641, 0.67, warm)
}

export function courtyard(scale) {
  const backdrop = plate(scale, 540, 960, townPlate)
  return (ctx, time) => {
    ctx.save()
    camera(ctx, moveCamera({ x: -5, y: -10, zoom: 1.045 }, { x: 13, y: 29, zoom: 1.14 }, 0, 7.5, time))
    drawPlate(ctx, backdrop, 540, 960)
    tree(ctx, 430, 648, 1.72, time, 235)
    tree(ctx, 12, 641, 2.2, time, 94)
    person(ctx, cast.rust, { x: 136, y: 752, t: time, scale: 1.15, phase: 1,
      pose: sit(time, { head: -0.1 + 0.24 * smooth(4.1, 5, time), reach: 0.05, lift: 0.1 }) })
    person(ctx, cast.sand, { x: 406, y: 726, t: time, scale: 1.05, facing: -1, phase: 3,
      pose: sit(time, { ...tell(time, 4.45, 5.8), tilt: 0.16, head: -0.1 + 0.18 * Math.sin(time * 2.9) }) })
    person(ctx, cast.olive, { x: 254, y: 750, t: time, scale: 1.35,
      pose: sit(time, { ...tell(time, 1.0, 6.9), tilt: 0.08 + Math.sin(time * 1.8) * 0.075 }) })
    paper(ctx, time, 296 + 56 * smooth(6, 7.8, time), 550 - 54 * smooth(6, 7.8, time),
      { count: 24, spread: 0.8, opacity: smooth(5.6, 6.7, time) })
    ctx.restore()
    sunlight(ctx, time, 418, 219, 0.83)
    dust(ctx, time, 0.81)
    // Close leaves briefly silhouette the top and lower left of the lens.
    ctx.save()
    tree(ctx, -46, 191, 1.24, time, 194)
    ctx.globalAlpha = 0.68
    tree(ctx, -77, 1128, 1.66, time, 421)
    ctx.restore()
  }
}
