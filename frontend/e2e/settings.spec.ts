import { expect, PASSWORD, PERSON, signedIn, test } from './backend';

test.use(signedIn);

test('changes the name everywhere', async ({ page }) => {
  await page.goto('/settings');
  await page.getByLabel('Name', { exact: true }).fill('Asha R.');
  await page.getByRole('button', { name: /^Save/ }).click();
  await expect(page.getByRole('button', { name: 'AR, account of Asha R.' })).toBeVisible();
});

test('changes the password', async ({ page }) => {
  await page.goto('/settings/security');
  await page.getByRole('button', { name: 'Change password' }).click();
  await page.getByLabel('Current password').fill('not this one');
  await page.getByLabel('New password').fill('another password');
  await page.getByRole('button', { name: /password$/ }).last().click();
  await expect(page.getByText('The current password is not right.')).toBeVisible();
  await page.getByLabel('Current password').fill(PASSWORD);
  await page.getByRole('button', { name: /password$/ }).last().click();
  await expect(page.getByText('Password changed. 1 other device signed out.')).toBeVisible();
});

test('can also ask for the code after Google', async ({ page, backend }) => {
  await page.goto('/settings/security');
  await expect(page.getByRole('button', { name: 'Set up' })).toBeVisible();
  await expect(page.getByRole('switch', { name: /Google/ })).toBeHidden();
  backend.secondStep = true;
  await page.reload();
  const choice = page.getByRole('switch', { name: 'Also ask after signing in with Google' });
  await expect(choice).not.toBeChecked();
  await choice.click();
  await expect(page.getByText('Setting saved')).toBeVisible();
  expect(backend.security.google_second_step).toBe(true);
});

test('signs out after a time without use', async ({ page, backend }) => {
  backend.security.session_timeout_enabled = true;
  await page.goto('/scans');
  await expect(page.getByRole('heading', { name: 'Scans', level: 1 })).toBeVisible();
  await page.evaluate(() => {
    localStorage.setItem('last_use', String(Date.now() - 31 * 60_000));
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await expect(page).toHaveURL(/\/login\?idle=1/);
  await expect(page.getByText('You were signed out because nobody used the app for a while.')).toBeVisible();
});

test('creates an API key, shows it once and deletes it', async ({ page }) => {
  await page.goto('/settings/api-keys');
  await page.getByRole('button', { name: 'New key' }).first().click();
  await page.getByLabel('What is it for?').fill('Build server');
  await page.getByRole('button', { name: 'Create key' }).click();
  await expect(page.getByText('tf_test1_only_for_tests')).toBeVisible();
  await page.getByRole('button', { name: 'I saved it' }).click();
  await expect(page.getByText('tf_test1_only_for_tests')).toBeHidden();
  await page.getByRole('button', { name: 'Delete Build server' }).click();
  await page.getByRole('dialog').getByRole('button', { name: /^Delete/ }).click();
  await expect(page.getByText('No API keys yet')).toBeVisible();
});

test('keeps the chosen theme', async ({ page }) => {
  await page.goto('/settings');
  await page.getByRole('group', { name: 'Theme' }).getByRole('button', { name: 'Dark' }).click();
  await expect(page.locator('html')).toHaveClass(/dark/);
  await page.reload();
  await expect(page.locator('html')).toHaveClass(/dark/);
  await expect(page.getByRole('button', { name: `AR, account of ${PERSON.display_name}` })).toBeVisible();
});
