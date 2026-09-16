import { createPointRenderer, PLACE, rgb } from './gl';
import type { Artwork } from './useArtwork';

const ROWS = 80;
const COLUMNS = 486;
const HEIGHT = 504;
const COLOR = { light: rgb('#204fff'), dark: rgb('#4a80ff') };

/**
 * A sheet of dots that runs past both edges of its container. The wave and
 * the dots travel together, so there is no seam to notice.
 */
const VERTEX = `
precision highp float;
attribute vec2 a_pos;
uniform float u_time, u_drag, u_lift, u_strength, u_age;
uniform vec2 u_pointer, u_origin;
uniform vec3 u_color;
${PLACE}
void main() {
  float span = u_box.x;
  float z = a_pos.y, v = z - 0.5;
  float stride = max(3.9, span / 480.0);
  float travel = u_time * 54.0 + u_drag * 85.0;
  float period = clamp(span * 0.85, 930.0, 1560.0);
  float x = mod(travel + v * 128.0, stride) - stride + a_pos.x * stride;
  float phase = (x - travel - v * 128.0) * 6.28318 / period;
  float y = 250.0 + sin(phase + z * 3.9 + 1.25) * 80.0
    + cos(phase * 1.75 - z * 4.4 + 0.36 * sin(u_time * 0.64)) * 55.0
    + v * (110.0 + sin(phase * 1.5 + z * 6.0 + u_time * 0.28) * 44.0)
    + u_lift * v * 34.0 + sin(phase * 0.5 + z * 5.0 + u_time * 0.32) * 12.0;
  vec2 at = vec2(x, y);
  float near = dot(at - u_pointer, at - u_pointer) / 12100.0;
  if (near < 1.0) y -= u_strength * pow(1.0 - near, 3.0) * 39.0;
  if (u_age < 1.5) {
    float q = (distance(at, u_origin) - u_age * 420.0) / 38.0;
    y += sin(q * 2.2) * exp(-q * q) * (1.0 - u_age / 1.5) * 28.0;
  }
  place(vec2(x, y), 1.26 + z * 0.42, u_color, 0.91 - z * 0.53);
}`;

export function createWave(canvas: HTMLCanvasElement): Artwork | null {
  const points = createPointRenderer(canvas, VERTEX);
  if (!points) return null;
  const grid = new Float32Array(ROWS * COLUMNS * 2);
  for (let j = 0, at = 0; j < ROWS; j++) {
    for (let i = 0; i < COLUMNS; i++) {
      grid[at++] = i;
      grid[at++] = j / (ROWS - 1);
    }
  }
  const sheet = points.add({ data: grid, layout: { a_pos: 2 } });

  let time = 0;
  let drag = 0;
  let velocity = 0;
  let held = false;
  let hovering = false;
  let strength = 0;
  let lift = 0;
  let aim = 0;
  let age = 2;
  let pointer = [0, 0];
  let origin = [0, 0];
  const span = () => Math.max(680, (HEIGHT * canvas.clientWidth) / Math.max(1, canvas.clientHeight));
  const toArt = (x: number, y: number) => [x * span(), y * HEIGHT];

  return {
    frame(dt, dark) {
      time += dt;
      age += dt;
      if (dt) {
        const ease = 1 - Math.exp(-dt * 9);
        strength += ((hovering ? 1 : 0) - strength) * ease;
        lift += (aim - lift) * ease;
        if (!held) {
          drag += velocity * dt;
          velocity *= Math.exp(-dt * 5);
        }
      }
      if (!points.resize()) return;
      points.clear();
      points.draw(sheet, {
        u_canvas: [canvas.width, canvas.height], u_box: [span(), HEIGHT],
        u_time: time, u_drag: drag, u_lift: lift, u_strength: strength, u_age: age,
        u_pointer: pointer, u_origin: origin, u_color: COLOR[dark ? 'dark' : 'light'],
      });
    },
    pointerDown(x, y) {
      held = true;
      velocity = 0;
      pointer = toArt(x, y);
    },
    pointerMove(x, y, dx, _dy, dragging) {
      pointer = toArt(x, y);
      hovering = true;
      aim = y * 2 - 1;
      if (dragging) {
        drag += dx * 7.8;
        velocity = Math.max(-3, Math.min(3, dx * 120));
      }
    },
    pointerUp() {
      held = false;
    },
    pointerLeave() {
      hovering = false;
      aim = 0;
    },
    activate(paused) {
      if (paused) {
        drag += 0.55;
        return;
      }
      origin = pointer[0] ? pointer : [span() / 2, HEIGHT / 2];
      age = 0;
    },
    key(key) {
      const step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[key];
      if (!step) return false;
      drag += step * 0.42;
      return true;
    },
    dispose: points.dispose,
  };
}
