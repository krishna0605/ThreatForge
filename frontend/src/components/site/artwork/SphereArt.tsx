'use client';

import { useCallback, useRef, useState } from 'react';
import { Orbit, Pause, Play, Rotate3d } from 'lucide-react';
import { Mark } from '../Logo';
import { createSphere, type SphereArtwork } from './sphere';
import { useArtwork } from './useArtwork';

export default function SphereArt({ controls = true, className = '' }: { controls?: boolean; className?: string }) {
  const orbitsRef = useRef<SVGSVGElement>(null);
  const [asMark, setAsMark] = useState(false);
  const create = useCallback(
    (canvas: HTMLCanvasElement) =>
      createSphere(canvas, (degrees) => {
        if (orbitsRef.current) orbitsRef.current.style.transform = `rotate(${degrees}deg)`;
      }),
    [],
  );
  const { canvasRef, artRef, surface, paused, ready, togglePaused, refresh } = useArtwork(create);

  const swap = () => {
    const next = !asMark;
    setAsMark(next);
    (artRef.current as SphereArtwork | null)?.setMark(next, paused);
    refresh();
  };

  return (
    <div className={`relative aspect-[720/624] ${className}`}>
      <div className={`absolute inset-0 transition-opacity duration-500 ${ready ? 'opacity-100' : 'opacity-0'}`}>
        <div
          aria-hidden
          className={`absolute inset-[9%] rounded-full bg-[radial-gradient(closest-side,#e6eeff,#dce8ff_56%,transparent)] transition-opacity duration-500 dark:bg-[radial-gradient(closest-side,#16264f,#14203f_56%,transparent)] ${asMark ? 'opacity-0' : ''}`}
        />
        <canvas ref={canvasRef} aria-hidden className="absolute inset-0 size-full" />
        <svg
          ref={orbitsRef}
          viewBox="0 0 720 624"
          fill="none"
          stroke="currentColor"
          aria-hidden
          className="absolute inset-0 size-full text-accent"
          style={{ transformOrigin: '49.17% 50.48%' }}
        >
          <circle cx="354" cy="315" r="256" strokeWidth=".8" strokeDasharray="1 5" opacity=".4" />
          <ellipse cx="354" cy="315" rx="325" ry="112" strokeWidth=".8" transform="rotate(-31 354 315)" opacity=".45" />
          <ellipse cx="354" cy="315" rx="288" ry="204" strokeWidth=".8" transform="rotate(52 354 315)" opacity=".28" />
          <circle cx="117" cy="518" r="4.5" fill="currentColor" stroke="none" />
        </svg>
      </div>
      {controls && (
        <>
          <button
            type="button"
            {...surface}
            aria-label={`Rotate the ${asMark ? 'ThreatForge mark' : 'particle sphere'}. Drag or use the arrow keys. Press Enter for a ripple.`}
            className="absolute inset-[11%] cursor-grab touch-pan-y rounded-full active:cursor-grabbing"
          />
          <div className="absolute inset-x-0 bottom-0 flex items-center justify-center gap-2 text-sm text-mute">
            <span className="mr-2 flex items-center gap-2 select-none">
              <Rotate3d size={16} strokeWidth={1.75} />
              Drag to rotate
            </span>
            <button
              type="button"
              onClick={swap}
              aria-pressed={asMark}
              aria-label={asMark ? 'Return to the sphere' : 'Form the ThreatForge mark'}
              title={asMark ? 'Return to the sphere' : 'Form the ThreatForge mark'}
              className="round"
            >
              {asMark ? <Orbit size={16} strokeWidth={1.75} /> : <Mark className="h-4 w-[15px] text-accent" />}
            </button>
            <button type="button" onClick={togglePaused} aria-label={paused ? 'Play animation' : 'Pause animation'} className="round">
              {paused ? <Play size={14} strokeWidth={1.75} /> : <Pause size={14} strokeWidth={1.75} />}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
