import { expect, signedIn, test } from './backend';

test.use(signedIn);

test('writes, tries, saves and deletes a rule', async ({ page }) => {
  await page.goto('/rules');
  await page.getByRole('link', { name: 'New rule' }).first().click();
  await expect(page).toHaveURL('/rules/new');
  await expect(page.getByText('This rule works')).toBeVisible();

  const text = page.getByRole('textbox', { name: 'Rule text' });
  await text.click();
  await page.keyboard.press('ControlOrMeta+End');
  await page.keyboard.type('// $missing');
  await expect(page.getByText('undefined string "$missing"').first()).toBeVisible();
  for (let i = 0; i < '// $missing'.length; i += 1) await page.keyboard.press('Backspace');
  await expect(page.getByText('This rule works')).toBeVisible();

  await page.getByLabel('Text to try the rule on').fill('the macro runs');
  await page.getByRole('button', { name: 'Try the rule' }).click();
  await expect(page.getByRole('region', { name: 'Try it' }).getByRole('status')).toContainText('my_first_rule matches in 1 place');

  await page.getByLabel('Name', { exact: true }).fill('Macro words');
  await page.getByRole('button', { name: /^Save/ }).click();
  await expect(page.getByText('Rule saved. New scans use it.')).toBeVisible();
  await expect(page).toHaveURL('/rules/rule-new');

  await page.getByRole('button', { name: 'Delete rule' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Delete rule' }).click();
  await expect(page).toHaveURL('/rules');
  await expect(page.getByText('Macro words')).toBeHidden();
});

test('shows a built-in rule without letting it change', async ({ page }) => {
  await page.goto('/rules');
  await page.getByRole('link', { name: 'Upx detector' }).click();
  await expect(page.getByText('Built in and used in every scan.')).toBeVisible();
  await expect(page.getByRole('button', { name: /^Save/ })).toBeHidden();
  await page.getByRole('link', { name: 'Make a copy' }).click();
  await expect(page).toHaveURL(/\/rules\/new/);
  await expect(page.getByRole('button', { name: /^Save/ })).toBeVisible();
});
