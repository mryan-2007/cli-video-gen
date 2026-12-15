import { arch, cool, lantern, paving, tree, vessels, wall } from './architecture.js'
import { cast } from '../characters/cast.js'
import { apologize, stand, tell, walk, withdrawn } from '../characters/poses.js'
import { person } from '../characters/rig.js'
import { camera, moveCamera } from '../engine/camera.js'
import { drawPlate, ellipse, glow, gradient, line, plate, shape } from '../engine/draw.js'
import { easedTravel, gate, mix, rng, smooth } from '../engine/math.js'
import { paper, puddleRipples, rain } from '../effects/particles.js'

function court(ctx) {
  ctx.fillStyle = gradient(ctx, 0, 0, 0, 720, '#273948', '#4c6874', '#9aaca7')
  ctx.fillRect(0, 0, 540, 960)
  shape(ctx, 'M0 403Q133 329 247 370T540 317V389Q403 426 251 403T0 446Z', '#a0b1ae34')
  shape(ctx, 'M0 458L63 409 120 426 181 373 229 403 260 383 317 400 375 367 426 399 500 356 540 371V658H0Z', '#57717a')
  shape(ctx, 'M0 495L51 466 104 485 146 454 212 474 263 443 304 468 370 435 410 462 467 417 540 447V666H0Z', '#4a616d')
  wall(ctx, -10, 475, 560, 214, cool, 27)
  wall(ctx, 370, 294, 178, 391, cool, 82)
  shape(ctx, 'M353 305L382 274 540 250 540 296Z', '#374956', '#37434f', 1.3)
  for (let i = 0; i < 14; i++) line(ctx, [[373 + i * 13, 286 - i * 2.5], [360 + i * 14, 304 - i * 0.8]], '#78918c73', 1.15)
  arch(ctx, 456, 456, 111, 228, cool, { door: true })
  arch(ctx, 455, 322, 53, 92, cool)
  arch(ctx, 104, 497, 122, 187, cool, { door: true })
  lantern(ctx, 348, 515, 1.12)
  lantern(ctx, 158, 559, 0.68, false)
  paving(ctx, 672, 550, cool, 53)
  shape(ctx, 'M0 785Q58 745 138 768T316 766Q355 748 433 766L540 803V840Q376 804 295 845Q162 882 29 827L0 830Z',
    gradient(ctx, 343, 758, 270, 906, '#567a81', '#839f9f', '#455f6e'))
  shape(ctx, 'M143 906Q216 877 306 902T437 888L540 894V922Q438 903 355 934T188 934Z', '#7d9a9b74')
  shape(ctx, 'M285 789L353 758 369 761 320 798Z M305 798L354 783 373 787 329 807Z M294 811L331 809 305 821 278 820Z', '#d6a57f44')
  const random = rng(61)
  for (let i = 0; i < 87; i++) {
    const x = random() * 540
    const y = 695 + random() * 278
    ellipse(ctx, x, y, 2 + random() * 13, 0.35 + random() * 1.6, i % 3 ? '#9bc0be4d' : '#2d4b5375', -0.015)
  }
  vessels(ctx, 508, 702, 1.3, cool)
}

function bench(ctx) {
  ellipse(ctx, 305, 759, 145, 21, '#1f333e60', -0.06)
  shape(ctx, 'M175 640L422 626 421 682 178 695Z', '#3d3e45')
  shape(ctx, 'M174 646L425 633 424 649 174 660Z M175 666L422 654 420 667 176 682Z',
    gradient(ctx, 178, 640, 422, 684, '#4f4a4e', '#7b6e65', '#675955'), '#3c3a44', 1.4)
  shape(ctx, 'M179 648L419 635M179 668L418 657M204 656L253 653M259 673L330 669', null, '#c1a0877b', 1.2)
  shape(ctx, 'M188 685L198 683 197 756 184 761Z M400 675L411 672 420 742 408 745Z', '#3c3c43', '#2d3741', 1.1)
  shape(ctx, 'M175 693L416 681 434 695 435 705 190 721 174 707Z', '#675a55', '#383942', 1.5)
  shape(ctx, 'M176 696L190 713 431 698M194 717L428 704M192 718L190 759M410 706L411 745', null, '#b99d858f', 1.3)
  for (const [x, y] of [[188, 653], [409, 641], [188, 675], [409, 663], [194, 711], [416, 700]]) {
    ellipse(ctx, x, y, 1.6, 1.3, '#303740')
  }
}

