/**
 * 北京折叠 · 渲染层（原生 WebGL，无第三方依赖）
 *
 * 设计约束：时间轴要能连续拖动，所以几何只在启动时建一次，
 * 每一帧只更新「每个街道当前多高」这一条属性（aZ）。颜色、法线、平面坐标都不动。
 *
 * 每个指标一个 canvas，各自一份几何、一份高度，共用一套相机。
 * 柱体 = 街道面挤出；颜色是按排名取的 6 级色阶，同图内「越高越深」。
 * 没有数据的街道：柱体高度归零，露出下面固定的贴地薄板（暗灰）。
 */

import { triangulate } from './foldGeo.js'

/**
 * 1 个高度单位 = 多少米。320 格 × 100m ≈ 32km，约为全市宽度（178km）的 18%。
 * 这不是写实比例（按真实楼高，图上所有柱子都看不见），是按「四张图并排时高低差读得出来」定的。
 */
export const HEIGHT_M_PER_UNIT = 100

/** 没数据的街道：贴地薄板，高度 1.5 单位（180m），始终在柱体之下 */
const PLATE_HEIGHT = 1.5 * HEIGHT_M_PER_UNIT

/** 没数据的街道的底板颜色：略亮一点，整座城市的轮廓才读得出来 */
const PLATE_RGB = [0.17, 0.195, 0.25]

const VS = `
attribute vec3 aPos;
attribute float aZ;
attribute vec3 aNrm;
attribute vec3 aCol;
uniform vec3 uRight;
uniform vec3 uUp;
uniform vec3 uFwd;
uniform vec3 uEye;
uniform vec2 uScale;
uniform float uDepth;
uniform float uBias;
varying vec3 vNrm;
varying vec3 vCol;
void main() {
  vec3 p = vec3(aPos.x, aPos.y, aZ);
  vec3 d = p - uEye;
  float vx = dot(d, uRight);
  float vy = dot(d, uUp);
  float vz = dot(d, uFwd) - uBias;
  gl_Position = vec4(vx * uScale.x, vy * uScale.y, vz / uDepth, 1.0);
  vNrm = aNrm;
  vCol = aCol;
}
`

const FS = `
precision mediump float;
uniform vec3 uLight;
uniform float uAmbient;
varying vec3 vNrm;
varying vec3 vCol;
void main() {
  vec3 n = normalize(vNrm);
  if (!gl_FrontFacing) n = -n;
  float lam = max(dot(n, uLight), 0.0);
  float top = max(n.z, 0.0);
  vec3 c = vCol * (uAmbient + 0.66 * lam + 0.12 * top);
  gl_FragColor = vec4(c, 1.0);
}
`

function compile(gl, type, src) {
  const sh = gl.createShader(type)
  gl.shaderSource(sh, src)
  gl.compileShader(sh)
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    throw new Error('shader: ' + gl.getShaderInfoLog(sh))
  }
  return sh
}

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
]
const norm = (a) => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1
  return [a[0] / l, a[1] / l, a[2] / l]
}

/**
 * 相机。yaw 绕竖直轴，pitch 是俯角（0 = 平视，π/2 = 正俯视）。
 * basis 里的 fwd 是「从相机指向场景」的方向，因此 vz 越大越远。
 *
 * 朝向固定为「正北朝上」：yaw = -π/2 时 right = +x（东）、up 含 +y（北），
 * 也就是相机从正南方往北看。不做旋转——转过之后北京就不像北京了。
 */
/** 默认俯角（弧度）：41° 左右，既能认出区界，柱子也有立体感 */
export const DEFAULT_PITCH = 0.72
/** 俯角可调范围：17°（近乎平视，柱高最明显）~ 83°（近乎俯视，最像地图） */
export const PITCH_MIN = 0.30
export const PITCH_MAX = 1.45

/** 默认缩放：略小于 1，让建城区四周的区界也能进画面 */
export const DEFAULT_ZOOM = 0.85

export function makeView(bbox) {
  const cx = (bbox.minX + bbox.maxX) / 2
  const cy = (bbox.minY + bbox.maxY) / 2
  const radius = Math.max(bbox.maxX - bbox.minX, bbox.maxY - bbox.minY) / 2
  return {
    bbox, cx, cy, radius,
    // 朝向固定「正北朝上」：yaw = -π/2 时 right = +x（东）、up 含 +y（北），
    // 也就是相机从正南方往北看。只允许改俯角，不允许绕竖直轴旋转。
    yaw: -Math.PI / 2, pitch: DEFAULT_PITCH, zoom: DEFAULT_ZOOM, panX: 0, panY: 0,
  }
}

