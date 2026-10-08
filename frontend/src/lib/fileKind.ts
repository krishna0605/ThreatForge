/** A first look at a chosen file, so the form can offer the checks that fit. The backend decides again. */
export type FileKind = 'program' | 'image' | 'capture' | 'document' | 'archive' | 'media' | 'text' | 'other';

export const KIND_LABELS: Record<FileKind, string> = {
  program: 'Program',
  image: 'Image',
  capture: 'Network capture',
  document: 'Document',
  archive: 'Archive',
  media: 'Audio or video',
  text: 'Text or script',
  other: 'Other file',
};

const EXTENSIONS: Record<string, FileKind> = {
  exe: 'program', dll: 'program', bin: 'program',
  png: 'image', jpg: 'image', jpeg: 'image', gif: 'image', bmp: 'image',
  pcap: 'capture', pcapng: 'capture',
  pdf: 'document', doc: 'document', docx: 'document', xls: 'document', xlsx: 'document',
  zip: 'archive', rar: 'archive', '7z': 'archive',
  wav: 'media', mp3: 'media',
  js: 'text', py: 'text', ps1: 'text', bat: 'text', sh: 'text', csv: 'text', json: 'text', xml: 'text', txt: 'text',
};

const SIGNATURES: [string, FileKind][] = [
  ['4d5a', 'program'],
  ['7f454c46', 'program'],
  ['89504e47', 'image'],
  ['ffd8ff', 'image'],
  ['47494638', 'image'],
  ['d4c3b2a1', 'capture'],
  ['a1b2c3d4', 'capture'],
  ['0a0d0d0a', 'capture'],
  ['25504446', 'document'],
];

export const MAX_BYTES = 50 * 1024 * 1024;
export const ACCEPTED = Object.keys(EXTENSIONS)
  .map((extension) => `.${extension}`)
  .join(',');

const extensionOf = (name: string) => (name.includes('.') ? name.split('.').pop()!.toLowerCase() : '');

export const kindByName = (name: string): FileKind => EXTENSIONS[extensionOf(name)] ?? 'other';

export async function kindOf(file: File): Promise<FileKind> {
  const start = new Uint8Array(await file.slice(0, 4).arrayBuffer());
  const hex = Array.from(start, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return SIGNATURES.find(([signature]) => hex.startsWith(signature))?.[1] ?? kindByName(file.name);
}

/** Why a file cannot be scanned, or an empty text when it can. */
export function refusal(file: File) {
  if (!EXTENSIONS[extensionOf(file.name)]) return 'This type of file cannot be scanned.';
  if (!file.size) return 'This file is empty.';
  return file.size > MAX_BYTES ? 'This file is larger than 50 MB.' : '';
}
