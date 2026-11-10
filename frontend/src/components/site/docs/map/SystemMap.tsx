'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowLeft, ArrowRight, X } from 'lucide-react';
import { useArtwork } from '../../artwork/useArtwork';
import { PARTS, VIEWS, VIEW_NAMES, type View } from './parts';
import { createScene, type PartId, type Scene, type Spot } from './scene';

const PANEL = 432;
/** Labels that stand below their part, so they do not cover the one behind it. */
const UNDER: Partial<Record<PartId, string>> = { api: 'wide', database: 'wide', worker: 'narrow', models: 'narrow' };

function Views({ view, onChange, label }: { view: View; onChange: (view: View) => void; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex rounded-xl border border-line bg-surface p-1">
      {VIEWS.map((id) => (
        <button
          key={id}
          type="button"
          aria-pressed={id === view}
          onClick={() => onChange(id)}
          className="h-10 grow rounded-lg px-3 text-[0.9375rem] whitespace-nowrap hover:text-accent aria-pressed:bg-tint aria-pressed:font-medium aria-pressed:text-accent sm:px-4"
        >
          {VIEW_NAMES[id]}
        </button>
      ))}
    </div>
  );
}

export default function SystemMap() {
  const stageRef = useRef<HTMLDivElement>(null);
  const spotsRef = useRef<Partial<Record<PartId, HTMLButtonElement | null>>>({});
  const dragRef = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const [selected, setSelected] = useState<PartId | null>(null);
  const [view, setView] = useState<View>('purpose');
  const [turning, setTurning] = useState(false);

  const create = useCallback(
    (canvas: HTMLCanvasElement) =>
      createScene(
        canvas,
        (spots: Record<PartId, Spot>) => {
          for (const [id, { x, y, width, height }] of Object.entries(spots)) {
            const button = spotsRef.current[id as PartId];
            if (!button) continue;
            button.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
            button.style.width = `${width.toFixed(1)}px`;
            button.style.height = `${height.toFixed(1)}px`;
          }
        },
        () => (window.matchMedia('(min-width: 64rem)').matches ? PANEL : 0),
      ),
    [],
  );
  const { canvasRef, artRef, ready, refresh } = useArtwork(create);
  const scene = () => artRef.current as Scene | null;

  const select = (id: PartId | null) => {
    scene()?.select(id);
    setSelected(id);
    refresh();
  };
  const point = (id: PartId | null) => {
    scene()?.point(id);
    refresh();
  };

  const letGo = () => {
    scene()?.release();
    setTurning(false);
    refresh();
  };

  useEffect(() => {
    if (!selected) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      (artRef.current as Scene | null)?.select(null);
      setSelected(null);
      refresh();
      spotsRef.current[selected]?.focus({ preventScroll: true });
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });

  const at = PARTS.findIndex(({ id }) => id === selected);
  const part = PARTS[at];
  const facts = part && view !== 'purpose' ? part[view] : null;

  return (
    <div className="relative">
      <div
        ref={stageRef}
        className="map-stage relative touch-pan-y overflow-clip select-none"
        data-open={!!selected}
        data-turning={turning}
        onPointerDown={(event) => {
          if (event.isPrimary && event.button === 0) dragRef.current = { x: event.clientX, y: event.clientY, moved: false };
        }}
        onPointerMove={(event) => {
          const drag = dragRef.current;
          if (!drag) return;
          const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
          if (!drag.moved && Math.hypot(dx, dy) < 5) return;
          if (!drag.moved) {
            stageRef.current?.setPointerCapture(event.pointerId);
            setTurning(true);
          }
          Object.assign(drag, { x: event.clientX, y: event.clientY, moved: true });
          scene()?.turn(dx, dy);
          refresh();
        }}
        onPointerUp={() => {
          // The click that follows a drag must not open a part.
          if (dragRef.current?.moved) setTimeout(() => (dragRef.current = null));
          else dragRef.current = null;
          letGo();
        }}
        onPointerCancel={() => {
          dragRef.current = null;
          letGo();
        }}
      >
        <canvas ref={canvasRef} aria-hidden className={`absolute inset-0 size-full transition-opacity duration-500 ${ready ? 'opacity-100' : 'opacity-0'}`} />
        <ul aria-label="Parts of ThreatForge" className={ready ? '' : 'opacity-0'}>
          {PARTS.map(({ id, name, short }) => (
            <li key={id}>
              <button
                ref={(node) => {
                  spotsRef.current[id] = node;
                }}
                type="button"
                aria-expanded={id === selected}
                aria-controls="map-panel"
                onClick={() => !dragRef.current?.moved && select(id === selected ? null : id)}
                onPointerEnter={() => point(id)}
                onPointerLeave={() => point(null)}
                onFocus={() => point(id)}
                onBlur={() => point(null)}
                className="map-spot"
                data-under={UNDER[id]}
              >
                <span className="map-name">
                  <span className="font-medium text-ink">{name}</span>
                  <span className="map-short">{short[view]}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        <div className="absolute inset-x-0 bottom-0 flex justify-center transition-opacity duration-200 [[data-open=true]_&]:invisible [[data-open=true]_&]:opacity-0">
          <Views view={view} onChange={setView} label="Show on the map" />
        </div>
      </div>

      <section id="map-panel" aria-label={part ? part.name : 'Selected part'} hidden={!part} className="max-lg:mt-4 lg:absolute lg:top-4 lg:right-0 lg:w-[400px]">
        {part && (
          <div key={part.id} className="panel appear flex w-full flex-col p-5 sm:p-6">
            <div className="flex items-center justify-between gap-4">
              <h2 className="page-title">{part.name}</h2>
              <button type="button" aria-label="Show the whole map" onClick={() => select(null)} className="-mr-2 grid size-10 place-items-center rounded-lg hover:text-accent">
                <X size={18} strokeWidth={1.75} />
              </button>
            </div>
            <div className="mt-4">
              <Views view={view} onChange={setView} label={`About the ${part.name}`} />
            </div>
            <div key={view} className="appear mt-5 lg:min-h-[268px]">
              {facts ? (
                <dl className="space-y-3">
                  {facts.map(([term, text]) => (
                    <div key={term}>
                      <dt className="font-medium text-ink">{term}</dt>
                      <dd className="text-[0.9375rem] leading-6">{text}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <div className="space-y-4">
                  {part.purpose.map((text) => (
                    <p key={text}>{text}</p>
                  ))}
                </div>
              )}
              <a href={`#${part.id}`} className="link mt-5">
                Read more
                <ArrowDown size={16} strokeWidth={1.75} />
              </a>
            </div>
            <div className="mt-5 flex justify-between border-t border-line pt-3">
              {[at - 1, at + 1].map((to) =>
                PARTS[to] ? (
                  <button key={to} type="button" onClick={() => select(PARTS[to].id)} className="link h-10">
                    {to < at && <ArrowLeft size={16} strokeWidth={1.75} />}
                    {PARTS[to].name}
                    {to > at && <ArrowRight size={16} strokeWidth={1.75} />}
                  </button>
                ) : (
                  <span key={to} />
                ),
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