/** 把屏幕位移换算成场景里的平移；正北朝上时拖动=平移，缩放时位置才不会跳 */
export function panBy(view, dxPx, dyPx, cssW, cssH) {
  if (!cssW || !cssH) return
  const b = basisOf(view, cssH / cssW)
  view.panX -= (dxPx * 2 * b.halfW) / cssW
  view.panY += (dyPx * 2 * b.halfH) / cssH
}

/** 最高的一根柱子有多高（米）：320 格 */
export const MAX_COLUMN_M = 320 * HEIGHT_M_PER_UNIT

export function basisOf(view, aspect) {
  const { yaw, pitch } = view
  const cp = Math.cos(pitch)
  const sp = Math.sin(pitch)
  const right = [-Math.sin(yaw), Math.cos(yaw), 0]
  const fwd = [-cp * Math.cos(yaw), -cp * Math.sin(yaw), -sp]
  let up = cross(right, fwd)
  if (up[2] < 0) up = [-up[0], -up[1], -up[2]]
  up = norm(up)

  const target = [
    view.cx + right[0] * view.panX + up[0] * view.panY,
    view.cy + right[1] * view.panX + up[1] * view.panY,
    right[2] * view.panX + up[2] * view.panY,
  ]
  const dist = view.radius * 6
  const eye = [
    target[0] - fwd[0] * dist,
    target[1] - fwd[1] * dist,
    target[2] - fwd[2] * dist,
  ]

  // 取景只保证「地面」完整入画；柱子是可以顶出画框的——用户明确说顶出去没关系，
  // 想看完整的柱顶自己缩小就行。留出柱高的话会让城市缩得很小。
  const a = Math.max(aspect || 1, 0.25)
  const groundW = view.radius * 1.04
  const groundH = view.radius * 1.04 * sp
  const halfW = Math.max(groundW, groundH / a) / view.zoom
  const halfH = halfW * a
  return { right, up, fwd, eye, halfW, halfH, depth: dist * 1.4 }
}

/** 世界坐标 → NDC；拾取和画布交互都用它 */
export function projectToNdc(pt, b) {
  const d = sub(pt, b.eye)
  return [dot(d, b.right) / b.halfW, dot(d, b.up) / b.halfH]
}

/**
 * 把一条街道面挤出成三角形（侧面 + 顶面）。
 * 这里只记录「底面 / 顶面」标记和所属街道槽位，真正的 z 在 setHeights 里填。
 */
function extrude(ring, rgb, slot, pos, zTpl, slots, nrm, col, line) {
  const n = ring.length
  const push = (x, y, isTop, nx, ny, nz) => {
    pos.push(x, y)
    zTpl.push(isTop)
    slots.push(slot)
    nrm.push(nx, ny, nz)
    col.push(rgb[0], rgb[1], rgb[2])
  }
  for (let i = 0; i < n; i++) {
    const [x1, y1] = ring[i]
    const [x2, y2] = ring[(i + 1) % n]
    const dx = x2 - x1
    const dy = y2 - y1
    const len = Math.hypot(dx, dy) || 1
    const nx = dy / len
    const ny = -dx / len
    push(x1, y1, 0, nx, ny, 0)
    push(x2, y2, 0, nx, ny, 0)
    push(x2, y2, 1, nx, ny, 0)
    push(x1, y1, 0, nx, ny, 0)
    push(x2, y2, 1, nx, ny, 0)
    push(x1, y1, 1, nx, ny, 0)
  }
  const tris = triangulate(ring.slice())
  for (let i = 0; i < tris.length; i += 3) {
    for (let k = 0; k < 3; k++) {
      const p = ring[tris[i + k]]
      push(p[0], p[1], 1, 0, 0, 1)
    }
  }
  if (line) {
    const edge = rgb.map((c) => c * 0.45)
    for (let i = 0; i < n; i++) {
      const a = ring[i]
      const b = ring[(i + 1) % n]
      line.pos.push(a[0], a[1], b[0], b[1])
      line.slot.push(slot, slot)
      line.col.push(edge[0], edge[1], edge[2], edge[0], edge[1], edge[2])
    }
  }
}

