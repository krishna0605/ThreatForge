/** Turns finished scans into one PDF with the same parts and words as the report page. */
import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import { INDICATORS_NOTE, REPORT_NOTE, TECHNIQUES_NOTE } from '@/components/result/ReportDocument';
import { checksInOrder, functionsOf, indicatorsOf, randomnessOf, recordOf, scoreSteps, SEVERITY_NAMES, SEVERITY_POINTS } from './evidence';
import { LOGO_PATH } from './logo';
import { duration, fileSize, fullDate, shortTime } from './format';
import { tablesOf, type Table } from './reportChapters';
import { describeResult, describeState, explain, findingsOf, isSerious, SCORE_RANGES, shownScore, techniquesOf, type Tone } from './scanResult';
import type { Finding, ScanDetail } from './scans';

type Color = [number, number, number];

const INK: Color = [14, 17, 26];
const BODY: Color = [75, 83, 99];
const MUTE: Color = [99, 108, 124];
const LINE: Color = [221, 227, 238];
const BLUE: Color = [32, 79, 255];
const TONES: Record<Tone, Color> = { good: [15, 115, 84], warning: [138, 74, 6], bad: [179, 38, 61], neutral: MUTE };
const PALE: Color[] = [[195, 220, 212], [226, 210, 193], [236, 201, 207]];

const SEVERITY_COLORS: Partial<Record<Finding['severity'], Color>> = { critical: TONES.bad, high: TONES.bad, medium: TONES.warning };

const [LEFT, RIGHT, TOP, BOTTOM] = [20, 190, 20, 272];
const WIDTH = RIGHT - LEFT;

/** The fonts built into PDF only know Western European letters. */
const plain = (text: unknown) =>
  String(text ?? '')
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201c\u201d]/g, '"')
    .replace(/[\u202f\u00a0]/g, ' ')
    .replace(/\u2026/g, '...')
    .replace(/[^\n\x20-\x7e\xa1-\xff]/g, '?');

