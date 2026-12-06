import { expect, signedIn, test } from './backend';

test.use(signedIn);

test('goes from a finding to its scan', async ({ page }) => {
  await page.goto('/threats/feed');
  await page.getByRole('link', { name: 'Packed code in section .text' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'packed_program.exe' })).toBeVisible();
});

test('searches and filters the findings', async ({ page }) => {
  await page.goto('/threats/feed');
  const findings = page.getByRole('region', { name: 'Serious findings in your files' }).getByRole('listitem');
  await expect(findings.first()).toBeVisible();
  const all = await findings.count();
  await page.getByLabel('Severity').selectOption('high');
  await expect(findings).toHaveCount(1);
  await page.getByLabel('Severity').selectOption('');
  await expect(findings).toHaveCount(all);
  await page.getByRole('searchbox').fill('letter');
  await expect(findings).toHaveCount(1);
  await page.getByRole('searchbox').fill('nothing like this');
  await expect(page.getByText('Nothing matches')).toBeVisible();
  await page.getByRole('link', { name: 'Threat map' }).click();
  await expect(page).toHaveURL('/threats/map');
});

test('searches the known attacks', async ({ page }) => {
  await page.goto('/threats/feed?show=attacks');
  const attacks = page.getByRole('region', { name: 'Known attacks' });
  await expect(attacks.locator('summary')).toHaveCount(8);

  await page.getByRole('searchbox').fill('acronis');
  await expect(attacks.locator('summary')).toHaveCount(2);
  await expect(page).toHaveURL(/q=acronis/);
  await attacks.locator('summary').first().click();
  await expect(attacks.getByText('What to do:').first()).toBeVisible();

  await page.getByText('Used by ransomware').click();
  await expect(page.getByText('Nothing matches')).toBeVisible();
});

test('leads from a place on the map to the file', async ({ page }) => {
  await page.goto('/threats/map');
  await expect(page.getByRole('group', { name: 'Countries' }).getByRole('button', { name: /United States/ })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText('1.1.1.1')).toBeVisible();
  await page.getByRole('link', { name: 'network_scan.pcap' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'network_scan.pcap' })).toBeVisible();
});

test('leads from the scanner models to the experiments and their data', async ({ page }) => {
  await page.goto('/research');
  await expect(page.getByRole('listitem').filter({ hasText: 'Windows programs' })).toContainText('93.3%');
  await page.getByRole('link', { name: 'Datasets' }).click();
  await expect(page.getByRole('heading', { name: 'EMBER' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Research' }).getByRole('link', { name: 'Overview' }).click();
  await page.getByRole('link', { name: 'How far to trust them' }).click();
  await expect(page.getByRole('heading', { name: 'How far to trust the models' })).toBeInViewport();
});

test('compares the models of one subject', async ({ page }) => {
  await page.goto('/research/results');
  await expect(page.getByRole('row', { name: /LightGBM/ })).toContainText('99.8%');
  await page.getByRole('navigation', { name: 'Subject' }).getByRole('link', { name: 'Malware' }).click();
  await expect(page).toHaveURL(/subject=malware/);
  await expect(page.getByRole('row', { name: /XGBoost/ })).toContainText('EMBER');

  await page.getByRole('navigation', { name: 'Research' }).getByRole('link', { name: 'Mistakes' }).click();
  await page.getByRole('button', { name: 'False alarms' }).click();
  await expect(page.getByText('The model warned about these, but they were harmless.')).toBeVisible();
});
