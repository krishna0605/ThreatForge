import { LOGO_PATH } from '@/lib/logo';
import { createPointRenderer, PLACE, rgb } from './gl';
import type { Artwork } from './useArtwork';

const BOX = [660, 550] as const;
const COLOR = { light: rgb('#204fff'), dark: rgb('#4a80ff') };
const LAYERS = 6;

/** The mark as a solid object: two dotted faces joined by dotted edges. */
const VERTEX = `
precision highp float;
attribute vec4 a_pos;
uniform float u_time, u_dust;
uniform vec2 u_angle;
uniform vec3 u_color;
${PLACE}
void main() {
  float ca = cos(u_angle.x), sa = sin(u_angle.x), cb = cos(u_angle.y), sb = sin(u_angle.y);
  if (u_dust > 0.5) {
    vec2 drift = vec2(sin(u_time + a_pos.w) * 4.0 - sa * 25.0, cos(u_time * 0.7 + a_pos.w) * 5.0 - sb * 22.0);
    place(a_pos.xy + drift, a_pos.z, u_color, fract(a_pos.w * 7.13) * 0.48);
    return;
  }
  float layer = a_pos.z;
  // Layers are stored back to front; the depth flips with the side in view.
  float depth = layer * (ca * cb >= 0.0 ? 5.0 : -5.0);
  bool face = abs(layer) > 5.5;
  vec2 p = a_pos.xy - depth * vec2(0.34, 0.29);
  float y = p.y * cb - depth * sb, z = p.y * sb + depth * cb;
  float scale = 1280.0 / (1280.0 + p.x * sa - z * ca);
  vec2 at = vec2(330.0 + (p.x * ca + z * sa) * scale, 271.0 + 4.0 * sin(u_time * 0.82) + y * scale);
  float alpha = face ? (layer > 0.0 ? 0.98 : 0.21) : 0.34 + 0.033 * layer;
  place(at, (face ? 2.46 : 2.3) * scale, u_color, alpha);
}`;

function sampleMark() {
  const context = document.createElement('canvas').getContext('2d')!;
  const path = new Path2D(LOGO_PATH);
  const inside = (i: number, j: number) => context.isPointInPath(path, i * 0.48, j * 0.48);
  const faces: number[][] = [];
  const edges: number[][] = [];
  const dust: number[] = [];
  let seed = 99;
  const rand = () => (seed = Math.imul(seed, 16807) >>> 0) / 4294967296;
  for (let j = -5; j < 88; j++) {
    for (let i = -8; i < 86; i++) {
      const x = i * 5.472 - 216;
      const y = j * 5.472 - 221;
      if (inside(i, j)) {
        faces.push([x, y]);
        if (!inside(i - 1, j) || !inside(i + 1, j) || !inside(i, j - 1) || !inside(i, j + 1)) edges.push([x, y]);
      } else if (rand() > 0.6) {
        dust.push(x + 335 + rand() * 50, y + 258 + rand() * 30, rand() * 1.3, rand() * TAU);
      }
    }
  }
  const solid: number[] = [];
  for (let layer = -LAYERS; layer <= LAYERS; layer++) {
    for (const [x, y] of Math.abs(layer) === LAYERS ? faces : edges) solid.push(x, y, layer, 0);
  }
  return { solid: new Float32Array(solid), dust: new Float32Array(dust) };
}
const TAU = Math.PI * 2;

export function createMark(canvas: HTMLCanvasElement): Artwork | null {
  const points = createPointRenderer(canvas, VERTEX);
  if (!points) return null;
  const sampled = sampleMark();
  const dust = points.add({ data: sampled.dust, layout: { a_pos: 4 } });
  const solid = points.add({ data: sampled.solid, layout: { a_pos: 4 } });

  let time = 0;
  let angle = 0;
  let pitch = 0;
  let velocity = 0;
  let flip = 0;
  let nudge = 0;
  let sway = 0;
  let held = false;
  let aim = [0, 0];
  let lean = [0, 0];
  const clamp = (value: number) => Math.max(-0.75, Math.min(0.75, value));

  return {
    frame(dt, dark) {
      time += dt;
      if (dt) {
        const ease = 1 - Math.exp(-dt * 9);
        lean = [lean[0] + (aim[0] - lean[0]) * ease, lean[1] + (aim[1] - lean[1]) * ease];
        sway += (nudge - sway) * ease;
        nudge *= Math.exp(-dt * 3);
        if (!held) {
          const turn = flip * (1 - Math.exp(-dt * 6));
          angle += velocity * dt + turn;
          flip -= turn;
          velocity *= Math.exp(-dt * 5);
        }
      }
      if (!points.resize()) return;
      points.clear();
      const shared = {
        u_canvas: [canvas.width, canvas.height], u_box: BOX, u_time: time,
        u_angle: [
          angle + 0.095 * Math.sin(time * 0.69) + lean[0] * 0.24 + sway * 0.09,
          pitch + 0.056 * Math.sin(time * 0.81) - lean[1] * 0.22,
        ],
        u_color: COLOR[dark ? 'dark' : 'light'],
      };
      points.draw(dust, { ...shared, u_dust: 1 });
      points.draw(solid, { ...shared, u_dust: 0 });
    },
    pointerDown() {
      held = true;
      velocity = 0;
      flip = 0;
    },
    pointerMove(x, y, dx, dy, dragging) {
      aim = [x * 2 - 1, y * 2 - 1];
      if (!dragging) return;
      const turn = dx * TAU * 1.25;
      angle += turn;
      pitch = clamp(pitch - dy * 2.3);
      velocity = Math.max(-3, Math.min(3, turn * 30));
    },
    pointerUp() {
      held = false;
    },
    pointerLeave() {
      aim = [0, 0];
    },
    activate(paused) {
      velocity = 0;
      if (paused) angle += Math.PI;
      else flip += Math.PI;
    },
    key(key) {
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[key];
      if (key === 'Home') {
        angle = 0;
        pitch = 0;
        return true;
      }
      if (!step) return false;
      angle += (step[0] * Math.PI) / 8;
      pitch = clamp(pitch + step[1] * 0.16);
      return true;
    },
    nudge(strength) {
      nudge = strength;
    },
    dispose: points.dispose,
  };
}