export class FoldScene {
  constructor(canvas) {
    this.canvas = canvas
    this.gl = canvas.getContext('webgl', {
      antialias: true, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: false,
    })
    if (!this.gl) throw new Error('WebGL 不可用')
    const gl = this.gl

    this.program = gl.createProgram()
    gl.attachShader(this.program, compile(gl, gl.VERTEX_SHADER, VS))
    gl.attachShader(this.program, compile(gl, gl.FRAGMENT_SHADER, FS))
    gl.linkProgram(this.program)
    if (!gl.getProgramParameter(this.program, gl.LINK_STATUS)) {
      throw new Error('link: ' + gl.getProgramInfoLog(this.program))
    }
    gl.useProgram(this.program)

    this.loc = {
      aPos: gl.getAttribLocation(this.program, 'aPos'),
      aZ: gl.getAttribLocation(this.program, 'aZ'),
      aNrm: gl.getAttribLocation(this.program, 'aNrm'),
      aCol: gl.getAttribLocation(this.program, 'aCol'),
      uRight: gl.getUniformLocation(this.program, 'uRight'),
      uUp: gl.getUniformLocation(this.program, 'uUp'),
      uFwd: gl.getUniformLocation(this.program, 'uFwd'),
      uEye: gl.getUniformLocation(this.program, 'uEye'),
      uScale: gl.getUniformLocation(this.program, 'uScale'),
      uDepth: gl.getUniformLocation(this.program, 'uDepth'),
      uBias: gl.getUniformLocation(this.program, 'uBias'),
      uLight: gl.getUniformLocation(this.program, 'uLight'),
      uAmbient: gl.getUniformLocation(this.program, 'uAmbient'),
    }

    gl.enable(gl.DEPTH_TEST)
    gl.disable(gl.CULL_FACE)
    gl.clearColor(0, 0, 0, 0)

    this.b = {}
    this.polys = []
    this.heights = null
  }

