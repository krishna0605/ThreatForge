import { expect, signedIn, test } from './backend';

test.use(signedIn);

test('scans a file, shows the result and marks it as reviewed', async ({ page }) => {
  await page.goto('/scans/new');
  await page.getByLabel('Files to scan').setInputFiles({ name: 'setup.exe', mimeType: 'application/octet-stream', buffer: Buffer.from('a harmless test file') });
  await expect(page.getByRole('list', { name: 'Chosen files' })).toContainText('setup.exe');
  await page.getByRole('button', { name: 'Start scan' }).click();

  await expect(page).toHaveURL(/\/scans\/scan-new/);
  await expect(page.getByText('The result appears here by itself.')).toBeVisible();
  await expect(page.getByRole('listitem').filter({ hasText: 'File details' })).toBeVisible();
  await expect(page.getByRole('listitem').filter({ hasText: 'Running' }).first()).toBeVisible();
  await expect(page.getByRole('region', { name: 'Result' })).toContainText('Suspicious', { timeout: 10_000 });

  await page.getByRole('tab', { name: 'Malware model' }).click();
  await expect(page.getByRole('tabpanel', { name: 'Malware model' })).toBeVisible();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tab', { selected: true })).toBeFocused();

  await page.getByRole('button', { name: 'Mark as reviewed' }).click();
  const dialog = page.getByRole('dialog', { name: 'Mark as reviewed' });
  await dialog.getByLabel('Note').fill('Our own installer.');
  await dialog.getByRole('button', { name: 'Mark as reviewed' }).click();
  await expect(page.getByText('Our own installer.')).toBeVisible();
  await expect(page.getByText(/^Reviewed on/)).toBeVisible();
});

test('says when a file cannot be scanned', async ({ page }) => {
  await page.goto('/scans/new');
  await page.getByLabel('Files to scan').setInputFiles({ name: 'settings.xyz', mimeType: '', buffer: Buffer.from('unknown') });
  await expect(page.getByRole('list', { name: 'Chosen files' })).toContainText('cannot be scanned');
  await expect(page.getByRole('button', { name: 'Start scan' })).toBeDisabled();
});

test('finds, filters and deletes scans', async ({ page }) => {
  await page.goto('/scans');
  const list = page.getByRole('region', { name: 'Scans' });
  await expect(list.getByRole('link', { name: 'report.docx' })).toBeVisible();

  await page.getByLabel('Search by file name or SHA-256').fill('hidden');
  await expect(list.getByRole('link', { name: 'report.docx' })).toBeHidden();
  await expect(page).toHaveURL(/q=hidden/);

  await list.getByRole('checkbox', { name: 'Choose hidden_data.png' }).check();
  await page.getByRole('button', { name: 'Delete', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: /^Delete/ }).click();
  await expect(page.getByText('1 scan deleted')).toBeVisible();
  await expect(list.getByRole('link', { name: 'hidden_data.png' })).toBeHidden();
});

test('opens a report, saves it as a PDF and shares it', async ({ page, backend, browser }) => {
  const { id } = backend.scan('packed_program.exe');
  await page.goto(`/scans/${id}`);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /PDF/ }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);

  await page.goto(`/reports/${id}`);
  await expect(page.getByRole('table', { name: 'How the points add up' })).toContainText('69');
  await expect(page.getByRole('heading', { name: 'packed_program.exe' }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Share' }).click();
  await page.getByRole('button', { name: 'Create a link' }).click();
  const link = await page.getByText(/\/report\/shared-token$/).textContent();

  // Someone without an account opens the link.
  const visitor = await browser.newContext({ storageState: undefined });
  await visitor.route(/\/api\//, (route) => {
    const { status = 200, body } = backend.answer(route.request().method(), route.request().url(), {});
    return route.fulfill({ status, json: body });
  });
  const other = await visitor.newPage();
  await other.goto(link!);
  await expect(other.getByText('packed_program.exe').first()).toBeVisible();
  await expect(other.getByText('Our own installer.')).toBeHidden();
  await visitor.close();

  await page.getByRole('button', { name: 'Turn off' }).click();
  await expect(page.getByText(/\/report\/shared-token$/)).toBeHidden();
});

test('saves, shares and deletes a scan without opening it', async ({ page }) => {
  test.skip((page.viewportSize()?.width ?? 0) < 768, 'A phone has these buttons on the page of the scan.');
  await page.goto('/reports');
  await expect(page.getByRole('list', { name: 'All reports' })).toContainText(/\d+ reports/);
  const row = page.getByRole('region', { name: 'Reports' }).getByRole('listitem').filter({ hasText: 'packed_program.exe' });

  const download = page.waitForEvent('download');
  await row.getByRole('button', { name: /as PDF$/ }).click();
  expect((await download).suggestedFilename()).toMatch(/\.pdf$/);

  await row.getByRole('button', { name: /^Share/ }).click();
  await expect(page.getByRole('dialog', { name: 'Share this report' })).toBeVisible();
  await page.keyboard.press('Escape');

  await row.getByRole('button', { name: /^Delete/ }).click();
  await page.getByRole('dialog').getByRole('button', { name: /^Delete/ }).click();
  await expect(page.getByText('1 scan deleted')).toBeVisible();
  await expect(row).toHaveCount(0);
  await expect(page).toHaveURL('/reports');
});

test('saves a report as data for other programs', async ({ page, backend }) => {
  const { id } = backend.scan('packed_program.exe');
  await page.goto(`/scans/${id}`);
  await page.getByRole('button', { name: 'More actions' }).click();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /JSON/ }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/\.json$/);
  const chunks = [];
  for await (const chunk of await file.createReadStream()) chunks.push(chunk);
  expect(JSON.parse(Buffer.concat(chunks).toString()).scan_id).toBe(id);
});

test('explains a shared link that has ended', async ({ page }) => {
  await page.goto('/report/an-old-link');
  await expect(page.getByRole('heading', { name: 'This link no longer works' })).toBeVisible();
});

test('prints a report without buttons', async ({ page, backend }) => {
  await page.goto(`/reports/${backend.scan('packed_program.exe').id}`);
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible();
  await page.emulateMedia({ media: 'print' });
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible();
  await expect(page.getByRole('button')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeHidden();
});
