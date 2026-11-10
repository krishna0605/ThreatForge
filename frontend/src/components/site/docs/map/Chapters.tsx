'use client';

import { useEffect, useState } from 'react';
import { CHAPTERS } from './parts';

/** The list beside the text. It marks the chapter that is being read. */
export default function Chapters() {
  const [current, setCurrent] = useState(CHAPTERS[0].id);
  useEffect(() => {
    const seen = new IntersectionObserver(
      (entries) => entries.forEach((entry) => entry.isIntersecting && setCurrent(entry.target.id)),
      { rootMargin: '-20% 0px -75%' },
    );
    CHAPTERS.forEach(({ id }) => {
      const chapter = document.getElementById(id);
      if (chapter) seen.observe(chapter);
    });
    return () => seen.disconnect();
  }, []);

  return (
    <nav aria-label="Documentation" className="hidden lg:block">
      <ul className="sticky top-28 space-y-1">
        {CHAPTERS.map(({ id, name }) => (
          <li key={id}>
            <a
              href={`#${id}`}
              aria-current={id === current ? 'location' : undefined}
              className="flex h-10 items-center rounded-[10px] px-3.5 text-[0.9375rem] hover:text-accent aria-[current]:bg-tint aria-[current]:font-medium aria-[current]:text-accent"
            >
              {name}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
