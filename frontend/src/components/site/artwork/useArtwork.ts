'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';
/** A press shorter than this many milliseconds, without moving, is a click. */
const CLICK = 400;

export interface Artwork {
  /** Draws one frame. `dt` is 0 for a still frame. */
  frame(dt: number, dark: boolean): void;
  pointerDown?(x: number, y: number, paused: boolean): void;
  pointerMove?(x: number, y: number, dx: number, dy: number, dragging: boolean): void;
  pointerUp?(paused: boolean): void;
  pointerLeave?(): void;
  /** A short tap, a click or Enter. */
  activate?(paused: boolean): void;
  key?(key: string): boolean;
  /** Something nearby changed, such as typing in a form. */
  nudge?(strength: number): void;
  dispose(): void;
}

/**
 * Runs one piece of artwork: starts it when the browser is idle, animates only
 * while it is on screen in a visible tab, and respects reduced motion.
 */
export function useArtwork(create: (canvas: HTMLCanvasElement) => Artwork | null) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const artRef = useRef<Artwork | null>(null);
  const stateRef = useRef({ paused: false, visible: true, frame: 0, last: 0 });
  const dragRef = useRef<{ since: number; x: number; y: number; distance: number } | null>(null);
  const [paused, setPaused] = useState(false);
  const [ready, setReady] = useState(false);

  const run = useCallback(() => {
    const state = stateRef.current;
    const tick = (now: number) => {
      state.frame = 0;
      const art = artRef.current;
      if (!art || state.paused || !state.visible || document.hidden) return;
      const dt = Math.min(0.05, (now - state.last) / 1000);
      state.last = now;
      art.frame(dt, document.documentElement.classList.contains('dark'));
      state.frame = requestAnimationFrame(tick);
    };
    if (!state.frame && artRef.current && !state.paused && state.visible && !document.hidden) {
      state.last = performance.now();
      state.frame = requestAnimationFrame(tick);
    }
  }, []);

  const still = useCallback(() => {
    artRef.current?.frame(0, document.documentElement.classList.contains('dark'));
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const state = stateRef.current;
    const motion = window.matchMedia(REDUCED_MOTION);

    const setMotion = () => {
      state.paused = motion.matches;
      setPaused(motion.matches);
      if (state.paused) still();
      else run();
    };
    const start = () => {
      artRef.current = create(canvas);
      if (!artRef.current) return;
      still();
      setReady(true);
      setMotion();
    };

    const idle = 'requestIdleCallback' in window;
    const handle = idle ? window.requestIdleCallback(start, { timeout: 600 }) : setTimeout(start, 60);

    const seen = new IntersectionObserver(([entry]) => {
      state.visible = entry.isIntersecting;
      run();
    });
    seen.observe(canvas);
    const resized = new ResizeObserver(still);
    resized.observe(canvas);
    const themed = new MutationObserver(still);
    themed.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    document.addEventListener('visibilitychange', run);
    motion.addEventListener('change', setMotion);

    return () => {
      if (idle) window.cancelIdleCallback(handle as number);
      else clearTimeout(handle);
      cancelAnimationFrame(state.frame);
      state.frame = 0;
      seen.disconnect();
      resized.disconnect();
      themed.disconnect();
      document.removeEventListener('visibilitychange', run);
      motion.removeEventListener('change', setMotion);
      artRef.current?.dispose();
      artRef.current = null;
    };
  }, [create, run, still]);

  const locate = (event: React.PointerEvent) => {
    const box = canvasRef.current!.getBoundingClientRect();
    return [(event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height] as const;
  };
  const refresh = () => (stateRef.current.paused ? still() : run());
  const release = () => {
    dragRef.current = null;
    artRef.current?.pointerUp?.(stateRef.current.paused);
    refresh();
  };

  const surface = {
    onPointerDown(event: React.PointerEvent<HTMLElement>) {
      if (!event.isPrimary || event.button !== 0) return;
      const [x, y] = locate(event);
      dragRef.current = { since: event.timeStamp, x, y, distance: 0 };
      event.currentTarget.setPointerCapture(event.pointerId);
      artRef.current?.pointerDown?.(x, y, stateRef.current.paused);
      refresh();
    },
    onPointerMove(event: React.PointerEvent<HTMLElement>) {
      const [x, y] = locate(event);
      const drag = dragRef.current;
      const dx = drag ? x - drag.x : 0;
      const dy = drag ? y - drag.y : 0;
      if (drag) {
        drag.x = x;
        drag.y = y;
        drag.distance += Math.abs(dx) + Math.abs(dy);
      }
      artRef.current?.pointerMove?.(x, y, dx, dy, !!drag);
      if (drag) refresh();
    },
    onPointerUp() {
      if (dragRef.current && dragRef.current.distance < 0.012) artRef.current?.activate?.(stateRef.current.paused);
      dragRef.current = null;
      artRef.current?.pointerUp?.();
      refresh();
    },
    onPointerCancel() {
      dragRef.current = null;
      artRef.current?.pointerUp?.();
    },
    onPointerLeave() {
      if (!dragRef.current) artRef.current?.pointerLeave?.();
    },
    onClick(event: React.MouseEvent) {
      // Pointer taps are handled above; `detail` is 0 for Enter and Space.
      if (event.detail === 0) {
        artRef.current?.activate?.(stateRef.current.paused);
        refresh();
      }
    },
    onKeyDown(event: React.KeyboardEvent) {
      if (artRef.current?.key?.(event.key)) {
        event.preventDefault();
        refresh();
      }
    },
  };

  const togglePaused = () => {
    const state = stateRef.current;
    state.paused = !state.paused;
    setPaused(state.paused);
    refresh();
  };

  return { canvasRef, artRef, surface, paused, ready, togglePaused, refresh };
}
