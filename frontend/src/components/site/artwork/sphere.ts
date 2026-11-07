import { createPointRenderer, LOGO_PATH, PLACE, rgb } from './gl';
import type { Artwork } from './useArtwork';

const { sin, cos, sqrt, pow, max, abs, round, PI } = Math;
const TAU = PI * 2;
/** Artwork units: a 720 by 624 box with the sphere centred on (354, 315). */
export const BOX = [720, 624] as const;
const CENTRE = [354, 315];

const INKS = {
  light: ['#133eff', '#082dd7', '#4679ff', '#0825a7', '#669bff'].flatMap(rgb),
  dark: ['#5f88ff', '#8cadff', '#416ef5', '#c3d4ff', '#3259d6'].flatMap(rgb),
};
const MARK = { light: rgb('#204fff'), dark: rgb('#5c8dff') };

const VERTEX = `
precision highp float;
attribute vec3 a_pos;
attribute vec3 a_look;
attribute vec3 a_target;
uniform float u_still, u_time, u_turn, u_tilt, u_twist, u_blend, u_over, u_pulse;
uniform vec2 u_pointer, u_origin, u_centre;
uniform vec3 u_inks[5];
uniform vec3 u_mark;
${PLACE}
vec2 turned(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(p.x * c - p.y * s, p.x * s + p.y * c); }
void main() {
  float size = a_look.x, alpha = a_look.y;
  vec3 ink = a_look.z < 0.5 ? u_inks[0] : a_look.z < 1.5 ? u_inks[1] : a_look.z < 2.5 ? u_inks[2] : a_look.z < 3.5 ? u_inks[3] : u_inks[4];
  float f = u_blend * u_blend * (3.0 - 2.0 * u_blend);
  vec2 p;
  if (u_still > 0.5) {
    p = turned(a_pos.xy, radians(u_turn * 13.0 + 2.5 * sin(u_time * 0.4)));
    alpha *= 1.0 - f * 0.969;
  } else {
    float a = u_turn + 0.135 * sin(u_time * 0.39), b = u_tilt + 0.084 * sin(u_time * 0.55);
    float z = a_pos.z * cos(a) - a_pos.x * sin(a);
    p = vec2(a_pos.x * cos(a) + a_pos.z * sin(a), a_pos.y * cos(b) - z * sin(b));
    alpha *= clamp((z * cos(b) + a_pos.y * sin(b) + 50.0) / 90.0, 0.0, 1.0);
    if (f > 0.0) {
      vec2 goal = turned(a_target.xy, u_twist + 0.045 * sin(u_time * 0.68));
      float bend = sin(f * 3.14159) * 30.0;
      p += (goal - p) * f + bend * vec2(sin(a_pos.z * 0.04 + u_time), cos(a_pos.x * 0.04 + u_time));
      size += (2.14 - size) * f;
      alpha += (0.96 - a_target.z * 0.152 - alpha) * f;
      ink = mix(ink, u_mark, f);
    }
    vec2 away = p - u_pointer;
    float near = dot(away, away) / 12250.0;
    if (near < 1.0) {
      float push = pow(1.0 - near, 3.0) * u_over;
      p += away * push * 0.72;
      size *= 1.0 + push;
      alpha += push * 0.48;
    }
    if (u_pulse < 1.45) {
      vec2 out_ = p - u_origin;
      float reach = length(out_) + 0.1, q = (reach - u_pulse * 425.0) / 33.0;
      float wave = sin(q * 2.3) * exp(-q * q) * (1.0 - u_pulse / 1.45);
      p += out_ / reach * wave * 32.0;
      size *= 1.0 + abs(wave) * 2.0;
    }
  }
  place(p + u_centre, size, ink, alpha);
}`;