  _buf(target, arr) {
    const gl = this.gl
    const b = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, b)
    gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW)
    return b
  }

  /**
   * @param polys   foldGeo.buildCityGeo 的 polys
   * @param slotOf  Map<gkey, 槽位下标>
   * @param colorOf Map<gkey, [r,g,b]>
   * @param slotCount 槽位总数
   */
  build(polys, slotOf, colorOf, slotCount) {
    const gl = this.gl
    if (this.b.data) this.dispose()   // 切换查看范围时会重建，先把旧 buffer 释放掉
    this.polys = []
    this.slotOf = slotOf

    const pos = [], zTpl = [], slots = [], nrm = [], col = []
    const line = { pos: [], slot: [], col: [] }
    const pPos = [], pNrm = [], pCol = [], pZ = []

    for (const p of polys) {
      const gkey = p.gkey
      const slot = slotOf.has(gkey) ? slotOf.get(gkey) : -1
      const rgb = colorOf.get(gkey) || PLATE_RGB
      extrude(p.ring, rgb, slot, pos, zTpl, slots, nrm, col, line)

      // 每块面都铺一块贴地薄板：柱体升起来时把它罩住，没数据时它就是"留白"
      const n = p.ring.length
      for (let i = 0; i < n; i++) {
        const [x1, y1] = p.ring[i]
        const [x2, y2] = p.ring[(i + 1) % n]
        const dx = x2 - x1
        const dy = y2 - y1
        const len = Math.hypot(dx, dy) || 1
        const nx = dy / len
        const ny = -dx / len
        for (const [x, y, z, ny2] of [
          [x1, y1, 0, 0], [x2, y2, 0, 0], [x2, y2, PLATE_HEIGHT, 0],
          [x1, y1, 0, 0], [x2, y2, PLATE_HEIGHT, 0], [x1, y1, PLATE_HEIGHT, 0],
        ]) {
          pPos.push(x, y)
          pZ.push(z)
          pNrm.push(nx, ny, ny2)
          pCol.push(PLATE_RGB[0], PLATE_RGB[1], PLATE_RGB[2])
        }
      }
      const pt = triangulate(p.ring.slice())
      for (let i = 0; i < pt.length; i += 3) {
        for (let k = 0; k < 3; k++) {
          const v = p.ring[pt[i + k]]
          pPos.push(v[0], v[1])
          pZ.push(PLATE_HEIGHT)
          pNrm.push(0, 0, 1)
          pCol.push(PLATE_RGB[0], PLATE_RGB[1], PLATE_RGB[2])
        }
      }
      this.polys.push({ poly: p, slot })
    }

    this.vertCount = slots.length
    this.dataCount = slots.length
    this.plateCount = pPos.length / 2
    this.lineCount = line.slot.length
    this.zTpl = Uint8Array.from(zTpl)
    this.slotArr = Int32Array.from(slots)
    this.heights = new Float32Array(slotCount)
    this.zArr = new Float32Array(this.vertCount)

    this.b.data = {
      pos: this._buf('data', new Float32Array(pos)),
      z: this._buf('data', this.zArr),
      nrm: this._buf('data', new Float32Array(nrm)),
      col: this._buf('data', new Float32Array(col)),
    }
    this.b.plate = {
      pos: this._buf('plate', new Float32Array(pPos)),
      z: this._buf('plate', new Float32Array(pZ)),
      nrm: this._buf('plate', new Float32Array(pNrm)),
      col: this._buf('plate', new Float32Array(pCol)),
    }
    this.lineSlot = Int32Array.from(line.slot)
    this.lineZ = new Float32Array(this.lineCount)
    this.b.line = {
      pos: this._buf('line', new Float32Array(line.pos)),
      z: this._buf('line', this.lineZ),
      nrm: this._buf('line', new Float32Array(this.lineCount * 3)),
      col: this._buf('line', new Float32Array(line.col)),
    }
  }

  /** heights 长度 = 槽位数，单位是「格」（1 格 = HEIGHT_M_PER_UNIT 米）；0 表示这一年还没有数据 */
  setHeights(heights) {
    const gl = this.gl
    for (let s = 0; s < heights.length; s++) {
      this.heights[s] = heights[s] > 0 ? heights[s] * HEIGHT_M_PER_UNIT : 0
    }
    const z = this.zArr
    const zTpl = this.zTpl
    const slotArr = this.slotArr
    for (let i = 0; i < z.length; i++) {
      const s = slotArr[i]
      z[i] = s >= 0 && zTpl[i] ? this.heights[s] : 0
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.b.data.z)
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, z)

    const lz = this.lineZ
    for (let i = 0; i < lz.length; i++) {
      const s = this.lineSlot[i]
      lz[i] = s >= 0 ? this.heights[s] : 0
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.b.line.z)
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, lz)
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    const w = this.canvas.clientWidth
    const h = this.canvas.clientHeight
    if (!w || !h) return false
    const nw = Math.round(w * dpr)
    const nh = Math.round(h * dpr)
    if (this.canvas.width !== nw || this.canvas.height !== nh) {
      this.canvas.width = nw
      this.canvas.height = nh
    }
    return true
  }

  render(view) {
    if (!this.b.data) return
    if (!this.resize()) return
    const gl = this.gl
    const w = this.canvas.clientWidth
    const h = this.canvas.clientHeight
    if (!w || !h) return
    gl.viewport(0, 0, this.canvas.width, this.canvas.height)
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)

    const b = basisOf(view, h / w)
    const L = this.loc
    gl.useProgram(this.program)
    gl.uniform3fv(L.uRight, b.right)
    gl.uniform3fv(L.uUp, b.up)
    gl.uniform3fv(L.uFwd, b.fwd)
    gl.uniform3fv(L.uEye, b.eye)
    gl.uniform2f(L.uScale, 1 / b.halfW, 1 / b.halfH)
    gl.uniform1f(L.uDepth, b.depth)
    gl.uniform3fv(L.uLight, norm([-0.45, -0.62, 0.82]))

    gl.uniform1f(L.uBias, 0)
    gl.uniform1f(L.uAmbient, 0.6)
    this._draw(this.b.plate, 'TRIANGLES', this.plateCount)

    gl.uniform1f(L.uAmbient, 0.5)
    this._draw(this.b.data, 'TRIANGLES', this.dataCount)

    // 顶面描边：往相机方向挪一点点，避免和顶面打架
    gl.uniform1f(L.uBias, view.radius * 0.0016)
    gl.uniform1f(L.uAmbient, 0.95)
    this._draw(this.b.line, 'LINES', this.lineCount)
    gl.uniform1f(L.uBias, 0)
  }

  _draw(bufs, mode, count) {
    const gl = this.gl
    const L = this.loc
    const bind = (buf, loc, size) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, buf)
      gl.enableVertexAttribArray(loc)
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0)
    }
    bind(bufs.pos, L.aPos, 2)
    bind(bufs.z, L.aZ, 1)
    bind(bufs.nrm, L.aNrm, 3)
    bind(bufs.col, L.aCol, 3)
    gl.drawArrays(mode === 'LINES' ? gl.LINES : gl.TRIANGLES, 0, count)
  }

  /** 屏幕坐标（CSS px，相对 canvas）→ 最近的街道柱体 */
  pick(view, cssX, cssY) {
    const w = this.canvas.clientWidth
    const h = this.canvas.clientHeight
    if (!w || !h || !this.slotArr) return null
    const b = basisOf(view, h / w)
    const LIMIT = 26 * 26
    let best = null
    let bestD = Infinity
    let bestArea = -1
    for (const item of this.polys) {
      const p = item.poly
      const top = item.slot >= 0 ? this.heights[item.slot] : 0
      const ndc = projectToNdc([p.cx, p.cy, top], b)
      const sx = (ndc[0] * 0.5 + 0.5) * w
      const sy = (0.5 - ndc[1] * 0.5) * h
      const d = (sx - cssX) ** 2 + (sy - cssY) ** 2
      if (d > LIMIT) continue
      if (d < bestD - 16 || (Math.abs(d - bestD) <= 16 && p.area > bestArea)) {
        best = item
        bestD = Math.min(bestD, d)
        bestArea = p.area
      }
    }
    return best
  }

  dispose() {
    const gl = this.gl
    for (const k of Object.keys(this.b)) {
      const set = this.b[k]
      for (const key of Object.keys(set)) gl.deleteBuffer(set[key])
    }
    this.b = {}
  }
}
