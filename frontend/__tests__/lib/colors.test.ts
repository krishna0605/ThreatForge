/** Text has to stay readable in both themes. Browser tools cannot measure it on see-through panels. */
import { readFileSync } from 'node:fs';
import path from 'node:path';

const read = (file: string) => readFileSync(path.join(__dirname, '../../src', file), 'utf8');
const styles = read('styles/design.css') + read('app/(work)/work.css');

type Color = [number, number, number, number];
function parse(value: string): Color {
  if (value.startsWith('#')) {
    const part = (at: number) => parseInt(value.slice(at, at + 2), 16);
    return [part(1), part(3), part(5), 1];
  }
  const [r, g, b, a = 1] = value.match(/[\d.]+/g)!.map(Number);
  return [r, g, b, a];
}
/** In dark mode both kinds of block count equally, so the later one wins, as in a browser. */
function values(selectors: string) {
  const found: Record<string, Color> = {};
  for (const [, , block] of styles.matchAll(new RegExp(`^(${selectors}) \\{([^}]*)\\}`, 'gm'))) {
    for (const [, name, value] of block.matchAll(/--([\w-]+): (#\w{6}|rgb\([^)]*\));/g)) found[name] = parse(value);
  }
  return found;
}
/** What is seen when one color lies on another. */
const over = ([r, g, b, a]: Color, below: Color): Color => {
  const mix = (top: number, under: number) => top * a + under * (1 - a);
  return [mix(r, below[0]), mix(g, below[1]), mix(b, below[2]), 1];
};
const brightness = ([r, g, b]: Color) => {
  const [x, y, z] = [r, g, b].map((part) => (part / 255 <= 0.04045 ? part / 255 / 12.92 : ((part / 255 + 0.055) / 1.055) ** 2.4));
  return 0.2126 * x + 0.7152 * y + 0.0722 * z;
};
const contrast = (one: Color, two: Color) => {
  const [low, high] = [brightness(one), brightness(two)].sort((a, b) => a - b);
  return (high + 0.05) / (low + 0.05);
};

describe.each([
  ['light', values(':root')],
  ['dark', values(':root|\\.dark')],
])('%s theme', (_, color) => {
  // The strongest light anywhere, without and with a panel on it.
  const page = over(color.haze, color.ice);
  const panel = over(color.pane, page);

  it.each(['ink', 'body', 'mute', 'accent', 'good', 'caution', 'danger'])('%s can be read on the page and its panels', (name) => {
    for (const below of [page, panel, color.canvas, color.surface, color.soft]) {
      expect(contrast(color[name], below)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it.each([
    ['good', 'good-soft'], ['caution', 'caution-soft'], ['danger', 'danger-soft'], ['accent', 'tint'], ['red', 'red-soft'], ['violet', 'violet-soft'],
  ])('%s can be read on its own soft color', (name, below) => {
    expect(contrast(color[name], color[below])).toBeGreaterThanOrEqual(4.5);
  });
});

it('keeps white text readable on every blue button', () => {
  const blues = [...styles.matchAll(/linear-gradient\(160deg, (#\w{6}), (#\w{6})\)/g)].flatMap(([, from, to]) => [from, to]);
  expect(blues.length).toBeGreaterThan(0);
  for (const blue of blues) expect(contrast(parse('#ffffff'), parse(blue))).toBeGreaterThanOrEqual(4.5);
});
