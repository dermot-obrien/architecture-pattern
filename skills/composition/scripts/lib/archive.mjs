// SPDX-License-Identifier: Apache-2.0
// Zero-dependency git-independent archive bundle helpers for decision packs:
//   - Deterministic standard ZIP writer (DEFLATE via node:zlib + IEEE CRC-32)
//   - Plaintext 64-character SHA-256 checksum sidecar (.sha256)
//   - Offline VERIFY.txt recipe requiring no git repository access

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i += 1) {
    let c = i;
    for (let k = 0; k < 8; k += 1) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    t[i] = c >>> 0;
  }
  return t;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i += 1) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** Deterministic PKZIP buffer from sorted [{name, data: Buffer}] entries (fixed DOS timestamp). */
export function buildZip(entries) {
  const sorted = [...entries].sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  const localParts = [];
  const centralParts = [];
  let offset = 0;
  // Fixed DOS date/time: 2026-01-01 00:00:00 so identical inputs yield identical SHA-256 bytes.
  const dosTime = 0;
  const dosDate = ((2026 - 1980) << 9) | (1 << 5) | 1;

  for (const entry of sorted) {
    const nameBuf = Buffer.from(entry.name.replace(/\\/g, '/'), 'utf8');
    const raw = Buffer.isBuffer(entry.data) ? entry.data : Buffer.from(entry.data, 'utf8');
    const comp = zlib.deflateRawSync(raw, {level: 9});
    const crc = crc32(raw);

    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0);
    lh.writeUInt16LE(20, 4);
    lh.writeUInt16LE(0x0800, 6); // UTF-8 flag
    lh.writeUInt16LE(8, 8);      // DEFLATE
    lh.writeUInt16LE(dosTime, 10);
    lh.writeUInt16LE(dosDate, 12);
    lh.writeUInt32LE(crc, 14);
    lh.writeUInt32LE(comp.length, 18);
    lh.writeUInt32LE(raw.length, 22);
    lh.writeUInt16LE(nameBuf.length, 26);
    lh.writeUInt16LE(0, 28);
    localParts.push(lh, nameBuf, comp);

    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0);
    ch.writeUInt16LE(20, 4);
    ch.writeUInt16LE(20, 6);
    ch.writeUInt16LE(0x0800, 8);
    ch.writeUInt16LE(8, 10);
    ch.writeUInt16LE(dosTime, 12);
    ch.writeUInt16LE(dosDate, 14);
    ch.writeUInt32LE(crc, 16);
    ch.writeUInt32LE(comp.length, 20);
    ch.writeUInt32LE(raw.length, 24);
    ch.writeUInt16LE(nameBuf.length, 28);
    ch.writeUInt16LE(0, 30);
    ch.writeUInt16LE(0, 32);
    ch.writeUInt16LE(0, 34);
    ch.writeUInt16LE(0, 36);
    ch.writeUInt32LE(0, 38);
    ch.writeUInt32LE(offset, 42);
    centralParts.push(ch, nameBuf);

    offset += lh.length + nameBuf.length + comp.length;
  }

  const centralBuf = Buffer.concat(centralParts);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(sorted.length, 8);
  eocd.writeUInt16LE(sorted.length, 10);
  eocd.writeUInt32LE(centralBuf.length, 12);
  eocd.writeUInt32LE(offset, 16);
  eocd.writeUInt16LE(0, 20);

  return Buffer.concat([...localParts, centralBuf, eocd]);
}

export const sha256Hex = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

/**
 * Build a deterministic, git-independent source snapshot ZIP for a composition lock:
 * VERIFY.txt, composition.lock.json, and every pinned source document on disk.
 */
export function buildSnapshotZip(root, lock) {
  const files = new Map();
  const lockJson = `${JSON.stringify(lock, null, 2)}\n`;
  files.set('composition.lock.json', Buffer.from(lockJson, 'utf8'));
  const fileHashes = {};
  for (const node of Object.values(lock.nodes || {})) {
    for (const doc of node.documents || []) {
      const p = String(doc.path || '').replace(/\\/g, '/');
      if (!p || files.has(p)) continue;
      const abs = path.join(root, p);
      if (!fs.existsSync(abs)) continue;
      const bytes = fs.readFileSync(abs);
      files.set(p, bytes);
      fileHashes[p] = sha256Hex(bytes);
    }
  }
  const verify = [
    'Auditable Decision Pack Frozen Source Snapshot',
    '==============================================',
    `Artefact           : ${lock.root?.id || ''} v${lock.root?.version || 'unversioned'}`,
    `Composition Digest : ${lock.root?.digest || ''}`,
    `Locked At          : ${lock.locked_at || ''}`,
    '',
    'Offline Verification (No Git Required)',
    '--------------------------------------',
    '1. Verify the decision pack PDF and this snapshot zip against the .sha256 sidecar.',
    '2. Extract this zip and compare any source file SHA-256 against the list below',
    '   and against composition.lock.json (also embedded in the PDF).',
    '',
    'Archived Source File SHA-256 Manifest',
    '-------------------------------------',
    ...Object.entries(fileHashes).sort(([a], [b]) => a.localeCompare(b)).map(([p, h]) => `${h}  ${p}`),
    '',
  ].join('\n');
  files.set('VERIFY.txt', Buffer.from(verify, 'utf8'));

  const zipBytes = buildZip([...files.entries()].map(([name, data]) => ({name, data})));
  return {zip: zipBytes, sha256: sha256Hex(zipBytes), fileCount: files.size, fileHashes};
}

/** Standard two-space SHA-256 sidecar text (`<sha256>  <filename>\n`). */
export function checksumSidecar(entries) {
  return `${entries.map(({sha256, name}) => `${sha256}  ${name}`).join('\n')}\n`;
}
