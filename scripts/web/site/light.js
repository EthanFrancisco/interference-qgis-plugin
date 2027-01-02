"use strict";
// Draws everything on the front page as points of light, in one WebGL 2 program without a library.
// Each picture (a field, a file, a town, an icon) is a list of places and colours for the same points, and the points fly from one to the next.
function Light(canvas, N) {
  const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, powerPreference: "high-performance" });
  if (!gl) return null;
  const VS = `#version 300 es
precision highp float;
layout(location=0) in vec3 posA; layout(location=1) in vec4 colA; layout(location=2) in vec3 posB; layout(location=3) in vec4 colB; layout(location=4) in vec4 seed;
uniform mat4 uView, uProj; uniform float uMix, uTime, uDay, uFocus, uAper, uPx, uSplit, uWord, uLit, uNoise, uBorn, uDrive, uShow, uSway, uBold; uniform vec2 uWave; uniform vec3 uSrc, uPtr, uInk, uHot, uGood; uniform vec4 uPulse[3]; uniform vec4 uTouch; uniform highp sampler2D uCells;
out vec4 vCol; out float vSoft;
void main() {
  float m = clamp(uMix * 1.7 - seed.x * .7, 0., 1.); m = m * m * (3. - 2. * m);
  vec3 p = mix(posA, posB, m); vec4 c = mix(colA, colB, m);
  float flag = m < .5 ? colA.a : colB.a; vec4 cell = vec4(0.), lift = vec4(0.);
  if (flag > 9.5) { int id = int(mod(flag - 10. + .5, 512.)); cell = texelFetch(uCells, ivec2(id, 0), 0); lift = texelFetch(uCells, ivec2(id, 1), 0); if (flag < 500.) p.y += lift.x; else p.y *= 1. + lift.x / 2.25; }   // a wedge, or its mast
  float own = step(2.5, flag) * step(flag, 3.5), fly = sin(m * 3.14159) * step(.3, distance(posA, posB));
  vec3 q = p * .32 + seed.yzw * .6 + uTime * .12;
  p += fly * (1.1 + seed.y) * vec3(sin(q.y * 2.3 + q.z), cos(q.x * 1.9 - q.z * 1.3), sin(q.x * 1.7 + q.y * 1.1));
  p += (1. - uBorn) * (seed.yzw - .5) * vec3(34., 16., 30.) * mix(1., mix(.12, .5, own), uWord);
  if (uWord > 0. && own > 0.) {                         // the opening: the logo sways, and parts a little where the pointer is
    float turn = sin(uTime * .55) * .42 * uWord; p.xz = vec2(p.x * cos(turn) + p.z * sin(turn), p.z * cos(turn) - p.x * sin(turn));
    vec2 to = p.xy - uTouch.xy; float r = length(to); p.xy += to / max(r, .15) * exp(-r * r * uTouch.w * 3.) * uTouch.z * (.2 + seed.y * .5); p.z += exp(-r * r * uTouch.w * 3.) * uTouch.z * seed.z;
  }
  p += uSway * .05 * vec3(sin(uTime * .9 + seed.y * 6.28), cos(uTime * .7 + seed.z * 6.28), sin(uTime * .8 + seed.w * 6.28));
  float w = mix(uWave.x, uWave.y, m) * (1. - own), d = distance(p.xz, uSrc.xz), near = distance(p.xz, uPtr.xy);
  float seen = mix(1., exp(-near * near * .14), uShow), pull = exp(-d * .17) * uNoise * seen;
  float crest = sin(d * 2.5 - uTime * 3.4);
  p.y += w * (crest * pull * .62 + .1 * sin(p.x * .7 + uTime * .5) + .1 * cos(p.z * .6 - uTime * .4) + .34 * exp(-near * near * .8) * uPtr.z + uWord * (.26 * sin(p.z * .9 + p.x * .22 + uTime * .9) + .14 * sin(p.x * .55 - p.z * .3 - uTime * .6)));
  float hot = w * pull * (.25 + .75 * smoothstep(-.2, 1., crest)) * 1.5;
  for (int i = 0; i < 3; i++) { float age = uPulse[i].w, r = distance(p.xz, uPulse[i].xy) - age * 9.; float k = exp(-r * r * 1.6) * exp(-age * 1.1) * uPulse[i].z * step(.001, age); p.y += k * .9 * w; hot += k * .9 * w; }
  vec4 v = uView * vec4(p, 1.); gl_Position = uProj * v; float side = gl_Position.x / max(.01, gl_Position.w);
  vec3 ink = c.rgb * uInk; float a = mix(.5, 1., seed.z), big = .6 + seed.w * .7;
  if (flag > 9.5) { if (flag < 500.) { ink = mix(ink, cell.rgb, cell.a); big *= 1. + .5 * cell.a; a = mix(a * .8, 1., cell.a) * lift.y; } }
  else if (flag > 4.5) { ink = c.rgb; a = fract(flag); big = flag < 6. ? 1. : flag < 7. ? 1.9 : 3.6; }     // drawn anew for each picture
  else if (flag > .5 && flag < 2.5) {                       // a red cell; 1 gets well after the visit, 2 does not
    float well = flag < 1.5 ? smoothstep(-.004, .004, side - uSplit) : 0., on = smoothstep(0., 1., uLit * 22. - distance(p.xz, vec2(-11., 0.)));
    ink = mix(ink, mix(uHot, uGood, well), on); big *= 1. + .55 * on; a = mix(a, 1., on);
  } else if (flag > 2.5 && flag < 3.5) { ink = c.rgb * mix(1., .92, uDay); a = .95; big = 1.; }        // its own colour: icons
  else if (flag > 3.5) { float on = step(seed.x, uDrive); a = on; big = 1.1 + 2.2 * smoothstep(.02, 0., uDrive - seed.x); ink = mix(uInk * 1.3, uHot, .0); }
  ink = mix(ink, uHot, clamp(hot, 0., 1.)); big *= 1. + clamp(hot, 0., 1.) * .8; a = min(1., a + hot * .5) * mix(1., smoothstep(0., .5, uBorn), uWord);
  if (uSplit > -1.1 && uSplit < 1.1) { float line = exp(-pow((side - uSplit) * 90., 2.)); if (side < uSplit) ink = mix(ink, uHot, .2); ink = mix(ink, uInk * 1.3, line * .7); big *= 1. + line * .8; }      // before | after
  big *= 1. + uBold; float z = max(.05, -v.z);
  float blur = abs(z - uFocus) / z * uAper, s = (big * .034 / z) * uPx, full = s + blur * uPx;
  gl_PointSize = clamp(full, 1.2, 120.);
  vCol = vec4(ink, a * clamp(s * s / (full * full) * 1.5 + .012, 0., 1.) * clamp(s / 1.2, .25, 1.) * smoothstep(.1, 1.2, z) * smoothstep(46., 16., z)); vSoft = clamp(blur * uPx / full, 0., 1.);
}`, FS = `#version 300 es
precision mediump float; in vec4 vCol; in float vSoft; uniform highp float uDay; out vec4 o;
void main() { float r = length(gl_PointCoord - .5) * 2.; float a = vCol.a * smoothstep(1., mix(.15, .8, vSoft), r); if (a < .003) discard; o = vec4(vCol.rgb * a * mix(1.25, 1., uDay), a * uDay); }`;
  const make = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(o)); return o; };
  const prog = gl.createProgram(); gl.attachShader(prog, make(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, make(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(prog));
  gl.useProgram(prog); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  const QUAD = `#version 300 es
out vec2 v; void main() { v = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; gl_Position = vec4(v * 2. - 1., 0., 1.); }`, BLUR = `#version 300 es
precision mediump float; in vec2 v; uniform sampler2D uTex; uniform vec2 uStep; uniform float uCut; out vec4 o;
void main() { vec3 s = vec3(0.); for (int i = -4; i <= 4; i++) { vec3 c = texture(uTex, v + uStep * float(i)).rgb; s += max(c - uCut, 0.) * exp(-float(i * i) * .13); } o = vec4(s * .206, 1.); }`, SUM = `#version 300 es
precision mediump float; in vec2 v; uniform sampler2D uTex, uGlow; uniform float uGain; out vec4 o;
void main() { vec2 q = v - .5; o = vec4(texture(uTex, v).rgb * (1. - dot(q, q) * .35 * step(.01, uGain)) + texture(uGlow, v).rgb * uGain, 1.); }`;
  const link = (v, f) => { const p = gl.createProgram(); gl.attachShader(p, make(gl.VERTEX_SHADER, v)); gl.attachShader(p, make(gl.FRAGMENT_SHADER, f)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p)); return p; };
  const blurs = link(QUAD, BLUR), sums = link(QUAD, SUM), empty = gl.createVertexArray(), points = gl.createVertexArray(); let boards = [];
  const board = (w, h) => { const t = gl.createTexture(), b = gl.createFramebuffer(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v); gl.bindFramebuffer(gl.FRAMEBUFFER, b); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); gl.bindFramebuffer(gl.FRAMEBUFFER, null); return { t, b, w, h }; };
  const cells = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, cells); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 512, 2, 0, gl.RGBA, gl.FLOAT, null); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  const at = {}, u = n => at[n] || (at[n] = gl.getUniformLocation(prog, n));
  const buffer = data => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return b; };
  const point = (i, b, n, type) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, type || gl.FLOAT, false, 0, 0); };
  const rnd = (() => { let s = 7; return () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; })();
  const seeds = new Float32Array(N * 4); for (let i = 0; i < seeds.length; i++) seeds[i] = rnd();
  const seed = buffer(seeds); let W = 1, H = 1, dpr = 1;
  const me = {
    N, count: N, rnd, W: 1, H: 1, bloom: true, gain: .85,
    cells(data) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, cells); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 512, 2, gl.RGBA, gl.FLOAT, data); },
    // points that change all the time: loose.put(x, y, z, colour, strength 0 to 1, size 0 to 2)
    loose(max) { const P = new Float32Array(max * 3), C = new Float32Array(max * 4), pos = buffer(P), col = buffer(C); let n = 0; return { pos, col, get n() { return n; }, clear() { n = 0; }, put(x, y, z, c, a, s) { if (n >= max || a <= .004) return; const i = n * 3, j = n * 4; P[i] = x; P[i + 1] = y; P[i + 2] = z; C[j] = c[0]; C[j + 1] = c[1]; C[j + 2] = c[2]; C[j + 3] = 5 + (s || 0) + Math.min(.995, a); n++; }, send() { gl.bindBuffer(gl.ARRAY_BUFFER, pos); gl.bufferSubData(gl.ARRAY_BUFFER, 0, P, 0, n * 3); gl.bindBuffer(gl.ARRAY_BUFFER, col); gl.bufferSubData(gl.ARRAY_BUFFER, 0, C, 0, n * 4); } }; },
    picture(f) { const pos = new Float32Array(N * 3), col = new Float32Array(N * 4); let i = 0; f((x, y, z, c, flag) => { if (i >= N) return false; pos.set([x, y, z], i * 3); col.set([c[0], c[1], c[2], flag || 0], i * 4); i++; return i < N; }, N);
      // the points go in any order, so that a part of them already shows the whole picture
      const order = Array.from({ length: N }, (_, k) => k); for (let k = N - 1; k > 0; k--) { const j = rnd() * (k + 1) | 0; [order[k], order[j]] = [order[j], order[k]]; }
      const P = new Float32Array(N * 3), C = new Float32Array(N * 4); order.forEach((from, to) => { const s = i ? from % i : 0; P.set(pos.subarray(s * 3, s * 3 + 3), to * 3); C.set(col.subarray(s * 4, s * 4 + 4), to * 4); });
      return { pos: buffer(P), col: buffer(C) }; },
    line(list) { const P = new Float32Array(list.length * 3), C = new Float32Array(list.length * 4), Q = new Float32Array(list.length * 4); list.forEach((p, i) => { P.set(p, i * 3); C.set([1, 1, 1, 4], i * 4); Q.set([i / list.length, rnd(), rnd(), rnd() * .5], i * 4); }); return { pos: buffer(P), col: buffer(C), seed: buffer(Q), n: list.length }; },
    size(w, h, d) { d = Math.min(d, Math.sqrt((N < 50000 ? 1.5e6 : 4.5e6) / (w * h || 1))); W = me.W = w; H = me.H = h; dpr = d; canvas.width = Math.round(w * d); canvas.height = Math.round(h * d); for (const b of boards) { gl.deleteTexture(b.t); gl.deleteFramebuffer(b.b); } boards = []; },
    camera(eye, look, fov, shift) {
      const f = 1 / Math.tan(fov / 2), n = .05, far = 80, sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
      const z = unit(sub(eye, look)), x = unit(cross([0, 1, 0], z)), y = cross(z, x);
      me.eye = eye; me.axes = [x, y, z]; me.f = f; me.shift = shift;
      me.view = [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1];
      me.proj = [f / (W / H), 0, 0, 0, 0, f, 0, 0, shift[0], shift[1], -(far + n) / (far - n), -1, 0, 0, -2 * far * n / (far - n), 0];
    },
    spot(p) { const d = [0, 1, 2].map(i => p[i] - me.eye[i]), v = me.axes.map(a => a[0] * d[0] + a[1] * d[1] + a[2] * d[2]); return [((me.f / (W / H) * v[0]) / -v[2] - me.shift[0] + 1) / 2 * W, (1 - (me.f * v[1] / -v[2] - me.shift[1])) / 2 * H, v[2] < -.1, -v[2]]; },
    wall(px, py) { const a = (px / W * 2 - 1 + me.shift[0]) * (W / H) / me.f, b = (1 - py / H * 2 + me.shift[1]) / me.f, r = [0, 1, 2].map(i => me.axes[0][i] * a + me.axes[1][i] * b - me.axes[2][i]), k = -me.eye[2] / (r[2] || -1); return [me.eye[0] + r[0] * k, me.eye[1] + r[1] * k]; },
    ground(px, py) { const a = (px / W * 2 - 1 + me.shift[0]) * (W / H) / me.f, b = (1 - py / H * 2 + me.shift[1]) / me.f, r = [0, 1, 2].map(i => me.axes[0][i] * a + me.axes[1][i] * b - me.axes[2][i]); if (r[1] > -.02) return null; const k = -me.eye[1] / r[1]; return [me.eye[0] + r[0] * k, me.eye[2] + r[2] * k]; },
    draw(A, B, v, bg, line, loose) {
      const w = canvas.width, h = canvas.height, glow = me.bloom && v.uDay < .98;
      if (glow && !boards.length) boards = [board(w, h), board(w >> 2, h >> 2), board(w >> 2, h >> 2)];
      gl.bindVertexArray(points); gl.useProgram(prog); gl.enable(gl.BLEND); gl.bindFramebuffer(gl.FRAMEBUFFER, glow ? boards[0].b : null); gl.viewport(0, 0, w, h);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, cells); gl.uniform1i(u("uCells"), 0);
      gl.clearColor(bg[0], bg[1], bg[2], 1); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniformMatrix4fv(u("uView"), false, me.view); gl.uniformMatrix4fv(u("uProj"), false, me.proj); gl.uniform1f(u("uPx"), h * me.f / 2);
      for (const k in v) { const x = v[k]; if (k === "uPulse") gl.uniform4fv(u(k), x); else if (typeof x === "number") gl.uniform1f(u(k), x); else gl["uniform" + x.length + "fv"](u(k), x); }
      const put = (a, b, s, n) => { point(0, a.pos, 3); point(1, a.col, 4); point(2, b.pos, 3); point(3, b.col, 4); point(4, s, 4); gl.drawArrays(gl.POINTS, 0, n); };
      put(A, B, seed, me.count);
      gl.uniform1f(u("uMix"), 0); gl.uniform2fv(u("uWave"), [0, 0]); gl.uniform1f(u("uSway"), 0);
      if (line && v.uDrive > 0) put(line, line, line.seed, line.n);
      if (loose && loose.n) { gl.uniform1f(u("uBorn"), 1); put(loose, loose, seed, loose.n); }
      if (!glow) return;
      gl.disable(gl.BLEND); gl.bindVertexArray(empty); gl.useProgram(blurs); gl.activeTexture(gl.TEXTURE1); gl.uniform1i(gl.getUniformLocation(blurs, "uTex"), 1);
      const [all, one, two] = boards, step = gl.getUniformLocation(blurs, "uStep"), cut = gl.getUniformLocation(blurs, "uCut"), pass = (from, to, x, y, c) => { gl.bindFramebuffer(gl.FRAMEBUFFER, to.b); gl.viewport(0, 0, to.w, to.h); gl.bindTexture(gl.TEXTURE_2D, from.t); gl.uniform2f(step, x, y); gl.uniform1f(cut, c); gl.drawArrays(gl.TRIANGLES, 0, 3); };
      pass(all, one, 1 / one.w, 0, .16); pass(one, two, 0, 1.2 / one.h, 0); pass(two, one, 3 / one.w, 0, 0); pass(one, two, 0, 3 / one.h, 0);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h); gl.useProgram(sums); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, all.t); gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, two.t); gl.uniform1i(gl.getUniformLocation(sums, "uTex"), 1); gl.uniform1i(gl.getUniformLocation(sums, "uGlow"), 2); gl.uniform1f(gl.getUniformLocation(sums, "uGain"), me.gain * (1 - v.uDay)); gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
  };
  return me;
}
