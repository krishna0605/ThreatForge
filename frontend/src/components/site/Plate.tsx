const { sin, cos, exp } = Math;

/** What each scan reads: bytes, pixels and packets, as a field of dots. */
const SIGNALS = {
  malware: (x: number, y: number) => (sin(x * 0.08 + y * 0.05) * cos(y * 0.1) + 1) / 2,
  image: (x: number, y: number) => (y > -28 + sin(0.035 * x) * 31 ? 1 : 0.1),
  network: (x: number, y: number) => exp(-(((y - 38 * sin(x * 0.105) * cos(x * 0.018)) / 28) ** 2)),
};
const SIZES = [1.2, 2, 2.8, 3.6, 4.4];

/** Groups dots by size, so 1,296 of them cost five path elements. */
function dotPaths(signal: (x: number, y: number) => number) {
  const paths = SIZES.map(() => '');
  for (let i = 0; i < 36; i++) {
    for (let j = 0; j < 36; j++) {
      const x = i * 5.4 - 94.5;
      const y = j * 5.4 - 94.5;
      const size = Math.min(4, Math.floor(signal(x, y) * 5));
      paths[size] += `M${x.toFixed(1)} ${y.toFixed(1)}h0`;
    }
  }
  return paths;
}

const TILT = 'matrix(1.1 .55 -1.1 .55 0 0)';
const corners = 'M-86-50v-36h36M86-50v-36H50M-86 50v36h36M86 50v36H50';

export default function Plate({ kind, children }: { kind: keyof typeof SIGNALS; children: React.ReactNode }) {
  return (
    <svg viewBox="0 0 520 400" fill="none" stroke="currentColor" aria-hidden className="block w-full text-accent">
      <g transform={`translate(260 278) ${TILT}`}>
        <rect x="-105" y="-105" width="210" height="210" rx="12" fill="var(--surface)" opacity=".55" />
        <path
          d={Array.from({ length: 15 }, (_, i) => `M${i * 14 - 98}-104v208M-104 ${i * 14 - 98}h208`).join('')}
          opacity=".16"
        />
      </g>
      <g transform={`translate(260 200) ${TILT}`}>
        <rect x="-105" y="-105" width="210" height="210" rx="12" fill="var(--tint)" />
        {dotPaths(SIGNALS[kind]).map((d, i) => d && <path key={i} d={d} strokeWidth={SIZES[i]} strokeLinecap="round" />)}
      </g>
      <path d="M39 122v156M260 24v98M481 122v156M260 280v110" strokeDasharray="3 5" opacity=".5" />
      <g transform={`translate(260 122) ${TILT}`}>
        <rect x="-105" y="-105" width="210" height="210" rx="12" fill="var(--tint)" fillOpacity=".62" />
        <path d={corners} strokeWidth="2.4" strokeLinecap="round" />
        <g transform="translate(-36 -36) scale(3)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
          {children}
        </g>
      </g>
    </svg>
  );
}
