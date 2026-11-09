const TECH = [
  ['nextjs', 'Next.js'],
  ['react', 'React'],
  ['tailwind', 'Tailwind CSS'],
  ['python', 'Python'],
  ['flask', 'Flask'],
  ['fastapi', 'FastAPI'],
  ['yara', 'YARA'],
  ['scikit-learn', 'scikit-learn'],
  ['postgresql', 'PostgreSQL'],
  ['supabase', 'Supabase'],
  ['redis', 'Redis'],
  ['docker', 'Docker'],
];

function Marks({ copy = false }: { copy?: boolean }) {
  return (
    <ul aria-hidden={copy || undefined}>
      {TECH.map(([mark, name]) => (
        <li key={mark}>
          <svg aria-hidden fill="currentColor" className="size-6 shrink-0">
            <use href={`/tech.svg#${mark}`} />
          </svg>
          {name}
        </li>
      ))}
    </ul>
  );
}

/** The projects ThreatForge is built with, moving past in an endless loop. The marks are the symbols in public/tech.svg. */
export default function BuiltWith() {
  return (
    <section aria-labelledby="built-with" className="border-y border-line">
      <div className="wrap grid items-center gap-x-8 gap-y-5 py-8 md:grid-cols-[auto_minmax(0,1fr)]">
        <h2 id="built-with" className="text-mute">
          Built with
        </h2>
        {/* The second list follows the first one, so the loop has no gap. */}
        <div className="belt">
          <Marks />
          <Marks copy />
        </div>
      </div>
    </section>
  );
}
