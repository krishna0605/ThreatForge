'use client';

import { Moon, Sun } from 'lucide-react';
import { useTheme } from 'next-themes';

export default function ThemeSwitch() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <button
      type="button"
      onClick={() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark')}
      aria-label="Switch between light and dark theme"
      className="grid size-10 place-items-center rounded-[10px] text-ink hover:bg-tint hover:text-accent"
    >
      <Moon size={18} strokeWidth={1.75} className="dark:hidden" />
      <Sun size={18} strokeWidth={1.75} className="hidden dark:block" />
    </button>
  );
}