/** The mark as a small picture, or nothing where the browser cannot draw it. */
async function drawMark(): Promise<string | null> {
  try {
    const picture = new Image();
    const color = `rgb(${BLUE.join(',')})`;
    picture.src = `data:image/svg+xml,${encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" width="304" height="320" viewBox="0 0 38 40"><path fill="${color}" d="${LOGO_PATH}"/></svg>`,
    )}`;
    await picture.decode();
    const canvas = document.createElement('canvas');
    canvas.width = 304;
    canvas.height = 320;
    canvas.getContext('2d')!.drawImage(picture, 0, 0);
    return canvas.toDataURL('image/png');
  } catch {
    return null;
  }
}

interface TextStyle {
  size?: number;
  color?: Color;
  bold?: boolean;
  x?: number;
  width?: number;
  /** Space below. */
  gap?: number;
}

class Page {
  y = TOP;

  constructor(readonly doc: jsPDF) {}

  room(needed: number) {
    if (this.y + needed <= BOTTOM) return;
    this.doc.addPage();
    this.y = TOP;
  }

  text(value: string, { size = 10, color = BODY, bold = false, x = LEFT, width = 0, gap = 0 }: TextStyle = {}) {
    const { doc } = this;
    const step = size * 0.5;
    doc.setFont('helvetica', bold ? 'bold' : 'normal');
    doc.setFontSize(size);
    for (const line of doc.splitTextToSize(plain(value), width || RIGHT - x) as string[]) {
      this.room(step);
      // A new page starts with the default style.
      doc.setFont('helvetica', bold ? 'bold' : 'normal');
      doc.setFontSize(size);
      doc.setTextColor(...color);
      doc.text(line, x, this.y + step * 0.75);
      this.y += step;
    }
    this.y += gap;
  }

  /** `next` is the space that has to fit below, so that no heading stands alone at the end of a page. */
  heading(value: string, next = 24) {
    this.room(14 + next);
    if (this.y > TOP) {
      this.doc.setDrawColor(...LINE);
      this.doc.line(LEFT, this.y, RIGHT, this.y);
      this.y += 7;
    }
    this.text(value, { size: 13, color: INK, bold: true, gap: 3 });
  }

  /** The last column takes the space that is left. */
  table({ title, note, head, rows, widths, code = [] }: Table, colorOf?: (row: number, column: number) => Color | undefined) {
    if (title) {
      this.room(30);
      this.text(title, { size: 10.5, color: INK, bold: true, gap: 1 });
    }
    if (note) this.text(note, { size: 9.5, gap: 2 });
    if (!rows.length) {
      this.y += 5;
      return;
    }
    const all = [...widths, WIDTH - widths.reduce((sum, width) => sum + width, 0)];
    autoTable(this.doc, {
      startY: this.y,
      margin: { left: LEFT, right: 210 - RIGHT, top: TOP, bottom: 297 - BOTTOM },
      theme: 'plain',
      head: head && [head],
      body: rows.map((row) => row.map(plain)),
      rowPageBreak: 'avoid',
      styles: { font: 'helvetica', fontSize: 9, textColor: BODY, cellPadding: { top: 1.8, bottom: 1.8, left: 0, right: 4 }, overflow: 'linebreak', lineColor: LINE },
      headStyles: { textColor: MUTE, fontStyle: 'normal' },
      bodyStyles: { lineWidth: { top: 0.2 } },
      columnStyles: Object.fromEntries(
        all.map((cellWidth, i) => [i, { cellWidth, ...((i === 0 || code.includes(i)) && { textColor: INK }), ...(code.includes(i) && { font: 'courier', fontSize: 8.5 }) }]),
      ),
      didParseCell: ({ section, row, column, cell }) => {
        const color = section === 'body' && colorOf?.(row.index, column.index);
        if (color) cell.styles.textColor = color;
      },
    });
    this.y = (this.doc as jsPDF & { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 8;
  }
}

function scoreScale(doc: jsPDF, score: number, x: number, y: number, width: number) {
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(26);
  doc.setTextColor(...INK);
  doc.text(String(score), x, y + 8);
  const after = x + doc.getTextWidth(String(score)) + 2;
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(10);
  doc.setTextColor(...MUTE);
  doc.text('of 100', after, y + 8);
  doc.setFontSize(7.5);
  SCORE_RANGES.forEach(({ from, to, label }, i) => {
    const here = score >= from && score <= to;
    const start = x + (width * from) / 101;
    doc.setFillColor(...(here ? TONES[(['good', 'warning', 'bad'] as const)[i]] : PALE[i]));
    doc.rect(start, y + 13, (width * (to - from + 1)) / 101 - 0.6, 1.4, 'F');
    doc.text(label, start, y + 19);
  });
  doc.setFillColor(...INK);
  doc.circle(x + (width * Math.min(Math.max(score, 1), 99)) / 100, y + 13.7, 1.7, 'F');
}

function writeReport(page: Page, scan: ScanDetail, mark: string | null) {
  const { doc } = page;
  const file = scan.files[0];
  const { label, tone } = describeResult(scan);
  const { title, text, next } = explain(scan);

  if (mark) doc.addImage(mark, 'PNG', LEFT, page.y, 7.6, 8, 'mark', 'FAST');
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(14);
  doc.setTextColor(...INK);
  doc.text('ThreatForge', LEFT + (mark ? 10 : 0), page.y + 6);
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(9);
  doc.setTextColor(...MUTE);
  doc.text(plain(`Scan report, ${fullDate(scan.completed_at ?? scan.created_at)}`), RIGHT, page.y + 5.5, { align: 'right' });
  page.y += 13;
  doc.setDrawColor(...LINE);
  doc.line(LEFT, page.y, RIGHT, page.y);
  page.y += 9;

  const score = shownScore(scan);
  const beside = score === null ? 0 : 55;
  if (score !== null) scoreScale(doc, score, RIGHT - beside, page.y, beside);
  const width = WIDTH - (beside ? beside + 12 : 0);
  page.text(label, { size: 11, color: TONES[tone], bold: true, gap: 1.5, width });
  page.text(file?.filename ?? 'Unnamed file', { size: 17, color: INK, bold: true, gap: 2.5, width });
  page.text(`${title}. ${text}`, { size: 10.5, gap: 2.5, width });
  page.text(`What to do next: ${next}`, { size: 10.5, gap: 8, width });

  page.heading('Findings');
  if (!scan.findings.length) page.text('No check found anything that adds to the score.', { gap: 6 });
  scan.findings.forEach((finding) => {
    page.room(18);
    const start = page.y;
    page.text(SEVERITY_NAMES[finding.severity] ?? 'Note', { size: 9, bold: true, color: SEVERITY_COLORS[finding.severity] ?? MUTE, width: 20 });
    page.y = start;
    page.text(finding.title, { x: LEFT + 22, color: INK, bold: true, gap: 0.8 });
    if (finding.description) page.text(finding.description, { x: LEFT + 22, size: 9.5 });
    functionsOf(finding).forEach(([library, functions]) =>
      page.text(`${library ? `${library}: ` : ''}${functions.join(', ')}`, { x: LEFT + 22, size: 9.5, color: INK }),
    );
    if (finding.remediation && isSerious(finding)) page.text(`What to do: ${finding.remediation}`, { x: LEFT + 22, size: 9.5 });
    page.y += 4.5;
  });
  page.y += 2;

  if (score !== null) {
    const { steps, note } = scoreSteps(scan);
    page.heading('How the score adds up', 50);
    if (steps.length) {
      page.table({
        rows: [...steps.map(({ text: step, points }) => [step, `${points < 0 ? '-' : '+'}${Math.abs(points)}`]), ['Score', String(score)]],
        widths: [WIDTH - 20],
      });
    }
    if (note) page.text(note, { gap: 3.5 });
    page.table(
      { rows: SEVERITY_POINTS.map(([severity, from, to]) => [SEVERITY_NAMES[severity], `${from} to ${to} points`]), widths: [48] },
      (row) => (SEVERITY_POINTS[row][0] === scan.findings[0]?.severity ? INK : MUTE),
    );
  }

  page.heading('File', 60);
  page.table({
    rows: (
      [
        ['Name', file?.filename],
        ['Kind', scan.kind_label],
        ['Contents', scan.checks.find(({ id }) => id === 'file')?.result?.magic_description],
        ['Size', file?.file_size && `${fileSize(file.file_size)} (${file.file_size.toLocaleString('en-US')} bytes)`],
        ['Type', file?.mime_type],
        ['Randomness', randomnessOf(scan)],
        ['SHA-256', file?.file_hash_sha256],
        ['Scanned', fullDate(scan.created_at)],
        ['Took', duration(scan.duration_seconds)],
        ['Scan ID', scan.id],
      ] as [string, string | null | undefined][]
    ).filter((row): row is [string, string] => !!row[1]),
    widths: [48],
  });

  page.heading('What was checked', 60);
  if (scan.checks.length) {
    page.table(
      {
        rows: scan.checks.map((check) => [
          check.name, describeState(check, scan).label, check.reason, typeof check.ms === 'number' ? shortTime(check.ms) : '',
        ]),
        widths: [48, 34, WIDTH - 98],
      },
      (row, column) => (column === 1 ? TONES[describeState(scan.checks[row], scan).tone] : undefined),
    );
  }
  page.table({ rows: recordOf(scan), widths: [48] });

  checksInOrder(scan).forEach((check) => {
    const { label: state, tone: color } = describeState(check, scan);
    const tables = tablesOf(check);
    page.heading(check.name, tables.length ? 40 : 8);
    page.text(state, { bold: true, color: TONES[color], gap: 0.5 });
    page.text(check.reason, { gap: 2 });
    findingsOf(scan, check.id).forEach((finding) =>
      page.text(`${SEVERITY_NAMES[finding.severity] ?? 'Note'}: ${finding.title}`, { color: INK, gap: 0.5 }),
    );
    page.y += 3;
    tables.forEach((table) => page.table(table));
  });

  page.heading('Indicators', 40);
  page.table({
    note: INDICATORS_NOTE,
    head: ['Kind', 'Value'],
    rows: indicatorsOf(scan).map(({ kind, value }) => [kind, value]),
    widths: [48],
    code: [1],
  });

  const techniques = techniquesOf(scan);
  if (techniques.length) {
    page.heading('Related attack techniques', 40);
    page.table({
      note: TECHNIQUES_NOTE,
      rows: techniques.map(({ technique_id, technique_name, tactic }) => [technique_id ?? '', technique_name ?? '', tactic ?? '']),
      widths: [24, 80],
    });
  }

  // The note sits under the text area, so it never needs a page of its own.
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8);
  doc.setTextColor(...MUTE);
  doc.text(doc.splitTextToSize(REPORT_NOTE, WIDTH), LEFT, 275);
}

export async function createReportPdf(scans: ScanDetail[]) {
  const doc = new jsPDF();
  const mark = await drawMark();
  /** The file that each page is about. */
  const names: string[] = [];
  scans.forEach((scan, i) => {
    if (i) doc.addPage();
    writeReport(new Page(doc), scan, mark);
    while (names.length < doc.getNumberOfPages()) names.push(scan.files[0]?.filename ?? 'Unnamed file');
  });
  const pages = doc.getNumberOfPages();
  for (let i = 1; i <= pages; i += 1) {
    doc.setPage(i);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8);
    doc.setTextColor(...MUTE);
    const [name, more] = doc.splitTextToSize(plain(names[i - 1]), 110) as string[];
    doc.text(`ThreatForge, ${name}${more ? '...' : ''}`, LEFT, 285);
    doc.text(`Page ${i} of ${pages}`, RIGHT, 285, { align: 'right' });
  }
  doc.setProperties({ title: scans.length === 1 ? `Scan report: ${plain(scans[0].files[0]?.filename)}` : 'Scan reports', creator: 'ThreatForge' });
  return doc;
}

export async function saveReportPdf(scans: ScanDetail[]) {
  const doc = await createReportPdf(scans);
  const name = scans.length === 1 ? (scans[0].files[0]?.filename ?? 'scan').replace(/[^\w.-]+/g, '_') : `${scans.length}-scans`;
  doc.save(`threatforge-${name}.pdf`);
}
