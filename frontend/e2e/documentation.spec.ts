import type { Page } from '@playwright/test';
import { expect, test } from './backend';

const part = (page: Page, name: string) => page.locator('.map-stage').getByRole('button', { name: new RegExp(`^${name}`) });
const panel = (page: Page) => page.locator('#map-panel');
/** Opens the page and waits until the map is drawn. */
const open = async (page: Page) => {
  await page.goto('/documentation');
  await expect(page.locator('.map-stage canvas')).toHaveClass(/opacity-100/);
};

test('a part opens, keeps the chosen view and closes again', async ({ page }) => {
  await open(page);
  await part(page, 'Worker').click();
  await expect(panel(page).getByRole('heading', { name: 'Worker' })).toBeVisible();
  await panel(page).getByRole('button', { name: 'Security' }).click();
  await expect(panel(page).getByText('Never runs a file')).toBeVisible();
  await panel(page).getByRole('button', { name: 'Models' }).click();
  await expect(panel(page).getByText('Own access key')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel(page)).toBeHidden();
  await expect(part(page, 'Models')).toBeFocused();
});

test('turning the map opens nothing, and it turns back', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await open(page);
  const spot = part(page, 'Website');
  const left = async () => (await spot.boundingBox())!.x;
  const { x, y, width, height } = (await spot.boundingBox())!;
  await page.mouse.move(x + width / 2, y + height / 2);
  await page.mouse.down();
  await page.mouse.move(x + width / 2 + 180, y + height / 2, { steps: 6 });
  await expect.poll(async () => Math.abs((await left()) - x)).toBeGreaterThan(10);
  await page.mouse.up();
  await expect.poll(async () => Math.abs((await left()) - x), { timeout: 8000 }).toBeLessThan(4);
  await expect(panel(page)).toBeHidden();
});

test('search leads to a section', async ({ page }) => {
  await open(page);
  await page.getByRole('combobox', { name: 'Search the documentation' }).fill('entropy');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#checks$/);
  await expect(page.locator('#checks')).toBeInViewport();
});

test('old addresses lead to the matching chapter @once', async ({ page, request }) => {
  for (const [old, chapter] of Object.entries({ detection: '#checks', api: '#api', roadmap: '#roadmap', stack: '' })) {
    const answer = await request.get(`/documentation/${old}`, { maxRedirects: 0 });
    expect([answer.status(), answer.headers().location]).toEqual([308, `/documentation${chapter}`]);
  }
  await page.goto('/documentation/detection');
  await expect(page.locator('#checks')).toBeInViewport();
});

test('every link inside the page leads somewhere @once', async ({ page }) => {
  await page.goto('/documentation');
  const lost = await page.evaluate(() =>
    [...document.querySelectorAll<HTMLAnchorElement>('main a[href^="#"]')].filter(({ hash }) => !document.getElementById(hash.slice(1))).map(({ hash }) => hash),
  );
  expect(lost).toEqual([]);
});
