import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import RulePage, { NewRule } from '@/components/work/RulePage';
import Rules from '@/components/work/Rules';
import * as api from '@/lib/api';
import { readable, ruleName, STARTER, type Rule } from '@/lib/rules';
import { show } from '../show';

const replace = jest.fn();
let address = '';
jest.mock('next/navigation', () => ({
  useRouter: () => ({ replace }),
  usePathname: () => '/rules',
  useSearchParams: () => new URLSearchParams(address),
}));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  apiGet: jest.fn(),
  apiPost: jest.fn(),
  apiPut: jest.fn(),
  apiUpload: jest.fn(),
}));
// The real editor needs a browser that can measure text.
jest.mock('@/components/work/RuleText', () => ({
  __esModule: true,
  default: function Text({ label, value, onChange }: { label: string; value: string; onChange?: (text: string) => void }) {
    return <textarea aria-label={label} value={value} readOnly={!onChange} onChange={(event) => onChange?.(event.target.value)} />;
  },
}));

const apiGet = api.apiGet as jest.Mock;
const apiPost = api.apiPost as jest.Mock;
const apiPut = api.apiPut as jest.Mock;
const apiUpload = api.apiUpload as jest.Mock;

const aRule = (changes: Partial<Rule> = {}): Rule => ({
  id: 'r1', name: 'Needle', category: 'custom', severity: 'high', is_enabled: true, is_builtin: false, created_at: '2026-12-01T10:00:00Z',
  updated_at: null, description: 'Finds a needle', rule_count: 1, rule_content: 'rule needle { condition: true }', ...changes,
});
const works = { valid: true, errors: [], warnings: [], names: ['needle'] };

beforeEach(() => {
  jest.clearAllMocks();
  [apiGet, apiPost, apiPut, apiUpload].forEach((mock) => mock.mockReset());
  apiPost.mockResolvedValue(works);
  sessionStorage.clear();
  address = '';
});

describe('Rules', () => {
  beforeEach(() => apiGet.mockResolvedValue({ rules: [aRule(), aRule({ id: 'r2', name: 'Packers', description: null, is_builtin: true, category: 'packer' })] }));

  it('finds rules by their words and kind', async () => {
    show(<Rules />);
    await userEvent.type(await screen.findByLabelText('Search rules'), 'packed');
    expect(screen.getByText('Packers')).toBeInTheDocument();
    expect(screen.queryByText('Needle')).not.toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText('Show'), 'own');
    await userEvent.click(screen.getByText('Show all rules'));
    expect(screen.getByText('Needle')).toBeInTheDocument();
  });

  it('turns only own rules on and off', async () => {
    apiPut.mockResolvedValue({ rule: aRule({ is_enabled: false }) });
    show(<Rules />);
    await userEvent.click(await screen.findByRole('switch'));
    expect(screen.getAllByRole('switch')).toHaveLength(1);
    await waitFor(() => expect(apiPut).toHaveBeenCalledWith('/rules/r1', { is_enabled: false }));
  });
});

describe('RulePage', () => {
  it('shows a built-in rule without a way to change it', async () => {
    apiGet.mockResolvedValue({ rule: aRule({ is_builtin: true }) });
    show(<RulePage id="r1" />);
    expect(await screen.findByLabelText('Rule text')).toHaveAttribute('readonly');
    expect(screen.getByText('Make a copy').closest('a')).toHaveAttribute('href', '/rules/new?from=r1');
    expect(screen.queryByText('Save changes')).not.toBeInTheDocument();
  });

  it('names the line of a mistake', async () => {
    apiGet.mockResolvedValue({ rule: aRule() });
    apiPost.mockResolvedValue({ valid: false, errors: [{ line: 3, message: 'Undefined string "$b"' }], warnings: [], names: [] });
    show(<RulePage id="r1" />);
    expect(await screen.findByText('Line 3')).toBeInTheDocument();
    expect(screen.getByText('Undefined string "$b"')).toBeInTheDocument();
    expect(screen.queryByText('This rule works')).not.toBeInTheDocument();
  });

  it('saves changes', async () => {
    apiGet.mockResolvedValue({ rule: aRule() });
    apiPut.mockResolvedValue({ rule: aRule({ name: 'Pin' }) });
    show(<RulePage id="r1" />);
    const name = await screen.findByLabelText('Name');
    await userEvent.clear(name);
    await userEvent.type(name, 'Pin');
    await userEvent.click(screen.getByText('Save changes'));
    expect(apiPut).toHaveBeenCalledWith('/rules/r1', expect.objectContaining({ name: 'Pin', is_enabled: true }));
    expect(await screen.findByText('Rule saved. New scans use it.')).toBeInTheDocument();
    expect(sessionStorage).toHaveLength(0);
  });

  it('brings unsaved changes back', async () => {
    apiGet.mockResolvedValue({ rule: aRule() });
    const { unmount } = show(<RulePage id="r1" />);
    await userEvent.type(await screen.findByLabelText('Name'), ' 2');
    unmount();
    show(<RulePage id="r1" />);
    expect(await screen.findByDisplayValue('Needle 2')).toBeInTheDocument();
    await userEvent.click(screen.getByText('Discard them'));
    expect(screen.getByDisplayValue('Needle')).toBeInTheDocument();
  });
});

describe('NewRule', () => {
  it('asks for a name before it saves', async () => {
    show(<NewRule />);
    await userEvent.click(screen.getByText('Save rule'));
    expect(await screen.findByText('Give the rule a name first.')).toBeInTheDocument();
    expect(apiPost).not.toHaveBeenCalledWith('/rules', expect.anything());
    apiPost.mockResolvedValue({ rule: aRule() });
    await userEvent.type(screen.getByLabelText('Name'), 'Needle');
    await userEvent.click(screen.getByText('Save rule'));
    expect(apiPost).toHaveBeenCalledWith('/rules', { ...STARTER, name: 'Needle' });
    await waitFor(() => expect(replace).toHaveBeenCalledWith('/rules/r1'));
  });

  it('starts from the rule that is copied', async () => {
    address = 'from=r1';
    apiGet.mockResolvedValue({ rule: aRule({ is_builtin: true }) });
    show(<NewRule />);
    expect(await screen.findByDisplayValue('Needle copy')).toBeInTheDocument();
    expect(screen.getByLabelText('Rule text')).toHaveValue('rule needle { condition: true }');
  });

  it('tries the rule on text and shows where it matches', async () => {
    apiUpload.mockResolvedValue({ matches: [{ rule_name: 'needle', places: [{ offset: 1200, identifier: '$a', data: '4d5a00' }] }] });
    show(<NewRule />);
    await userEvent.type(screen.getByLabelText('Text to try the rule on'), 'a needle');
    await userEvent.click(screen.getByText('Try the rule'));
    expect(await screen.findByText('MZ·')).toBeInTheDocument();
    expect(screen.getByText(/Byte 1.?200/)).toBeInTheDocument();
    expect(apiUpload.mock.calls[0][1].get('text')).toBe('a needle');
  });
});

it('shows bytes as text', () => expect(readable('4d5a0aff')).toBe('MZ··'));

it('writes the names of built-in rules out, and leaves the others alone', () => {
  expect(ruleName({ name: 'upx_detector', is_builtin: true })).toBe('UPX detector');
  expect(ruleName({ name: 'network_iocs', is_builtin: true })).toBe('Network IOCs');
  expect(ruleName({ name: 'my_upx', is_builtin: false })).toBe('my_upx');
});
