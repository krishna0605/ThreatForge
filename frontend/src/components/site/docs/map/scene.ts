import { LOGO_PATH } from '../../artwork/gl';
import type { Artwork } from '../../artwork/useArtwork';

const { sin, cos, min, max, abs, sign, hypot, PI } = Math;
type Point = readonly [number, number];
type Rgb = readonly [number, number, number];

/** The parts in the order a scan meets them. */
export const ROUTE = ['website', 'api', 'queue', 'worker', 'models', 'database'] as const;
export type PartId = (typeof ROUTE)[number];

/** Where each part stands: centre, width, depth and height, in blocks. */
const PLACES: Record<PartId, { at: Point; size: Point; height: number }> = {
  website: { at: [-5, 4], size: [2.8, 1.5], height: 2.15 },
  api: { at: [-1, 4], size: [1.9, 1.9], height: 1.75 },
  queue: { at: [-1, 0], size: [1.35, 3], height: 1.2 },
  worker: { at: [3, -1], size: [2.4, 2], height: 1.6 },
  models: { at: [7, -1], size: [2.1, 2.1], height: 1.85 },
  database: { at: [3, 4], size: [2.2, 2.2], height: 1.85 },
};
const PATHS: [Point, Point][] = [
  [[-5, 4], [-1, 4]],
  [[-1, 4], [-1, -1]],
  [[-1, -1], [3, -1]],
  [[3, -1], [7, -1]],
  [[3, -1], [3, 4]],
  [[-1, 4], [3, 4]],
];

/** One scan from upload to report, in seconds. */
const LOOP = 17;
type Cargo = 'file' | 'signal' | 'report';
const TRIPS: { from: Point; to: Point; start: number; end: number; cargo: Cargo; stays?: boolean }[] = [
  { from: [-3.5, 4], to: [-2.05, 4], start: 0.4, end: 2, cargo: 'file' },
  { from: [-1, 2.95], to: [-1, 1.6], start: 2.6, end: 4.1, cargo: 'file' },
  { from: [-0.25, -1], to: [3, -1], start: 5.4, end: 7.2, cargo: 'file', stays: true },
  { from: [4.3, -1], to: [5.85, -1], start: 7.7, end: 8.7, cargo: 'signal' },
  { from: [5.85, -1], to: [4.3, -1], start: 9.2, end: 10.1, cargo: 'signal' },
  { from: [3, 0.1], to: [3, 2.8], start: 10.9, end: 12.3, cargo: 'report' },
  { from: [1.8, 4], to: [0.05, 4], start: 12.9, end: 14.2, cargo: 'report' },
  { from: [-2.05, 4], to: [-3.5, 4], start: 14.8, end: 16.3, cargo: 'report' },
];
/** The moment that is shown to people who asked for less motion. */
const STILL = 8.45;

const LOOK = {
  light: {
    ground: [251, 252, 254], dot: [32, 79, 255], dots: 0.26, path: [226, 234, 255], shadow: [24, 56, 150], depth: 0.03,
    top: [255, 255, 255], front: [231, 238, 254], side: [203, 216, 250], detail: [32, 79, 255], faint: [203, 216, 250], edge: [167, 187, 245],
  },
  dark: {
    ground: [14, 18, 26], dot: [143, 173, 255], dots: 0.24, path: [30, 43, 74], shadow: [0, 0, 0], depth: 0.09,
    top: [46, 60, 92], front: [33, 45, 71], side: [24, 33, 54], detail: [143, 173, 255], faint: [70, 88, 130], edge: [86, 108, 164],
  },
} satisfies Record<string, Record<string, Rgb | number | number[]>>;
const LIT = { top: [86, 124, 255], front: [40, 86, 255], side: [21, 58, 212], detail: [255, 255, 255], faint: [150, 175, 255], edge: [150, 178, 255] };
type Shade = keyof typeof LIT;

