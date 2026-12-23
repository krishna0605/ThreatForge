import { expect, test } from './backend';

test('the icons move past without a gap, and stop under the pointer', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  const lists = page.locator('.belt ul');
  const left = async () => (await lists.first().boundingBox())!.x;
  await page.getByRole('heading', { name: 'Built with' }).scrollIntoViewIfNeeded();
  await page.mouse.move(5, 5);

  const [first, second] = [(await lists.first().boundingBox())!, await lists.last().evaluate((list) => (list as HTMLElement).offsetWidth)];
  expect(Math.round(first.width)).toBe(second);
  expect(first.width).toBeGreaterThan((await page.locator('.belt').boundingBox())!.width);

  const start = await left();
  await expect.poll(left).toBeLessThan(start - 5);

  await page.locator('.belt').hover();
  const stopped = await left();
  await page.waitForTimeout(400);
  expect(await left()).toBeCloseTo(stopped, 1);
  await page.mouse.move(5, 5);
  await expect.poll(left).toBeLessThan(stopped - 5);
});

test('without motion every icon is in view @once', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('.belt li:visible')).toHaveCount(12);
  const marks = await (await page.request.get('/tech.svg')).text();
  for (const use of await page.locator('.belt ul:first-child use').all()) {
    expect(marks).toContain(`id="${(await use.getAttribute('href'))!.split('#')[1]}"`);
  }
});

test('the sphere becomes the logo with a click or while it is held', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  const draws = await page.evaluate(() => !!document.createElement('canvas').getContext('webgl'));
  test.skip(!draws, 'This browser has no WebGL, so there is no sphere');
  const sphere = page.getByRole('button', { name: /Particle sphere/ });
  const glow = page.locator('div:has(> canvas) > div').first();
  const sphereShown = async () => Number(await glow.evaluate((element) => element.style.opacity));
  // The animation counts drawn frames. Without a graphics card they come slowly.
  const shows = () => expect.poll(sphereShown, { timeout: 15_000 });
  await shows().toBe(1);

  await sphere.hover();
  await page.mouse.down();
  await shows().toBe(0);
  await page.mouse.up();
  await shows().toBe(1);

  for (const shown of [0, 1]) {
    await sphere.click();
    await shows().toBe(shown);
  }
  await sphere.press('Enter');
  await shows().toBe(0);
});
