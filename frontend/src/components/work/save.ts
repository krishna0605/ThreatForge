/** Saves results as files. */
import { apiGet } from '@/lib/api';
import { getScan, type ScanDetail, type ScanRow } from '@/lib/scans';
import { reasonOf, say } from './Notice';

function saveFile(name: string, type: string, content: string) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}

/** One PDF with a report for every scan. Rows of a list are completed first. */
export async function savePdf(scans: (ScanRow | ScanDetail)[]) {
  const finished = scans.filter(({ status }) => status === 'completed');
  if (!finished.length) return say('None of these scans is finished yet.', true);
  try {
    const [{ saveReportPdf }, ...details] = await Promise.all([
      import('@/lib/reportPdf'),
      ...finished.map((scan) => ('findings' in scan ? scan : getScan(scan.id))),
    ]);
    await saveReportPdf(details);
  } catch (error) {
    say(reasonOf(error, 'The PDF was not created. Try again in a moment.'), true);
  }
}

/** The report in a form that other programs can read, the same as from the API. */
export async function saveData(scan: { id: string }) {
  try {
    const { report } = await apiGet<{ report: unknown }>(`/scans/${encodeURIComponent(scan.id)}/report`);
    saveFile(`threatforge-${scan.id.slice(0, 8)}.json`, 'application/json', JSON.stringify(report, null, 2));
  } catch (error) {
    say(reasonOf(error, 'The file was not created. Try again in a moment.'), true);
  }
}

/** Spreadsheets run a cell that starts with one of these signs as a formula. */
const cell = (value: unknown) => `"${String(value ?? '').replace(/^[=+\-@]/, "'$&").replaceAll('"', '""')}"`;

export function toCsv(scans: ScanRow[]) {
  const rows = scans.map((scan) => [scan.filename, scan.verdict ?? scan.status, scan.score, scan.threats_found, scan.file_size, scan.created_at, scan.reviewed_at, scan.id]);
  return [['File', 'Result', 'Score', 'Findings to check', 'Bytes', 'Scanned', 'Reviewed', 'Scan'], ...rows]
    .map((row) => row.map(cell).join(','))
    .join('\r\n');
}

/** The mark at the start makes Excel read the file as UTF-8. */
export const saveCsv = (scans: ScanRow[]) => saveFile('threatforge-scans.csv', 'text/csv', `\ufeff${toCsv(scans)}`);
