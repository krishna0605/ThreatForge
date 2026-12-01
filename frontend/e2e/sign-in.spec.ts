import { CODE, expect, PASSWORD, PERSON, signedIn, test } from './backend';
import type { Page } from '@playwright/test';

async function logIn(page: Page, password = PASSWORD) {
  await page.getByLabel('Email').fill(PERSON.email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('main').getByRole('button', { name: 'Log in' }).click();
}

test('signs in and opens the page the person wanted', async ({ page }) => {
  await page.goto('/rules');
  await expect(page).toHaveURL(/\/login\?next=%2Frules/);
  await logIn(page);
  await expect(page).toHaveURL('/rules');
  await expect(page.getByRole('heading', { name: 'Rules', level: 1 })).toBeVisible();
});

test('never sends the form before the code of the page has loaded', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, javaScriptEnabled: false });
  const page = await context.newPage();
  for (const address of ['/login', '/signup', '/forgot-password']) {
    await page.goto(address);
    await expect(page.locator('main form button[type=submit]')).toBeDisabled();
  }
  await context.close();
});

test('explains a wrong password and keeps the email', async ({ page }) => {
  await page.goto('/login');
  await logIn(page, 'something else');
  await expect(page.getByText('That email and password do not match.')).toBeVisible();
  await expect(page.getByLabel('Email')).toHaveValue(PERSON.email);
});

test('asks for the second step', async ({ page, backend }) => {
  backend.secondStep = true;
  await page.goto('/login');
  await logIn(page);
  await page.getByLabel('Two-factor code').fill('000000');
  await page.getByRole('button', { name: 'Confirm code' }).click();
  await expect(page.getByText('That code is not right')).toBeVisible();
  await page.getByLabel('Two-factor code').fill(CODE);
  await page.getByRole('button', { name: 'Confirm code' }).click();
  await expect(page).toHaveURL('/dashboard');
});

test('offers Google first and says when that was cancelled', async ({ page }) => {
  await page.goto('/login');
  const form = page.getByRole('main').locator('form');
  await expect(form.getByRole('button').first()).toHaveText('Continue with Google');
  await page.goto('/auth/callback?error=access_denied&error_description=The+user+denied+access');
  await expect(page).toHaveURL('/login');
  await expect(page.getByText('You cancelled the sign-in with Google.')).toBeVisible();
  await page.reload();
  await expect(page.getByText('You cancelled the sign-in with Google.')).toBeHidden();
});

test('sets a new password with a link that still works', async ({ page }) => {
  for (const [token, message] of [['old', 'This link has expired'], ['fresh', 'Your new password is saved.']]) {
    await page.goto('/login');
    await page.goto(`/reset-password#access_token=${token}&type=recovery`);
    await page.getByLabel('New password', { exact: true }).fill('a better password');
    await page.getByRole('main').getByRole('button', { name: 'Save password' }).click();
    await expect(page.getByText(message).first()).toBeVisible();
  }
});

test('asks for the data of a page once, before its code has loaded', async ({ page }) => {
  const asked: string[] = [];
  page.on('request', (request) => request.url().includes('/api/proxy/') && asked.push(request.url().split('/api/proxy')[1]));
  await page.goto('/login');
  await logIn(page);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page).toHaveURL('/dashboard');
  await expect(page.getByRole('region', { name: 'Recent scans' }).getByRole('link').first()).toBeVisible();
  for (const start of ['/dashboard/overview', '/scans?per_page=5', '/security/preferences']) {
    expect(asked.filter((url) => url.startsWith(start))).toHaveLength(1);
  }
});

test('says when the server does not answer', async ({ page, backend }) => {
  backend.broken = 502;
  await page.goto('/login');
  await logIn(page);
  await expect(page.getByText('The server did not answer.')).toBeVisible();
});

test.describe('signed in', () => {
  test.use(signedIn);

  test('signs out', async ({ page }) => {
    await page.goto('/dashboard');
    await page.getByRole('button', { name: `AR, account of ${PERSON.display_name}` }).click();
    await page.getByRole('banner').getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL(/\/(login)?$/);
    await page.goto('/scans');
    await expect(page).toHaveURL(/\/login\?next=%2Fscans/);
  });
});
