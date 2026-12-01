import type { Page } from '@playwright/test';
import { expect, signedIn, test } from './backend';

/** Describes the focused element when a person could not see that it is focused. */
const hiddenFocus = (page: Page) =>
  page.evaluate(() => {
    const element = document.activeElement as HTMLElement | null;
    if (!element || element === document.body) return null;
    const name = `${element.tagName} ${(element.getAttribute('aria-label') ?? element.textContent ?? '').trim().slice(0, 40)}`;
    const box = element.getBoundingClientRect();
    // The visible ring can belong to a parent, for example a row or a search field.
    let ring = false;
    for (let node: HTMLElement | null = element, up = 0; node && up < 3; node = node.parentElement, up += 1) {
      const { outlineStyle, outlineWidth, boxShadow } = getComputedStyle(node);
      if ((outlineStyle !== 'none' && parseFloat(outlineWidth) > 0) || (up === 0 && boxShadow !== 'none')) ring = true;
    }
    if (!ring) return `${name}: no visible focus`;
    if (box.bottom <= 0 || box.top >= innerHeight || !box.width) return `${name}: outside the screen`;
    const onTop = document.elementFromPoint(box.x + box.width / 2, Math.min(box.y + box.height / 2, innerHeight - 1));
    if (onTop?.closest('header') && !element.closest('header')) return `${name}: behind the header`;
    return null;
  });

async function walk(page: Page, address: string, steps = 45) {
  // Without this the page glides to a far element, and is still on its way when we look.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto(address);
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
  await expect(page.locator('.waiting')).toHaveCount(0);
  const problems = new Set<string>();
  for (let step = 0; step < steps; step += 1) {
    await page.keyboard.press('Tab');
    const problem = await hiddenFocus(page);
    if (problem) problems.add(problem);
  }
  expect.soft([...problems], address).toEqual([]);
}

test.describe('public @once', () => {
  for (const address of ['/', '/documentation', '/login', '/signup']) {
    test(`${address} works with the keyboard`, ({ page }) => walk(page, address));
  }
});

test.describe('workspace @once', () => {
  test.use(signedIn);

  for (const address of ['/dashboard', '/scans', '/scans/new', '/rules', '/threats/feed', '/threats/map', '/research', '/settings', '/settings/security', '/settings/api-keys']) {
    test(`${address} works with the keyboard`, ({ page }) => walk(page, address));
  }

  test('a scan works with the keyboard', ({ page, backend }) => walk(page, `/scans/${backend.scan('packed_program.exe').id}`));

  test('skips the menu', async ({ page }) => {
    await page.goto('/scans');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.locator('#content')).toBeFocused();
  });

  test('opens and closes a menu', async ({ page }) => {
    await page.goto('/dashboard');
    const button = page.getByRole('button', { name: /account of/ });
    await button.focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('banner').getByRole('link', { name: 'Threat map' })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(button).toBeFocused();
    await expect(button).toHaveAttribute('aria-expanded', 'false');
  });

  test('finds a page with the search', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page.keyboard.press('Control+k');
    await page.keyboard.type('api keys');
    await expect(page.getByRole('option', { name: /API keys/ })).toBeVisible();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL('/settings/api-keys');
  });

  test('opens the right page when Enter follows at once', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page.keyboard.press('Control+k');
    await expect(page.getByRole('option', { name: /report\.docx/ })).toBeVisible();
    await page.keyboard.type('api keys');
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL('/settings/api-keys');
  });

  test('returns to the button after a dialog', async ({ page }) => {
    await page.goto('/settings/api-keys');
    const button = page.getByRole('button', { name: 'New key' }).first();
    await button.focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toBeHidden();
    await expect(button).toBeFocused();
  });
});