/** The rippled point field, projected onto a sphere. Same seed, same sphere. */
function pointField(density: number) {
  const still: number[] = [];
  const moving: number[] = [];
  let seed = 171;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const keep = (n: number) => density >= 1 || (n * 0.618034) % 1 < density;
  const dot = (n: number, x: number, y: number, r: number, alpha: number, ink: number) => {
    if (keep(n)) still.push(x, y, 0, r, alpha, ink);
  };

  for (let j = 0; j < 21000; j++) {
    const t = rand() * TAU;
    const q = rand();
    const r = 204 + pow(q, 3) * 151 + 23 * rand();
    const shade = sin(3 * t + 4 * q);
    const size = (0.2 + 0.68 * rand()) * (1.2 - 0.38 * q);
    const alpha = (0.1 + 0.53 * rand()) * (1 - q * 0.78) * (1.1 + shade * 0.4);
    dot(j, cos(t) * r, sin(t) * r * 0.95, size, alpha, rand() > 0.5 ? 0 : 2);
  }

  for (let layer = 0; layer < 3; layer++) {
    const n = [152, 186, 201][layer];
    const shift = layer * 0.47;
    for (let i = 0; i <= n; i++) {
      const t = (PI * (i + 0.5)) / (n + 1);
      const rad = sin(t);
      const count = round((layer === 2 ? 365 : 345) * rad);
      for (let j = 0; j < count; j++) {
        const p = ((j + (i % 2) * 0.5) * TAU) / count;
        let x = cos(p) * rad;
        let y = cos(t);
        let z = sin(p) * rad;
        const wave = sin(x * 3.8 + z * 2.15 + shift + sin(y * 4 + 0.9)) * sin(y * 3 - z * 2 + shift);
        const ridge = sin(x * 5.5 + z * 4 + wave * 2 + shift) * cos(y * 5 + shift + 2 * x);
        const f = 0.34 + 0.27 * sin(4 * y + shift) + 0.12 * cos(5 * x + y) + 0.08 * ridge;
        [y, z] = [y * cos(f) - z * sin(f), y * sin(f) + z * cos(f)];
        const twist = -0.43 + 0.42 * sin(z * 3.2 + shift + y * 2.1) + 0.31 * wave;
        [x, y] = [x * cos(twist) - y * sin(twist), x * sin(twist) + y * cos(twist)];
        const r = [202, 215, 224][layer] + (layer === 2 ? 13 : 23) * wave + ridge * 8;
        const m = (sin(6 * y + 4 * x + 3.2 * sin(2 * x - 1.6 * z) + shift + 1.9 * wave) + 1) / 2;
        const side = max(0, x * 0.84 - y * 0.61);
        const dust = pow(side, 3) * pow(rand(), 4) * 94 + pow(rand(), 12) * 12;
        const noise = 0.14 + (layer !== 2 ? 1.1 : 0.08) + dust * 0.35;
        const u = x * (r + dust) + (rand() - 0.5) * noise;
        const v = y * (r + dust) + (rand() - 0.5) * noise;
        const front = z > 0;
        const alpha = [0.29, 0.51, 0.98][layer] * (front ? 0.96 : 0.4) * (0.33 + 0.73 * m);
        const size = (layer === 2 ? 1.03 : 0.78) * (0.62 + 0.61 * m + 0.18 * rand()) * (front ? 1.13 : 0.85);
        const ink = front ? (m > 0.82 ? (z > 0.5 ? 1 : 3) : m > 0.4 ? 0 : 2) : 2;
        if (layer === 2 && (j + i) % 3 === 0) moving.push(u, v, z * r, size * 1.12, alpha, ink);
        else dot(i * 397 + j, u, v, size, alpha, ink);
      }
    }
  }

  for (let j = 0; j < 14500; j++) {
    const p = rand() * TAU;
    const q = rand();
    const x = cos(p);
    const y = sin(p);
    const burst = max(0.075, x * 0.8 - y * 0.6);
    const r = 207 + rand() * 15 + pow(q, 2) * (22 + 145 * burst) + sin(5 * p) * 6;
    const at = [x * r + rand() * 6, y * r + rand() * 6];
    dot(j, at[0], at[1], (0.2 + rand() * 0.88) * (1 - q * 0.45), (0.24 + rand() * 0.67) * (1 - 0.76 * q), j % 3);
  }
  return { still: new Float32Array(still), moving };
}

