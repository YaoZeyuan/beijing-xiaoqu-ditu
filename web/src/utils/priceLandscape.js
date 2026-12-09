// A paper relief, drawn from back to front. Each row hides the slope behind it.
const ink = '#123f36'
const paper = '#f4f1e7'
const vermilion = '#da4d2d'

function bell(distance) {
  return Math.exp(-distance * distance)
}

function stroke(ctx, x1, y1, x2, y2) {
  ctx.beginPath()
  ctx.moveTo(x1, y1)
  ctx.lineTo(x2, y2)
  ctx.stroke()
}

function drawSky(ctx, width, height, small) {
  const cx = width * (small ? .855 : .86)
  const cy = height * (small ? .34 : .30)
  const radius = Math.min(width * .092, height * .152)
  ctx.fillStyle = vermilion
  ctx.beginPath()
  ctx.arc(cx, cy, radius, 0, Math.PI * 2)
  ctx.fill()
  ctx.save()
  ctx.clip()
  ctx.strokeStyle = '#f5c393'
  for (let y = 0; y < radius; y += 3) {
    ctx.lineWidth = .25 + 1.9 * (y / radius) ** 3
    stroke(ctx, cx - radius, cy + y, cx + radius, cy + y)
  }
  ctx.restore()

  // Faint surveying marks on the portion of the sheet behind the mountains.
  ctx.save()
  ctx.strokeStyle = '#244a3b2a'
  ctx.lineWidth = .7
  const step = Math.max(38, width / 18)
  for (let x = width / 2; x < width; x += step) {
    for (let y = height * .12; y < height * .78; y += step) {
      if (Math.hypot(cx - x, cy - y) < radius) continue
      stroke(ctx, x - 2, y, x + 2, y)
      stroke(ctx, x, y - 2, x, y + 2)
    }
  }
  ctx.restore()
}

function mountain(site, side, small) {
  const high = side === 'high'
  const center = high ? (small ? .65 : .70) : (small ? .225 : .276)
  const amplitude = .12 + .45 * Math.sqrt(Math.min(1, site.price / 150000))
  const phase = (site.price % 193) / 37
  const spread = high ? .168 : .152
  const depth = high ? .44 : .52

  function elevation(x, t) {
    const dx = x - center
    const dt = t - depth
    const axis = dx + .048 * Math.sin(7 * dt) - .045 * Math.sin(16 * dt)
    const g = bell(axis / spread) * bell(dt / .34)
    const spur = bell((dx - .15) / .102) * bell((dt - .125) / .32)
    const shoulder = bell((dx + .135) / .11) * bell((dt - .18) / .38)
    const ridges = Math.sin(39 * x + 4 * t + phase) * .037
      + Math.sin(78 * x - 6 * t) * .022 + Math.sin(113 * x + t * 19 + phase) * .011
    const ripple = .013 * Math.sin(15 * x + t * 4 + phase) + .012 * Math.cos(23 * x - t * 5)
    return .74 + .405 * t + ripple - amplitude * (g * (1 + ridges) + .29 * spur + .22 * shoulder)
  }
  return { site, side, center, elevation }
}

function drawRidge(ctx, width, height, ridge, small) {
  const right = ridge.side === 'high'
  const rows = Math.round(Math.min(height * .24, 188))
  const steps = Math.max(150, Math.ceil(width / 3.4))
  const peak = { x: ridge.center * width, y: height }
  // Cut the two stacks along the same fault, leaving a narrow strip of paper.
  const edge = right ? width : 0
  const offset = (right ? 1 : -1) * (small ? 2 : 4)
  ctx.save()
  ctx.beginPath()
  ctx.moveTo(edge, 0)
  ctx.lineTo(.52 * width + offset, 0)
  ctx.lineTo(.485 * width + offset, height * .68)
  ctx.lineTo(.442 * width + offset, height * .86)
  ctx.lineTo(.454 * width + offset, height * .90)
  ctx.lineTo(.414 * width + offset, height)
  ctx.lineTo(edge, height)
  ctx.closePath()
  ctx.clip()
  const start = right ? .40 : -.008
  const end = right ? 1.008 : .53
  for (let j = 0; j <= rows; j++) {
    const t = 1.18 * j / rows
    const line = new Path2D()
    for (let i = 0; i <= steps; i++) {
      const x = start + (end - start) * i / steps
      const y = height * ridge.elevation(x, t)
      if (y < peak.y) {
        peak.x = x * width
        peak.y = y
      }
      if (!i) line.moveTo(x * width, y)
      else line.lineTo(x * width, y)
    }
    const sheet = new Path2D(line)
    sheet.lineTo(end * width, height + 2)
    sheet.lineTo(start * width, height + 2)
    sheet.closePath()
    ctx.fillStyle = paper
    ctx.fill(sheet)
    ctx.strokeStyle = j % 8 === 0 ? ink : '#1b493ee0'
    ctx.lineWidth = j % 8 === 0 ? 1.45 : .85
    ctx.stroke(line)
  }
  ctx.restore()
  return peak
}

function pin(ctx, ridge, peak, width, height, small) {
  const low = ridge.side === 'low'
  const length = small ? 26 : Math.min(48, height * .055)
  const below = low && !small && peak.y - length < height * .45 + 68
  const top = below ? peak.y + 21 : peak.y - length
  const rightLimit = small ? .56 : .655
  const leftLimit = small ? .23 : Math.max(.255, 235 / width)
  const x = low ? Math.max(peak.x, leftLimit * width) : Math.min(peak.x, rightLimit * width)
  ctx.strokeStyle = ink
  ctx.lineWidth = 1
  stroke(ctx, peak.x, peak.y, x, top)
  ctx.fillStyle = vermilion
  ctx.beginPath()
  ctx.arc(peak.x, peak.y, 4.5, 0, 2 * Math.PI)
  ctx.fill()
  ctx.strokeStyle = paper
  ctx.lineWidth = 1.6
  ctx.stroke()
  return { x, y: below ? top : top - 4, below, side: ridge.side, site: ridge.site }
}

export function drawLandscape(ctx, width, height, pair) {
  const small = width <= 680
  drawSky(ctx, width, height, small)
  const low = mountain(pair.b, 'low', small)
  const high = mountain(pair.a, 'high', small)
  const leftPeak = drawRidge(ctx, width, height, low, small)
  const rightPeak = drawRidge(ctx, width, height, high, small)
  return [pin(ctx, low, leftPeak, width, height, small), pin(ctx, high, rightPeak, width, height, small)]
}
