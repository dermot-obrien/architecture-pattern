// SPDX-License-Identifier: Apache-2.0
// Sections and pipe tables of a Markdown document, read without a Markdown parser.

const heading = /^(#{1,6})\s+(.*?)\s*#*\s*$/;

// "## 4  ABB Realisation" and "## 5. Target-state diagram" are found as "ABB Realisation" and
// "Target-state diagram": leading section numbers are not part of a section's name.
export function sectionName(text) {
  return String(text).replace(/^[\d.]+\s*/, '').replace(/[*_`]/g, '').trim().toLowerCase();
}

// The body of the first section named one of `names`, down to the next heading at its level or
// above, so its subsections are part of it. Fenced code is skipped when looking for headings.
export function section(body, names) {
  const wanted = (Array.isArray(names) ? names : [names]).map(sectionName);
  const lines = body.split(/\r?\n/);
  let fence = false;
  let start = -1;
  let level = 0;
  for (let i = 0; i < lines.length; i += 1) {
    if (/^\s*(```|~~~)/.test(lines[i])) fence = !fence;
    if (fence) continue;
    const m = heading.exec(lines[i]);
    if (!m) continue;
    if (start >= 0 && m[1].length <= level) return lines.slice(start + 1, i).join('\n');
    if (start < 0 && wanted.includes(sectionName(m[2]))) { start = i; level = m[1].length; }
  }
  return start >= 0 ? lines.slice(start + 1).join('\n') : null;
}

const cells = (line) => line.trim().replace(/^\|/, '').replace(/\|\s*$/, '').split('|').map((c) => c.trim());

// Every pipe table in `text`, as arrays of {header: cell} rows.
export function tables(text) {
  const out = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length - 1; i += 1) {
    if (!lines[i].trim().startsWith('|') || !/^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) continue;
    const header = cells(lines[i]);
    const rows = [];
    let j = i + 2;
    for (; j < lines.length && lines[j].trim().startsWith('|'); j += 1) {
      const row = cells(lines[j]);
      rows.push(Object.fromEntries(header.map((h, k) => [h, row[k] ?? ''])));
    }
    out.push({header, rows});
    i = j - 1;
  }
  return out;
}

// The cells of one column across every table in `text`. `column` is a header name (alternatives
// separated by |, case-insensitive) or a zero-based index. Tables without the column are skipped.
export function columnCells(text, column) {
  const names = typeof column === 'number' ? null : String(column).split('|').map((c) => c.trim().toLowerCase());
  const out = [];
  for (const {header, rows} of tables(text)) {
    const key = names ? header.find((h) => names.includes(h.replace(/[*_`]/g, '').trim().toLowerCase())) : header[column];
    if (key === undefined) continue;
    for (const row of rows) out.push(row[key]);
  }
  return out;
}
