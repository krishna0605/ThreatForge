'use client';

import { usePathname } from 'next/navigation';
import { useEffect, useId, useRef, useState } from 'react';

interface Props {
  /** What the button shows. */
  button: React.ReactNode;
  /** Its name, when the button shows only an icon. */
  label?: string;
  buttonClass?: string;
  /** The side of the button that the menu lines up with. */
  side?: 'left' | 'right';
  className?: string;
  children: (close: () => void) => React.ReactNode;
  onOpen?: () => void;
}

/** A button that opens a small panel. Escape, a click elsewhere or a new page closes it. */
export default function Menu({ button, label, buttonClass = 'tool', side = 'right', className = 'w-60', children, onOpen }: Props) {
  const pathname = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const id = useId();
  const open = openOn === pathname;
  const close = () => setOpenOn(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      setOpenOn(null);
      buttonRef.current?.focus();
    };
    const onPointer = (event: PointerEvent) => {
      if (!boxRef.current?.contains(event.target as Node)) setOpenOn(null);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [open]);

  return (
    <div
      ref={boxRef}
      onBlur={(event) => event.relatedTarget && !event.currentTarget.contains(event.relatedTarget) && close()}
      className="relative"
    >
      <button
        ref={buttonRef}
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => {
          if (!open) onOpen?.();
          setOpenOn(open ? null : pathname);
        }}
        className={buttonClass}
      >
        {button}
      </button>
      {open && (
        <div id={id} className={`panel over menu top-[calc(100%+12px)] ${side === 'right' ? 'right-0' : 'left-0'} ${className}`}>
          {children(close)}
        </div>
      )}
    </div>
  );
}
