import { act, fireEvent, render, screen } from '@testing-library/react';
import AccountPanel from '@/components/site/account/AccountPanel';

const mockMark = { frame: jest.fn(), nudge: jest.fn(), dispose: jest.fn() };
jest.mock('@/components/site/artwork/mark', () => ({ createMark: () => mockMark }));
jest.mock('@/components/site/artwork/wave', () => ({ createWave: () => null }));

class Observer {
  observe() {}
  disconnect() {}
}

function open(still = false) {
  window.matchMedia = jest.fn().mockReturnValue({ matches: still, addEventListener() {}, removeEventListener() {} });
  render(
    <AccountPanel title="Log in" lead="Open your workspace.">
      <input aria-label="Email" />
    </AccountPanel>,
  );
  act(() => jest.advanceTimersByTime(700));
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.clearAllMocks();
  Object.assign(global, { IntersectionObserver: Observer, ResizeObserver: Observer });
});
afterEach(() => jest.useRealTimers());

it('shows the ThreatForge mark at every screen size', () => {
  open();
  const mark = screen.getByRole('button', { name: /Rotate the ThreatForge mark/ });
  expect(mark.closest('.hidden')).toBeNull();
});

it('leans the mark when a field is used', () => {
  open();
  const email = screen.getByLabelText('Email');
  fireEvent.focusIn(email);
  fireEvent.input(email, { target: { value: 'a' } });
  expect(mockMark.nudge.mock.calls).toEqual([[0.7], [1]]);
});

it('keeps the mark still for people who asked for less motion', () => {
  open(true);
  fireEvent.input(screen.getByLabelText('Email'), { target: { value: 'a' } });
  expect(mockMark.nudge).not.toHaveBeenCalled();
});