const mix = (a: readonly number[], b: readonly number[], t: number): Rgb => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
  a[2] + (b[2] - a[2]) * t,
];
const css = (c: readonly number[], alpha = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${alpha})`;
const clamp = (v: number, low = 0, high = 1) => max(low, min(high, v));
const ease = (v: number) => {
  const t = clamp(v);
  return t * t * (3 - 2 * t);
};
/** 0 before `start`, 1 after `end`. */
const during = (time: number, start: number, end: number) => ease((time - start) / (end - start));

function rounded(w: number, d: number, r: number): Point[] {
  const points: Point[] = [];
  const corners = [[w / 2 - r, d / 2 - r, 0], [r - w / 2, d / 2 - r, 1], [r - w / 2, r - d / 2, 2], [w / 2 - r, r - d / 2, 3]];
  for (const [x, y, quarter] of corners) {
    for (let i = 0; i <= 5; i++) {
      const angle = ((quarter + i / 5) * PI) / 2;
      points.push([x + r * cos(angle), y + r * sin(angle)]);
    }
  }
  return points;
}
const circle = (r: number, steps = 40): Point[] =>
  Array.from({ length: steps }, (_, i) => [r * cos((i / steps) * 2 * PI), r * sin((i / steps) * 2 * PI)] as const);

const SHAPES = {
  windowFoot: rounded(2.8, 1.5, 0.24), window: rounded(2.5, 1.8, 0.14),
  apiFoot: rounded(1.9, 1.9, 0.28), unit: rounded(1.55, 1.55, 0.22),
  queueFoot: rounded(1.35, 3, 0.24), ticket: rounded(0.95, 0.98, 0.12),
  workerFoot: rounded(2.4, 2, 0.28), post: rounded(0.2, 0.2, 0.07), beam: rounded(0.24, 1.86, 0.08),
  modelFoot: rounded(2.1, 2.1, 0.32), plate: rounded(1.8, 1.8, 0.3), leg: circle(0.045, 10),
  dataFoot: circle(1.14), disc: circle(0.98),
  file: rounded(0.62, 0.78, 0.1), signal: circle(0.13, 16),
};

/** Dots on the ground, fainter towards the edges. */
const GROUND: [number, number, number][] = [];
for (let x = -9; x <= 11; x += 0.5) {
  for (let y = -7; y <= 10; y += 0.5) {
    const strength = 1 - hypot((x - 1) / 9.6, (y - 1.5) / 7.6);
    if (strength > 0.03) GROUND.push([x, y, min(1, strength * 1.7)]);
  }
}

export interface Spot { x: number; y: number; width: number; height: number }
export interface Scene extends Artwork {
  select(id: PartId | null): void;
  point(id: PartId | null): void;
  turn(dx: number, dy: number): void;
  /** Lets go of the map, which then turns back to its normal view. */
  release(): void;
}

/**
 * The parts of ThreatForge as small solid models. Everything is drawn with one
 * parallel camera, so a flat drawing on any wall is a plain 2D transform.
 * `onPlace` says where each part is on screen. `aside` is the width covered by the panel.
 */
export function createScene(canvas: HTMLCanvasElement, onPlace: (spots: Record<PartId, Spot>) => void, aside: () => number): Scene | null {
  const context = canvas.getContext('2d');
  if (!context) return null;
  const ctx = context;
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  const logo = new Path2D(LOGO_PATH);

  let time = 0;
  let selected: PartId | null = null;
  let pointed: PartId | null = null;
  let turned = 0;
  let leaned = 0;
  let started = false;
  let base = PI / 4;
  const lit = Object.fromEntries(ROUTE.map((id) => [id, 0])) as Record<PartId, number>;
  const fog = { ...lit };
  const cam = { x: 1, y: 2, z: 0.6, yaw: PI / 4, tilt: 0.58, scale: 80, left: 0, top: 0 };
  let look: (typeof LOOK)['light'] = LOOK.light;
  let ratio = 1;
  let glow = 0;
  let haze = 0;
  let cy = 1, sy = 0, ct = 1, st = 0;

  /** From blocks to pixels on the canvas. */
  const project = (x: number, y: number, z: number): Point => {
    const dx = x - cam.x, dy = y - cam.y;
    return [
      (cam.left + (dx * cy - dy * sy) * cam.scale) * ratio,
      (cam.top + ((dx * sy + dy * cy) * st - (z - cam.z) * ct) * cam.scale) * ratio,
    ];
  };
  const nearness = (x: number, y: number) => x * sy + y * cy;
  const tone = (shade: Shade) => mix(mix(look[shade], LIT[shade], glow), look.ground, haze);

  function polygon(points: readonly Point[], fill: string, seam = false) {
    ctx.beginPath();
    points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    if (seam) {
      ctx.strokeStyle = fill;
      ctx.lineWidth = ratio * 0.7;
      ctx.stroke();
    }
  }

  /** A shape pulled out of the ground (`z`) or standing upright and pulled towards the front (`y`). */
  function solid(shape: Point[], axis: 'y' | 'z', x: number, y: number, z: number, depth: number, size = 1) {
    const place = (a: number, b: number, c: number) =>
      axis === 'z' ? project(x + a * size, y + b * size, z + c) : project(x + a * size, y + c, z + b * size);
    for (let i = 0; i < shape.length; i++) {
      const a = shape[i], b = shape[(i + 1) % shape.length];
      const length = hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const nx = (b[1] - a[1]) / length, nb = (a[0] - b[0]) / length;
      const facing = axis === 'z' ? nx * sy + nb * cy : nx * sy * ct + nb * st;
      if (facing <= 0) continue;
      const colour = axis === 'z' ? mix(tone('front'), tone('side'), nx * nx) : mix(tone('side'), tone('top'), max(0, nb));
      polygon([place(a[0], a[1], 0), place(b[0], b[1], 0), place(b[0], b[1], depth), place(a[0], a[1], depth)], css(colour), true);
    }
    const end = axis === 'z' || cy > 0 ? depth : 0;
    polygon(shape.map(([a, b]) => place(a, b, end)), css(tone(axis === 'z' ? 'top' : 'front')));
    ctx.strokeStyle = css(tone('edge'), 0.8);
    ctx.lineWidth = ratio * 0.9;
    ctx.stroke();
  }

  /** Draws flat things on a surface. Inside, 100 units are one block and (0, 0) is the top left corner. */
  function flat(origin: readonly number[], across: readonly number[], down: readonly number[], paint: () => void) {
    const [ox, oy] = project(origin[0], origin[1], origin[2]);
    const [ax, ay] = project(origin[0] + across[0], origin[1] + across[1], origin[2] + across[2]);
    const [dx, dy] = project(origin[0] + down[0], origin[1] + down[1], origin[2] + down[2]);
    ctx.save();
    ctx.setTransform((ax - ox) / 100, (ay - oy) / 100, (dx - ox) / 100, (dy - oy) / 100, ox, oy);
    paint();
    ctx.restore();
  }
  /** The wall of a block that faces the viewer, seen from the outside and never mirrored. */
  function wall(side: 'x' | 'y', x: number, y: number, z: number, w: number, d: number, h: number, paint: () => void) {
    const facing = side === 'y' ? cy : sy;
    if (abs(facing) < 0.12) return;
    if (side === 'y') {
      const right = sign(cy);
      flat([x - (right * w) / 2, y + (sign(cy) * d) / 2, z + h], [right, 0, 0], [0, 0, -1], paint);
    } else {
      const right = -sign(sy);
      flat([x + (sign(sy) * w) / 2, y - (right * d) / 2, z + h], [0, right, 0], [0, 0, -1], paint);
    }
  }
  const bar = (x: number, y: number, w: number, h: number, r = h / 2) => {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.fill();
  };
  const dot = (x: number, y: number, r: number) => {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 2 * PI);
    ctx.fill();
  };
  const ink = (shade: Shade, alpha = 1) => {
    ctx.fillStyle = css(tone(shade), alpha);
  };

  function shadow(shape: Point[], x: number, y: number) {
    for (const grow of [1.05, 1.11, 1.17, 1.23, 1.29]) {
      polygon(shape.map(([a, b]) => project(x + a * grow, y + b * grow, 0)), css(look.shadow, look.depth * (1 - haze)));
    }
  }

  const DRAW: Record<PartId, (x: number, y: number) => void> = {
    website(x, y) {
      shadow(SHAPES.windowFoot, x, y);
      solid(SHAPES.windowFoot, 'z', x, y, 0, 0.16);
      solid(SHAPES.window, 'y', x, y - 0.1, 1.2, 0.2);
      wall('y', x, y, 0.3, 2.5, 0.2, 1.8, () => {
        // The home page in small: header, headline, button and the sphere.
        ctx.save();
        ctx.translate(18, 16);
        ctx.scale(0.62, 0.62);
        ink('detail');
        ctx.fill(logo);
        ctx.restore();
        ink('faint');
        bar(112, 22, 24, 7);
        bar(144, 22, 24, 7);
        ink('detail');
        bar(196, 17, 36, 16, 5);
        ink('detail', 0.92);
        bar(20, 66, 96, 15, 4);
        bar(20, 89, 68, 15, 4);
        ink('faint');
        bar(20, 117, 84, 6);
        bar(20, 129, 72, 6);
        ink('detail');
        bar(20, 147, 52, 17, 5);
        for (let i = 0; i < 90; i++) {
          const up = 1 - (2 * (i + 0.5)) / 90, ring = Math.sqrt(1 - up * up), spin = i * 2.39996 + time * 0.25;
          const front = ring * cos(spin);
          ink('detail', 0.35 + 0.6 * clamp((front + 1) / 2));
          dot(180 + 45 * ring * sin(spin), 107 + 45 * up, 1.5 + 1.2 * clamp(front));
        }
      });
    },

    api(x, y) {
      shadow(SHAPES.apiFoot, x, y);
      solid(SHAPES.apiFoot, 'z', x, y, 0, 0.16);
      for (let i = 0; i < 3; i++) {
        const z = 0.16 + i * 0.53;
        solid(SHAPES.unit, 'z', x, y, z, 0.44);
        const busy = during(time, 2 + i * 0.12, 2.2 + i * 0.12) - during(time, 2.6, 2.9);
        for (const side of ['x', 'y'] as const) {
          wall(side, x, y, z, 1.55, 1.55, 0.44, () => {
            ink('detail');
            dot(34, 22, 5 + 2 * busy);
            ink('detail', 0.45);
            dot(50, 22, 5);
            ink('faint');
            for (let k = 0; k < 5; k++) bar(76 + k * 11, 12, 5, 20, 2.5);
          });
        }
      }
    },

    queue(x, y) {
      shadow(SHAPES.queueFoot, x, y);
      solid(SHAPES.queueFoot, 'z', x, y, 0, 0.16);
      // Everyone moves up one place when a scan joins at the back.
      const step = during(time, 4.2, 5.3);
      const line = Array.from({ length: 6 }, (_, i) => ({ y: 1.55 - (i + step) * 0.5, size: i === 0 ? step : i === 5 ? 1 - step : 1 }));
      for (const ticket of line.sort((a, b) => (a.y - b.y) * cy)) {
        if (ticket.size < 0.04) continue;
        solid(SHAPES.ticket, 'y', x, y + ticket.y - 0.06, 0.16 + 0.49 * ticket.size, 0.12, ticket.size);
        if (ticket.size === 1) {
          wall('y', x, y + ticket.y, 0.16, 0.95, 0.12, 0.98, () => {
            ink('detail');
            bar(18, 20, 26, 26, 6);
            ink('faint');
            bar(18, 60, 58, 7);
            bar(18, 74, 40, 7);
          });
        }
      }
    },

    worker(x, y) {
      shadow(SHAPES.workerFoot, x, y);
      solid(SHAPES.workerFoot, 'z', x, y, 0, 0.16);
      const sweep = during(time, 7.3, 8.6) - during(time, 8.7, 10.1);
      const gate = x - 0.95 + 1.9 * sweep;
      const active = during(time, 7.1, 7.4) - during(time, 10, 10.3);
      const posts = [-0.8, 0.8].sort((a, b) => (a - b) * cy);
      const file = time > 7.2 ? 1 - during(time, 10.2, 10.7) : 0;
      solid(SHAPES.post, 'z', gate, y + posts[0], 0.16, 1.2);
      if (file > 0.02) cargo('file', x, y, file);
      if (active > 0.01) {
        const beam = mix(tone('detail'), [168, 191, 255], glow);
        const curtain = [project(gate, y - 0.72, 0.16), project(gate, y + 0.72, 0.16), project(gate, y + 0.72, 1.36), project(gate, y - 0.72, 1.36)];
        const light = ctx.createLinearGradient(curtain[0][0], curtain[0][1], curtain[3][0], curtain[3][1]);
        light.addColorStop(0, css(beam, 0.5 * active));
        light.addColorStop(1, css(beam, 0.08 * active));
        ctx.beginPath();
        curtain.forEach(([a, b], i) => (i ? ctx.lineTo(a, b) : ctx.moveTo(a, b)));
        ctx.fillStyle = light;
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(...curtain[0]);
        ctx.lineTo(...curtain[1]);
        ctx.strokeStyle = css(tone('detail'), active);
        ctx.lineWidth = 2 * ratio;
        ctx.stroke();
      }
      solid(SHAPES.post, 'z', gate, y + posts[1], 0.16, 1.2);
      solid(SHAPES.beam, 'z', gate, y, 1.36, 0.24);
    },

    models(x, y) {
      shadow(SHAPES.modelFoot, x, y);
      solid(SHAPES.modelFoot, 'z', x, y, 0, 0.16);
      const thinking = during(time, 8.6, 8.8) - during(time, 9.2, 9.5);
      for (let i = 0; i < 3; i++) {
        const z = 0.42 + i * 0.56;
        for (const [a, b] of [[-0.7, -0.7], [0.7, -0.7], [-0.7, 0.7], [0.7, 0.7]]) {
          solid(SHAPES.leg, 'z', x + a, y + b, z - 0.4 + (i ? 0 : 0.14), i ? 0.4 : 0.26);
        }
        solid(SHAPES.plate, 'z', x, y, z, 0.16);
        flat([x - 0.9, y - 0.9, z + 0.16], [1, 0, 0], [0, 1, 0], () => {
          for (let a = 0; a < 8; a++) {
            for (let b = 0; b < 8; b++) {
              const wave = sin(a * 1.7 + i * 2 + b * 2.3) * cos(b * 1.1 - a * 0.6 + i);
              ink('detail', 0.35 + 0.65 * clamp(wave + thinking));
              dot(27 + a * 18, 27 + b * 18, 2.2 + 3 * clamp(wave) + 2 * thinking * clamp(sin(a + b - time * 9)));
            }
          }
        });
      }
    },

    database(x, y) {
      shadow(SHAPES.dataFoot, x, y);
      solid(SHAPES.dataFoot, 'z', x, y, 0, 0.16);
      const saving = during(time, 12.2, 12.4) - during(time, 12.8, 13.2);
      for (let i = 0; i < 3; i++) {
        const z = 0.18 + i * 0.56;
        solid(SHAPES.disc, 'z', x, y, z, 0.48);
        for (let k = -2; k <= 2; k++) {
          const angle = Math.atan2(cy, sy) + k * 0.2 + 0.25;
          const [a, b] = project(x + 0.98 * cos(angle), y + 0.98 * sin(angle), z + 0.24);
          ink(k ? 'faint' : 'detail');
          ctx.beginPath();
          ctx.ellipse(a, b, 0.045 * cam.scale * ratio * cos(k * 0.2 + 0.25), 0.055 * cam.scale * ratio, 0, 0, 2 * PI);
          ctx.fill();
        }
      }
      ctx.beginPath();
      circle(0.62 + 0.16 * saving).forEach(([a, b], i) => {
        const [px, py] = project(x + a, y + b, 1.78);
        if (i) ctx.lineTo(px, py);
        else ctx.moveTo(px, py);
      });
      ctx.closePath();
      ctx.strokeStyle = css(tone('detail'), 0.5 + 0.5 * saving);
      ctx.lineWidth = (1.4 + saving) * ratio;
      ctx.stroke();
    },
  };

  /** The thing that travels: the uploaded file, a question to the models, or the finished report. */
  function cargo(kind: Cargo, x: number, y: number, size: number) {
    const before = glow;
    if (kind === 'signal') {
      glow = 1;
      solid(SHAPES.signal, 'z', x, y, 0.12, 0.14, size);
    } else {
      glow = kind === 'file' ? 1 : before;
      solid(SHAPES.file, 'z', x, y, 0.17, 0.13, size);
      flat([x - 0.31 * size, y - 0.39 * size, 0.3], [size, 0, 0], [0, size, 0], () => {
        ink('detail');
        bar(12, 14, 22, 7);
        ink('detail', kind === 'file' ? 0.75 : 0.45);
        for (let i = 0; i < 3; i++) bar(12, 32 + i * 13, [38, 30, 36][i], 5.5);
      });
    }
    glow = before;
  }

  /** The box on screen that holds the given parts, for a camera with a scale of 1. */
  function reach(ids: readonly PartId[], yaw: number, tilt: number) {
    const box = [Infinity, Infinity, -Infinity, -Infinity];
    for (const id of ids) {
      const { at, size, height } = PLACES[id];
      for (const a of [-0.5, 0.5]) for (const b of [-0.5, 0.5]) for (const z of [0, height]) {
        const x = at[0] + a * size[0] - 1, y = at[1] + b * size[1] - 2;
        const px = x * cos(yaw) - y * sin(yaw);
        const py = (x * sin(yaw) + y * cos(yaw)) * sin(tilt) - (z - 0.6) * cos(tilt);
        box[0] = min(box[0], px); box[1] = min(box[1], py); box[2] = max(box[2], px); box[3] = max(box[3], py);
      }
    }
    return box;
  }

  /** Where the camera wants to be. */
  function aim(width: number, height: number) {
    // On a narrow screen the map is seen from another corner, so it runs from top to bottom.
    const narrow = window.innerWidth < 640;
    base = narrow ? (3 * PI) / 4 : PI / 4;
    const tilt = narrow ? 0.76 : 0.58;
    if (selected) {
      const { at, height: tall } = PLACES[selected];
      const room = width - aside();
      return { x: at[0], y: at[1], z: tall / 2, yaw: base + turned, tilt: 0.58 + leaned, scale: min(room / 4.6, height / 4.3), left: room / 2, top: height / 2 };
    }
    const [x0, y0, x1, y1] = reach(ROUTE, base, tilt);
    const above = 52, below = narrow ? 112 : 118;
    const scale = min((width - 24) / (x1 - x0), (height - above - below) / (y1 - y0));
    return {
      x: 1, y: 2, z: 0.6, yaw: base + turned, tilt: tilt + leaned, scale,
      left: width / 2 - (scale * (x0 + x1)) / 2,
      top: above + (height - above - below) / 2 - (scale * (y0 + y1)) / 2,
    };
  }

  return {
    frame(dt, dark) {
      const width = canvas.clientWidth, height = canvas.clientHeight;
      if (!width || !height) return;
      ratio = min(2, window.devicePixelRatio || 1);
      if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
      }
      look = LOOK[dark ? 'dark' : 'light'];
      const snap = calm.matches || !started;
      started = true;
      time = calm.matches ? STILL : (time + dt) % LOOP;

      const goal = aim(width, height);
      const follow = snap ? 1 : 1 - Math.exp(-dt * 5.5);
      for (const key of Object.keys(goal) as (keyof typeof goal)[]) cam[key] += (goal[key] - cam[key]) * follow;
      cy = cos(cam.yaw); sy = sin(cam.yaw); ct = cos(cam.tilt); st = sin(cam.tilt);
      const quick = snap ? 1 : 1 - Math.exp(-dt * 9);
      for (const id of ROUTE) {
        lit[id] += ((id === selected ? 1 : id === pointed ? 1 : 0) - lit[id]) * quick;
        fog[id] += ((selected && id !== selected ? 0.72 : 0) - fog[id]) * quick;
      }
      const away = max(...ROUTE.map((id) => fog[id]));

      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';

      const speck = max(1, cam.scale * 0.017) * ratio;
      for (const [x, y, strength] of GROUND) {
        const [px, py] = project(x, y, 0);
        ctx.fillStyle = css(look.dot, look.dots * strength);
        ctx.beginPath();
        ctx.ellipse(px, py, speck, speck * st * 1.3, 0, 0, 2 * PI);
        ctx.fill();
      }
      ctx.strokeStyle = css(mix(look.path, look.ground, away * 0.6));
      ctx.lineWidth = 0.3 * cam.scale * ratio * 0.8;
      for (const [from, to] of PATHS) {
        ctx.beginPath();
        ctx.moveTo(...project(...from, 0));
        ctx.lineTo(...project(...to, 0));
        ctx.stroke();
      }

      // Things further away are drawn first.
      const queue = ROUTE.map((id) => ({ near: nearness(...PLACES[id].at), paint: () => {
        glow = lit[id];
        haze = fog[id];
        DRAW[id](...PLACES[id].at);
      } }));
      for (const { from, to, start, end, cargo: kind, stays } of TRIPS) {
        if (time < start || time > end) continue;
        const part = during(time, start, end);
        const x = from[0] + (to[0] - from[0]) * part, y = from[1] + (to[1] - from[1]) * part;
        const size = min(clamp(part * 7), stays ? 1 : clamp((1 - part) * 7));
        if (size > 0.03) queue.push({ near: nearness(x, y) + (stays ? 0.01 : 0), paint: () => {
          glow = 0;
          haze = away * 0.7;
          cargo(kind, x, y, size);
        } });
      }
      queue.sort((a, b) => a.near - b.near).forEach(({ paint }) => paint());

      onPlace(Object.fromEntries(ROUTE.map((id) => {
        const { at, size, height: tall } = PLACES[id];
        const xs: number[] = [], ys: number[] = [];
        for (const a of [-0.5, 0.5]) for (const b of [-0.5, 0.5]) for (const z of [0, tall]) {
          const [px, py] = project(at[0] + a * size[0], at[1] + b * size[1], z);
          xs.push(px / ratio); ys.push(py / ratio);
        }
        const x = min(...xs), y = min(...ys);
        return [id, { x, y, width: max(...xs) - x, height: max(...ys) - y }];
      })) as Record<PartId, Spot>);
    },
    select(id) {
      selected = id;
    },
    point(id) {
      pointed = id;
    },
    turn(dx, dy) {
      turned -= dx * 0.008;
      leaned = clamp(leaned + dy * 0.004, -0.26, 0.5);
    },
    release() {
      turned = 0;
      leaned = 0;
      // Take the short way back after a few turns.
      cam.yaw -= Math.round((cam.yaw - base) / (2 * PI)) * 2 * PI;
    },
    dispose() {},
  };
}
