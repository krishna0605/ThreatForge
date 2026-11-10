import { expect, test } from './backend';

test('the scan line follows the pointer', async ({ page }) => {
  await page.goto('/vision');
  const word = page.locator('.scan-word');
  await word.scrollIntoViewIfNeeded();
  const box = (await word.boundingBox())!;
  const line = async () => ((await page.locator('.scan-line').boundingBox())!.x - box.x) / box.width;
  await expect.poll(line).toBeCloseTo(0.7, 1);
  // Waits until the page stands still before it moves the pointer.
  await word.hover({ position: { x: box.width * 0.25, y: box.height / 2 } });
  await expect.poll(line).toBeCloseTo(0.25, 1);
  await page.mouse.move(5, 5);
  await expect.poll(line).toBeCloseTo(0.7, 1);
});

test('every link in the footer leads somewhere @once', async ({ page }) => {
  await page.goto('/');
  const footer = page.getByRole('navigation', { name: 'Footer' });
  const links = await footer.getByRole('link').evaluateAll((all) => all.map((link) => link.getAttribute('href')!));
  expect(links).toHaveLength(10);
  for (const link of links.filter((one) => one.startsWith('/'))) {
    const [path, place] = link.split('#');
    const answer = await page.request.get(path);
    expect(answer.status(), link).toBe(200);
    if (place) expect(await answer.text(), link).toContain(`id="${place}"`);
  }
});

test('invites on pages, but not on forms @once', async ({ page }) => {
  await page.goto('/about');
  const footer = page.getByRole('contentinfo');
  await expect(footer.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup');
  await page.goto('/login');
  await expect(footer.getByRole('link', { name: 'API reference' })).toBeVisible();
  await expect(footer.getByRole('link', { name: 'Create an account' })).toHaveCount(0);
});
