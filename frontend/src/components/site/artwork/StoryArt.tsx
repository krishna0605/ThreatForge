'use client';

import { Move, Pause, Play } from 'lucide-react';
import { createMark } from './mark';
import { useArtwork } from './useArtwork';
import { createWave } from './wave';

const KINDS = {
  wave: {
    create: createWave,
    label: 'Move the particle wave. Drag or use the arrow keys. Press Enter for a ripple.',
    hint: 'Drag to shape',
  },
  mark: {
    create: createMark,
    label: 'Rotate the ThreatForge mark. Drag or use the arrow keys. Press Enter to turn it around, Home to reset.',
    hint: 'Drag to rotate, tap to turn',
  },
} as const;

export default function StoryArt({ kind, className = '' }: { kind: keyof typeof KINDS; className?: string }) {
  const { create, label, hint } = KINDS[kind];
  const { canvasRef, surface, paused, ready, togglePaused } = useArtwork(create);
  return (
    <div className={`relative ${className}`}>
      <canvas
        ref={canvasRef}
        aria-hidden
        className={`absolute inset-0 size-full transition-opacity duration-500 ${ready ? 'opacity-100' : 'opacity-0'}`}
      />
      <button
        type="button"
        {...surface}
        aria-label={label}
        className="absolute inset-x-0 inset-y-[6%] cursor-grab touch-pan-y active:cursor-grabbing"
      />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex items-center justify-center gap-3 text-sm text-mute">
        <span className="flex items-center gap-2 select-none">
          <Move size={16} strokeWidth={1.75} />
          {hint}
        </span>
        <button
          type="button"
          onClick={togglePaused}
          aria-label={paused ? 'Play animation' : 'Pause animation'}
          className="round pointer-events-auto"
        >
          {paused ? <Play size={14} strokeWidth={1.75} /> : <Pause size={14} strokeWidth={1.75} />}
        </button>
      </div>
    </div>
  );
}
