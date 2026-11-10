export interface SearchEntry {
  href: string;
  topic: string;
  section: string;
  text: string;
}

/** Title matches first, then matches in the text. */
export function searchDocs(index: SearchEntry[], query: string) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return index
    .map((entry) => {
      const title = `${entry.topic} ${entry.section}`.toLowerCase();
      const found = words.every((word) => title.includes(word) || entry.text.includes(word));
      return { entry, rank: found ? words.filter((word) => title.includes(word)).length + 1 : 0 };
    })
    .filter(({ rank }) => rank > 0)
    .sort((a, b) => b.rank - a.rank)
    .slice(0, 7)
    .map(({ entry }) => entry);
}

/** Every word shown in a section, so search covers tables as well as text. */
export function textOf(node: unknown): string {
  if (typeof node === 'string' || typeof node === 'number') return `${node} `;
  if (Array.isArray(node)) return node.map(textOf).join('');
  if (node && typeof node === 'object' && 'props' in node) {
    return Object.entries(node.props as Record<string, unknown>)
      .map(([name, value]) => (name === 'className' ? '' : textOf(value)))
      .join('');
  }
  return '';
}
