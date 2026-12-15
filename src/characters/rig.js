import { ellipse, gradient, shape } from '../engine/draw.js'
import { mix, smooth } from '../engine/math.js'

const ink = '#332b30'

function limbs(ctx, points, width, color) {
  ctx.beginPath()
  ctx.moveTo(...points[0])
  ctx.quadraticCurveTo(...points[1], ...points[2])
  ctx.strokeStyle = color
  ctx.lineCap = 'round'
  ctx.lineWidth = width
  ctx.stroke()
}

function face(ctx, c, t, pose, phase) {
  ctx.rotate(pose.head)
  shape(ctx, 'M-9 4L-9 -13 8 -17 9 3Q1 10-9 4Z', c.skinShade, ink)
  shape(ctx, 'M-15 -17Q-24 -38-8 -48Q6 -54 16 -41Q20 -35 17 -28L22 -21 17 -18 17 -10Q13 -4 6 -5L-6 -10Q-12 -11-15 -17Z', c.skin, ink, 1.2)
  shape(ctx, 'M4 -41Q16 -41 16 -29L20 -22 13 -22Q12 -32 4 -41Z', c.lit)
  shape(ctx, 'M-9 -21Q2 -11 16 -12Q14 -5 6 -6L-7 -10Z', c.skinShade)
  const hair = {
    swept: 'M-14 -15Q-25 -18-23 -35Q-24 -50-4 -54Q5 -57 14 -51L21 -53 18 -44 22 -43Q15 -38 10 -43Q4 -35-3 -36L-3 -23 -8 -20 -10 -28Z',
    curl: 'M-17 -17Q-26 -22-22 -32Q-27 -40-19 -44Q-20 -52-11 -51Q-6 -59 2 -53Q12 -58 15 -50Q24 -49 19 -41Q17 -37 11 -41Q7 -34 1 -38L-4 -24 -9 -30Z',
    crop: 'M-14 -15Q-24 -24-21 -37Q-21 -52-2 -53Q13 -54 18 -43L13 -39Q1 -42-5 -34L-7 -24 -10 -28Z',
    cap: 'M-14 -15Q-22 -23-21 -37L15 -42 12 -36Q0 -37-6 -31L-7 -23 -10 -27Z'
  }
  shape(ctx, hair[c.style], c.hair, ink, 1.2)
  if (c.style === 'cap') {
    shape(ctx, 'M-23 -36Q-24 -50-10 -55Q7 -61 17 -45L17 -40Q-4 -39-23 -36Z', '#a56d53', ink)
    shape(ctx, 'M-21 -42Q-4 -46 15 -45M-19 -47Q-4 -51 10 -50', null, '#deae73', 1)
  } else {
    shape(ctx, 'M-20 -37Q-12 -54 10 -48M-17 -40Q-8 -50 3 -47M-18 -31Q-12 -41-6 -41', null, c.hairLight, 1.3)
    shape(ctx, 'M-22 -38Q-13 -54-2 -53', null, '#bc8a65', 0.8)
  }
  ellipse(ctx, -8, -23, 4.3, 5.4, c.skin, -0.25)
  shape(ctx, 'M-10 -24Q-6 -27-6 -22L-9 -21', null, c.skinShade, 0.85)
  const blink = 1 - smooth(0.019, 0.12, Math.abs((t + phase * 0.71) % 4.3 - 2.04))
  const somber = pose.somber ?? 0
  const openness = (1 - blink) * mix(1, 0.36, somber)
  shape(ctx, somber > 0.65 ? 'M5 -32Q9 -30 15 -30' : 'M5 -33Q10 -35 15 -32', null, c.hair, 1.3)
  if (openness < 0.07) {
    shape(ctx, 'M7 -27Q12 -25 16 -27', null, ink, 1.05)
  } else {
    ctx.save()
    ctx.translate(0, -27 * (1 - openness))
    ctx.scale(1, openness)
    shape(ctx, 'M6 -27Q11 -31 16 -27Q13 -24 8 -25Z', '#f3d8bd', ink, 0.7)
    ellipse(ctx, 13, -27, 1.65, 2, '#372c30')
    ctx.restore()
  }
  if (pose.speech > 0.03) ellipse(ctx, 15, -13, 3.4, 0.52 + pose.speech * 2.2, '#713e3d', -0.1)
  else shape(ctx, 'M12 -13Q15 -13 17 -14', null, '#77474a', 0.9)
}

function shoe(ctx, x, y, angle, c) {
  ctx.save()
  ctx.translate(x, y)
  ctx.rotate(angle)
  shape(ctx, 'M-9 -12Q-2 -13 3 -8Q7 -5 14 -4L17 0 13 3-12 3Q-14 -2-9 -12Z', '#443637', ink, 1.1)
  shape(ctx, 'M-11 1Q3 3 15 0M-6 -8Q2 -7 5 -5', null, c.skinShade, 1)
  ctx.restore()
}

