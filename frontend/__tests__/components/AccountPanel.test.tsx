import { act, fireEvent, render, screen } from '@testing-library/react';
import AccountPanel from '@/components/site/account/AccountPanel';

const mockMark = { frame: jest.fn(), nudge: jest.fn(), dispose: jest.fn() };
jest.mock('@/components/site/artwork/mark', () => ({ createMark: () => mockMark }));
jest.mock('@/components/site/artwork/wave', () => ({ createWave: () => null }));

class Observer {
  observe() {}
  disconnect() {}
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.clearAllMocks();
  Object.assign(global, { IntersectionObserver: Observer, ResizeObserver: Observer });
  window.matchMedia = jest.fn().mockReturnValue({ matches: false, addEventListener() {}, removeEventListener() {} });
  render(
    <AccountPanel title="Log in" lead="Open your workspace.">
      <input aria-label="Email" />
    </AccountPanel>,
  );
  act(() => jest.advanceTimersByTime(700));
});
afterEach(() => jest.useRealTimers());

it('shows the ThreatForge mark at every screen size', () => {
  const mark = screen.getByRole('button', { name: /Rotate the ThreatForge mark/ });
  expect(mark.closest('.hidden')).toBeNull();
});

it('leans the mark when a field is used, unless the animation is paused', () => {
  const email = screen.getByLabelText('Email');
  fireEvent.focusIn(email);
  fireEvent.input(email, { target: { value: 'a' } });
  expect(mockMark.nudge.mock.calls).toEqual([[0.7], [1]]);
  fireEvent.click(screen.getByRole('button', { name: 'Pause animation' }));
  fireEvent.input(email, { target: { value: 'ab' } });
  expect(mockMark.nudge).toHaveBeenCalledTimes(2);
});