function pedestrians(ctx, t) {
  for (const [start, end, id, direction, y, scale] of [
    [15.4, 18.45, 'sand', -1, 786, 1.16],
    [18.4, 21.7, 'rust', 1, 821, 1.36],
    [24.35, 26.1, 'sand', -1, 765, 1.03]
  ]) {
    if (t < start || t >= end) continue
    const begin = direction === 1 ? -63 : 606
    const far = direction === 1 ? 606 : -63
    const x = id === 'sand' && start > 23 ? mix(80, -69, (t - start) / (end - start)) : mix(begin, far, easedTravel(start - 0.3, end + 0.3, t, 0.08))
    person(ctx, cast[id], { x, y, t, scale, facing: direction, phase: start, shade: 0.42, pose: walk(t, 0.91, 1.48) })
  }
}

function olive(ctx, t) {
  if (t < 21.15) return
  const edge = { x: mix(-74, 88, smooth(21.15, 22.7, t)), y: 759 }
  const approach = easedTravel(25.3, 27.55, t, 0.31)
  const turning = smooth(22.76, 23.17, t) * (1 - smooth(24.81, 25.3, t))
  const correct = turning > 0.5
  const profile = Math.abs(2 * turning - 1)
  const gait = Math.max(gate(21.15, 22.75, t, 0.35), gate(25.3, 27.56, t, 0.37))
  const correction = tell(t, 23.15, 24.7)
  const shake = gate(23.15, 24.47, t, 0.3) * Math.sin(t * 11)
  const pose = correct
    ? stand(t, { ...correction, reach: correction.reach * 0.42, head: shake * 0.17, lift: correction.lift * 1.22 })
    : t >= 27.55 ? apologize(t) : walk(t, gait, 1.28)
  person(ctx, cast.olive, {
    x: mix(edge.x, 215, approach), y: mix(edge.y, 765, approach), t, scale: 1.28,
    facing: correct ? -1 : 1, shade: 0.3, profile, pose
  })
  if (smooth(22.7, 23.13, t) > 0 && t < 24.35) {
    const x = mix(-48, 37, smooth(22.7, 23.38, t))
    const amount = gate(22.7, 23.49, t, 0.23)
    person(ctx, cast.sand, { x, y: 765, t, scale: 1.03,
      pose: { ...walk(t, amount), head: -0.12 + 0.19 * smooth(23.5, 24.25, t) }, shade: 0.35 })
  }
  const fragments = gate(23.15, 24.65, t, 0.55)
  if (fragments > 0) {
    paper(ctx, t, 72 - 22 * smooth(23.2, 24.65, t), 512 + 83 * smooth(23.3, 24.65, t),
      { count: 12, spread: 0.29, opacity: fragments * 0.8 })
  }
}

export function wetCourtyard(scale) {
  const backdrop = plate(scale, 540, 960, court)
  const seating = plate(scale, 540, 960, bench)
  return (ctx, t) => {
    const taper = smooth(27, 31.65, t)
    const strength = mix(0.72, 1, smooth(14.45, 16.18, t)) * mix(1, 0.55, taper)
    ctx.save()
    camera(ctx, moveCamera({ x: 8, y: 8, zoom: 1.054 }, { x: 8, y: 32, zoom: 1.13 }, 15, 31.5, t))
    drawPlate(ctx, backdrop, 540, 960)
    tree(ctx, 23, 697, 2.05, t, 94, true)
    tree(ctx, 296, 672, 1.24, t, 178, true)
    ctx.fillStyle = glow(ctx, 352, 550, 136, '#e8ba7b37', '#ebbf8000')
    ctx.fillRect(190, 380, 322, 330)
    puddleRipples(ctx, t, strength)
    rain(ctx, t, false, strength)
    drawPlate(ctx, seating, 540, 960)
    person(ctx, cast.blue, { x: 365, y: 774, t, scale: 1.43, facing: -1, pose: withdrawn(t), shade: 0.48 })
    olive(ctx, t)
    pedestrians(ctx, t)
    ctx.restore()
    rain(ctx, t, true, strength)
  }
}
