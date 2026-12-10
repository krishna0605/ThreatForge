'use client';

import { useArtwork } from '@/components/site/artwork/useArtwork';
import { createWave } from '@/components/site/artwork/wave';

/** The slow wave beside the greeting. A file of its own, so that the numbers never wait for it. */
export default function Wave() {
  const { canvasRef, ready } = useArtwork(createWave);
  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={`pointer-events-none absolute transition-opacity duration-500 dark:brightness-125 max-sm:inset-x-0 max-sm:-bottom-3 max-sm:h-40 max-sm:w-full sm:top-[-7%] sm:right-[-3%] sm:h-[115%] sm:w-[64%] sm:[mask-image:linear-gradient(to_right,transparent_2%,black_48%)] ${ready ? 'opacity-95' : 'opacity-0'}`}
    />
  );
}
