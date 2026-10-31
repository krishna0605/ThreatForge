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
    await page.getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL(/\/(login)?$/);
    await page.goto('/scans');
    await expect(page).toHaveURL(/\/login\?next=%2Fscans/);
  });
});