function arm(ctx, c, elbowX, elbowY, handX, handY, near) {
  const points = [[-9, -54], [elbowX, elbowY], [handX, handY]]
  limbs(ctx, points, 20, ink)
  limbs(ctx, points, 17.5, near ? c.cloth : c.dark)
  limbs(ctx, [[-12, -59], [elbowX - 4, elbowY + 2], [handX - 2, handY + 2]], 2, near ? c.light : c.cloth)
  ctx.save()
  ctx.translate(handX, handY)
  ctx.rotate(Math.atan2(handY - elbowY, handX - elbowX) - Math.PI / 2)
  shape(ctx, 'M-7 -4Q0 -1 7 -4L7 1Q0 4-7 1Z', c.dark, c.trim, 0.85)
  shape(ctx, 'M-5 2Q0 3 5 2L6 9 4 15Q2 17 1 13Q-2 17-3 13Q-5 15-6 11L-8 9Q-9 6-5 7Z', c.skin, ink, 0.75)
  shape(ctx, 'M-3 4L-3 8M2 6L2 11', null, c.skinShade, 0.8)
  ctx.restore()
}

export function person(ctx, c, { x, y, scale = 1, facing = 1, t, pose, phase = 0, shade = 0, profile = 1, shadow = '#231d2452' }) {
  const seat = pose.seated
  const gait = pose.gait ?? 0
  const hips = mix(-78, -52, seat) + (pose.bob ?? 0)
  ctx.save()
  ctx.translate(x, y)
  ctx.scale(scale * facing * mix(0.77, 1, profile), scale)
  ellipse(ctx, 7, 4, 42, 9, '#211e2421')
  ellipse(ctx, 7, 3, 32, 5, shadow)
  const nearToe = mix(3 + 25 * gait, 34, seat)
  const farToe = mix(-9 - 25 * gait, 23, seat)
  const nearLift = -(pose.footA ?? 0) * 18
  const farLift = -(pose.footB ?? 0) * 18
  limbs(ctx, [[-8, hips], [farToe + 6 * seat, -43], [farToe, farLift - 8]], 18, c.pants)
  shoe(ctx, farToe, farLift - 1, gait * -0.18, c)
  limbs(ctx, [[4, hips], [nearToe + 12 * seat, -48], [nearToe, nearLift - 7]], 22, ink)
  limbs(ctx, [[4, hips], [nearToe + 12 * seat, -48], [nearToe, nearLift - 7]], 19, c.pants)
  limbs(ctx, [[7, hips], [nearToe + 16 * seat, -49], [nearToe + 3, nearLift - 11]], 1.4, c.dark)
  shoe(ctx, nearToe, nearLift, gait * 0.18, c)

  ctx.translate(0, hips + pose.shift * 0.8)
  ctx.rotate(pose.tilt)
  arm(ctx, c, 12, -27, -11 + seat * 32 + pose.reach * 13, -12 + seat * 5 - pose.lift * 23, false)
  const fabric = Math.sin(t * 2.4 + phase) * 0.025
  ctx.save()
  ctx.rotate(fabric)
  const cloth = gradient(ctx, -22, -56, 27, 11, c.dark, c.cloth, c.cloth, c.light)
  ctx.translate(0, seat * -2)
  shape(ctx, seat
    ? 'M-10 -66Q0 -70 13 -65L23 -51 18 -24Q21 -14 38 -6L47 1Q42 11 34 12Q12 7-17 14L-24 -1Q-19 -19-23 -45Q-24 -61-10 -66Z'
    : 'M-10 -66Q0 -69 13 -65L22 -52 16 -20Q14 -3 21 24L18 31Q0 37-23 30L-25 22Q-19 3-20 -17L-23 -46Q-24 -61-10 -66Z', cloth, ink, 1.2)
  shape(ctx, 'M-17 -47Q-9 -29-15 -11L-17 6M8 -44Q6 -33 11 -23M-10 -8Q-4 4-7 12', null, c.dark, 1.55)
  shape(ctx, seat ? 'M-19 8Q2 1 20 5L37 8 44 3' : 'M-21 25Q-5 31 17 25M11 -13Q10 9 14 22', null, c.trim, 1)
  shape(ctx, 'M-11 -65Q1 -56 12 -65L11 -60 8 -56 9 -38 4 -39 4 -56Q-5 -57-11 -62Z', c.dark, c.trim, 0.9)
  shape(ctx, 'M-20 -51Q-18 -60-11 -63M14 -59L20 -50M-15 11L-12 22', null, c.light, 1.6)
  ellipse(ctx, 7, -48, 1, 1, c.trim)
  ellipse(ctx, 7.5, -43, 1, 1, c.trim)
  ctx.restore()

  const handX = 1 + seat * 26 + pose.reach * 48 - gait * 18
  const handY = mix(-4, 0, seat) - pose.lift * 42
  arm(ctx, c, -23 + pose.reach * 37, -31 - pose.lift * 11, handX, handY, true)

  ctx.save()
  ctx.translate(3, -65)
  if (profile < 0.22) {
    shape(ctx, 'M-8 4V-13H9V4Q0 8-8 4Z', c.skinShade, ink)
    shape(ctx, 'M-18 -21Q-23 -31-20 -43Q-14 -57 0 -54Q17 -55 20 -38L16 -22Q8 -13 0 -16L-12 -15Z', c.hair, ink)
    shape(ctx, 'M-17 -37Q-11 -51 8 -50M-14 -32Q-5 -45 13 -45', null, c.hairLight, 1.2)
  } else face(ctx, c, t, pose, phase)
  ctx.restore()
  if (shade) {
    // Cool reflected light follows the shadow edge of the tunic.
    ctx.globalAlpha = shade
    shape(ctx, 'M-18 -63Q-7 -58-17 -19Q-19 -4-13 17L-21 19Q-18 -10-23 -45Q-24 -56-18 -63Z', '#183d56')
  }
  ctx.restore()
}
