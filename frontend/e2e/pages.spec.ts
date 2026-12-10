import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { expect, signedIn, test, type Backend } from './backend';

type Address = string | ((backend: Backend) => string);
const PUBLIC: Record<string, Address> = {
  Home: '/',
  Vision: '/vision',
  About: '/about',
  Documentation: '/documentation',
  'Log in': '/login',
  'Create an account': '/signup',
  'Forgot password': '/forgot-password',
  'Reset password': '/reset-password',
  'A shared report': '/report/shared-token',
  'A page that does not exist': '/nothing-here',
};
const WORKSPACE: Record<string, Address> = {
  Dashboard: '/dashboard',
  Scans: '/scans',
  'New scan': '/scans/new',
  'A program': (backend) => `/scans/${backend.scan('packed_program.exe').id}`,
  'A network recording': (backend) => `/scans/${backend.scan('network_scan.pcap').id}#network`,
  'A picture': (backend) => `/scans/${backend.scan('hidden_data.png').id}#hidden_data`,
  'An incomplete scan': (backend) => `/scans/${backend.scan('new_format.pcapng').id}`,
  'A missing scan': '/scans/nothing',
  'A missing report': '/reports/nothing',
  'A missing rule': '/rules/nothing',
  Reports: '/reports',
  'A report': (backend) => `/reports/${backend.scan('packed_program.exe').id}`,
  Rules: '/rules',
  'New rule': '/rules/new',
  'A built-in rule': (backend) => `/rules/${backend.rules[0].id}`,
  'Your findings': '/threats/feed',
  'Known attacks': '/threats/feed?show=attacks',
  'Threat map': '/threats/map',
  Research: '/research',
  Results: '/research/results',
  Datasets: '/research/datasets',
  Experiments: '/research/experiments',
  Mistakes: '/research/error-analysis',
  Explanations: '/research/explainability',
  Profile: '/settings',
  Security: '/settings/security',
  Notifications: '/settings/notifications',
  'API keys': '/settings/api-keys',
  Activity: '/settings/activity',
};
const WIDTHS = [320, 375, 768, 1280, 1680];

async function settled(page: Page) {
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
  await expect(page.locator('.waiting')).toHaveCount(0);
}

const overflow = (page: Page) =>
  page.evaluate(() => {
    const { scrollWidth, clientWidth } = document.documentElement;
    return scrollWidth - clientWidth;
  });

function check(pages: Record<string, Address>) {
  for (const [name, address] of Object.entries(pages)) {
    const open = async (page: Page, backend: Backend) => {
      await page.goto(typeof address === 'string' ? address : address(backend));
      await settled(page);
    };

    test(`${name} opens`, async ({ page, backend }) => {
      await open(page, backend);
      expect(await overflow(page), 'pixels wider than the screen').toBeLessThanOrEqual(0);
      const unused = () => page.evaluate(() => Object.entries(window.early ?? {}).flatMap(([path, answer]) => (answer ? path : [])));
      await expect.poll(unused, 'data that was asked for early and never used').toEqual([]);
    });

    test(`${name} is accessible in both themes and fits every width @once`, async ({ page, backend }) => {
      for (const colorScheme of ['light', 'dark'] as const) {
        await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' });
        await open(page, backend);
        const { violations } = await new AxeBuilder({ page })
          // The large word at the end of the home page is decoration.
          .exclude('.word-dots')
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
          .analyze();
        expect.soft(violations.map(({ id, nodes }) => `${colorScheme} ${id}: ${nodes.map(({ html }) => html.slice(0, 160)).join(' | ')}`)).toEqual([]);
      }
      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        expect.soft(await overflow(page), `pixels too wide at ${width}`).toBeLessThanOrEqual(0);
      }
    });
  }
}

test.describe('public', () => check(PUBLIC));
test.describe('workspace', () => {
  test.use(signedIn);
  check(WORKSPACE);
});
