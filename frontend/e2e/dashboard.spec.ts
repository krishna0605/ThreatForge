import { expect, PERSON, signedIn, test } from './backend';

test.use(signedIn);

test('greets the person and leads to the scans that wait for them', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(`Welcome back, ${PERSON.display_name.split(' ')[0]}`);
  await expect(page.getByText(/waiting for your review/)).toBeVisible();
  await page.getByRole('link', { name: 'Review now' }).click();
  await expect(page).toHaveURL('/scans?show=to_review');
});

test('filters the recent scans and opens one by its row', async ({ page, backend }) => {
  await page.goto('/dashboard');
  const recent = page.getByRole('region', { name: 'Recent scans' });
  await recent.getByRole('button', { name: 'Clean' }).click();
  await expect(recent.getByRole('listitem').filter({ hasText: 'Clean' }).first()).toBeVisible();
  await expect(recent.getByText('Suspicious')).toHaveCount(0);
  await recent.getByRole('button', { name: 'All scans' }).click();
  await recent.getByRole('link', { name: 'packed_program.exe' }).click();
  await expect(page).toHaveURL(`/scans/${backend.scan('packed_program.exe').id}`);
});

test('opens the overview on a click, and only then', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { name: 'Workspace overview' })).toBeVisible();
  await expect(page.getByText('Last 7 days')).toHaveCount(0);
  await page.getByText('Workspace overview').click();
  await expect(page.getByRole('heading', { name: 'Last 7 days' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'What raised concern' })).toBeVisible();
});

test('leads to every page from the bar, the account and the shortcuts', async ({ page }) => {
  await page.goto('/dashboard');
  const bar = page.getByRole('navigation', { name: 'Workspace' });
  await expect(bar.getByRole('link')).toHaveText(['Dashboard', 'Scans', 'Rules', 'Reports', 'Settings']);
  for (const [name, address] of [['Threat feed', '/threats/feed'], ['Threat map', '/threats/map'], ['Research', '/research']]) {
    await page.goto('/dashboard');
    await page.getByRole('main').getByRole('link', { name }).click();
    await expect(page).toHaveURL(address);
    await page.getByRole('button', { name: /account of/ }).click();
    await expect(page.getByRole('banner').getByRole('link', { name })).toHaveAttribute('aria-current', 'page');
  }
});

test('loads a page as soon as its link is reached', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('region', { name: 'Recent scans' }).getByRole('link').nth(1)).toBeVisible();
  const asked: string[] = [];
  page.on('request', (request) => asked.push(new URL(request.url()).pathname));
  const rules = page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Rules' });
  const loaded = page.waitForResponse('**/api/proxy/rules');
  await rules.focus();
  await loaded;
  await rules.press('Enter');
  await expect(page.getByRole('heading', { level: 1, name: 'Rules' })).toBeVisible();
  await expect(page.locator('.waiting')).toHaveCount(0);
  expect(asked.filter((path) => path === '/api/proxy/rules')).toHaveLength(1);
});

test('changes between light and dark from the bar', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/scans');
  await page.getByRole('button', { name: 'Switch between light and dark theme' }).click();
  await expect(page.locator('html')).toHaveClass(/dark/);
  await page.reload();
  await expect(page.locator('html')).toHaveClass(/dark/);
});

test('finds a file and shows its result before it is opened', async ({ page }) => {
  await page.goto('/dashboard');
  await expect(page.getByRole('region', { name: 'Recent scans' }).getByRole('link').first()).toBeVisible();
  await page.getByRole('banner').getByRole('button', { name: /search/i }).click();
  await page.getByRole('combobox').fill('packed');
  const file = page.getByRole('option').filter({ hasText: 'packed_program.exe' });
  await expect(file).toContainText(/Suspicious|Malicious/);
  await file.click();
  await expect(page.getByRole('heading', { level: 1 })).toContainText('packed_program.exe');
});
