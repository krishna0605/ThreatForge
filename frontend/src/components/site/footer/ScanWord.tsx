'use client';

import { useEffect, useRef } from 'react';

const LETTERS = [...'ThreatForge'].map((letter) => ({ letter, byte: letter.charCodeAt(0).toString(16).toUpperCase() }));

function Word({ className }: { className: string }) {
  return (
    <div className={className}>
      {LETTERS.map(({ letter, byte }, i) => (
        <span key={i} className="scan-letter" data-byte={byte}>
          {letter}
        </span>
      ))}
    </div>
  );
}

/**
 * The name the way ThreatForge reads a file. Ahead of the scan line it is raw bytes, behind it
 * the letters are clear. The line comes in once and then follows the pointer.
 */
export default function ScanWord() {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const word = ref.current!;
    word.dataset.scan = 'waiting';
    const seen = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        word.dataset.scan = 'arriving';
        seen.disconnect();
      },
      { threshold: 0.45 },
    );
    seen.observe(word);
    return () => seen.disconnect();
  }, []);

  const follow = (event: React.PointerEvent) => {
    const { left, width } = ref.current!.getBoundingClientRect();
    const at = Math.min(100, Math.max(0, ((event.clientX - left) / width) * 100));
    ref.current!.dataset.scan = 'following';
    ref.current!.style.setProperty('--at', `${at}%`);
  };
  const rest = () => {
    ref.current!.dataset.scan = 'resting';
    ref.current!.style.removeProperty('--at');
  };

  return (
    <div ref={ref} aria-hidden onPointerMove={follow} onPointerLeave={rest} onPointerCancel={rest} className="scan-word">
      <Word className="scan-raw" />
      <Word className="scan-clear" />
      <span className="scan-line" />
    </div>
  );
}