/** Gives every moving point a place on the ThreatForge mark. */
function withTargets(moving: number[]) {
  const mask = document.createElement('canvas').getContext('2d')!;
  const path = new Path2D(LOGO_PATH);
  const places: [number, number][] = [];
  for (let j = 0; j < 86; j++) {
    for (let i = 0; i < 80; i++) {
      const x = i * 0.48;
      const y = j * 0.48;
      if (mask.isPointInPath(path, x, y)) places.push([(x - 19) * 10.55, (y - 19.5) * 10.55]);
    }
  }
  const count = moving.length / 6;
  const packed = new Float32Array(count * 9);
  for (let i = 0; i < count; i++) {
    const [x, y] = places[i % places.length];
    const depth = Math.floor(i / places.length);
    for (let k = 0; k < 6; k++) packed[i * 9 + k] = moving[i * 6 + k];
    packed[i * 9 + 6] = x + (depth - 2) * 3.65;
    packed[i * 9 + 7] = y + (depth - 2) * 2.75;
    packed[i * 9 + 8] = depth;
  }
  return packed;
}

/** Milliseconds of holding before the logo forms, so that scrolling past does not start it. */
const HOLD = 120;

/** The sphere forms the ThreatForge logo while it is held. A click switches to the logo and back. `onFrame` gets its angle and how much of the logo has formed. */
export function createSphere(canvas: HTMLCanvasElement, onFrame: (degrees: number, formed: number) => void): Artwork | null {
  const points = createPointRenderer(canvas, VERTEX);
  if (!points) return null;
  const field = pointField(canvas.clientWidth < 520 ? 0.45 : 1);
  const still = points.add({ data: field.still, layout: { a_pos: 3, a_look: 3 } });
  const moving = points.add({ data: withTargets(field.moving), layout: { a_pos: 3, a_look: 3, a_target: 3 } });

  let time = 0;
  let turn = 0;
  let tilt = 0;
  let twist = 0;
  let spin = 0;
  let over = 0;
  let hovering = false;
  let held = false;
  let since = 0;
  let on = false;
  let blend = 0;
  let pointer = [900, 900];
  const toArt = (x: number, y: number) => [x * BOX[0] - CENTRE[0], y * BOX[1] - CENTRE[1]];

  return {
    frame(dt, dark) {
      time += dt;
      if (dt) {
        const goal = on || (held && performance.now() - since > HOLD) ? 1 : 0;
        blend += Math.sign(goal - blend) * Math.min(abs(goal - blend), dt * 1.5);
        over += ((hovering ? 1 : 0) - over) * (1 - Math.exp(-dt * 5));
        if (!held) {
          turn += spin * dt;
          spin *= Math.exp(-dt * 3.8);
        }
      }
      if (!points.resize()) return;
      points.clear();
      const shared = {
        u_canvas: [canvas.width, canvas.height], u_box: BOX, u_centre: CENTRE,
        u_time: time, u_turn: turn, u_tilt: tilt, u_twist: twist, u_blend: blend,
        u_over: over, u_pointer: pointer,
        u_inks: INKS[dark ? 'dark' : 'light'], u_mark: MARK[dark ? 'dark' : 'light'],
      };
      points.draw(still, { ...shared, u_still: 1 });
      points.draw(moving, { ...shared, u_still: 0 });
      onFrame(-turn * 7 + 1.6 * sin(time * 0.3), blend);
    },
    pointerDown(x, y, paused) {
      held = true;
      since = performance.now();
      spin = 0;
      if (!blend) twist = 0;
      if (paused) blend = 1;
      pointer = toArt(x, y);
    },
    pointerMove(x, y, dx, dy, dragging) {
      pointer = toArt(x, y);
      hovering = true;
      if (!dragging) return;
      const across = dx * canvas.clientWidth;
      twist += across * 0.004;
      turn += across * 0.009;
      tilt -= dy * canvas.clientHeight * 0.009;
      spin = max(-3, Math.min(3, across * 0.16));
    },
    pointerUp(paused) {
      held = false;
      if (paused) blend = on ? 1 : 0;
    },
    pointerLeave() {
      hovering = false;
    },
    activate(paused) {
      if (paused) {
        twist += 0.08;
        turn += 0.36;
        return;
      }
      origin = sqrt(pointer[0] ** 2 + pointer[1] ** 2) < 330 ? pointer : [0, 0];
      pulse = 0;
    },
    key(key) {
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[key];
      if (!step) return false;
      twist += (step[0] + step[1]) * 0.06;
      turn += step[0] * 0.18;
      tilt += step[1] * 0.18;
      return true;
    },
    setMark(on, instantly) {
      goal = on ? 1 : 0;
      spin = 0;
      twist = 0;
      if (instantly) blend = goal;
    },
    dispose: points.dispose,
  };
}
