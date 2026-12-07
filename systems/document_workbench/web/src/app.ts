// Offline fixed-schema deterministic baseline. No model or network calls.
export const FIELDS = ['vendor', 'invoice_number', 'invoice_date', 'subtotal', 'tax', 'total'] as const;
export type Field = typeof FIELDS[number];
export const MAX_TEXT = 200_000;
export const MAX_STATE = 4_000_000;
export const STORAGE_KEY = 'document-workbench-v1';
const MONEY_FIELDS: readonly string[] = ['subtotal', 'tax', 'total'];
const ENGINE = 'deterministic-regex-v1-not-slm';
export interface Evidence { start: number; end: number; snippet: string }
export interface FieldData { value: string | null; original_value: string | null; evidence: Evidence[]; corrected: boolean }
export interface Audit { sequence: number; field: Field; before: string | null; after: string; reason: string }
export interface State {
  version: number; schema: string; provenance: { engine: string; offset_unit: string };
  source: { name: string; text: string }; fields: Record<Field, FieldData>; audit: Audit[]; errors: string[];
}
const labels: Record<Field, string> = {
  vendor: 'Vendor', invoice_number: String.raw`Invoice(?:[ \t]+(?:No\.?|Number))?`,
  invoice_date: 'Date', subtotal: 'Subtotal', tax: 'Tax', total: 'Total',
};
const trim = (text: string) => text.replace(/^[ \t\r\n]+|[ \t\r\n]+$/g, '');
const length = (text: string) => Array.from(text).length;

function cents(value: string): number {
  const [whole, fraction] = value.split('.');
  return Number(whole) * 100 + Number(fraction);
}
function normalize(field: Field, raw: string): string {
  const value = trim(raw);
  if (MONEY_FIELDS.includes(field)) {
    if (!/^\$?[ \t]*(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})\.[0-9]{2}$/.test(value)) {
      throw new Error(`invalid:${field}`);
    }
    const clean = value.replace(/[$, \t]/g, '');
    const amount = cents(clean);
    if (amount > 99_999_999_999_999) throw new Error(`invalid:${field}`);
    return `${Math.floor(amount / 100)}.${String(amount % 100).padStart(2, '0')}`;
  }
  if (field === 'invoice_date') {
    const year = Number(value.slice(0, 4));
    const month = Number(value.slice(5, 7));
    const day = Number(value.slice(8, 10));
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    if (!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value) || year < 1 || month < 1 || month > 12 || day < 1 || day > days[month - 1]) {
      throw new Error('invalid:invoice_date');
    }
  }
  if (!value || length(value) > 500 || /[\x00-\x1f]/.test(value)) throw new Error(`invalid:${field}`);
  return value;
}
function candidate(field: Field, raw: string): string {
  try { return normalize(field, raw); } catch { return raw; }
}
export function extract(text: string, name = 'pasted.txt'): State {
  if (typeof text !== 'string' || length(text) > MAX_TEXT) throw new Error(`Input must be text of at most ${MAX_TEXT} code points`);
  if (typeof name !== 'string' || !name || length(name) > 500) throw new Error('Invalid source name');
  const fields = {} as Record<Field, FieldData>;
  for (const field of FIELDS) {
    const evidence: Evidence[] = [];
    let offset = 0;
    const pattern = new RegExp(`^[ \\t]*${labels[field]}:[ \\t]*([\\s\\S]*?)[ \\t\\r]*$`, 'i');
    for (const line of text.split('\n')) {
      const match = pattern.exec(line);
      if (match && match[1]) {
        // Full match ends at line end; locate capture by subtracting trailing spaces.
        const prefix = new RegExp(`^[ \\t]*${labels[field]}:[ \\t]*`, 'i').exec(line)![0];
        const start = offset + length(prefix);
        evidence.push({ start, end: start + length(match[1]), snippet: match[1] });
      }
      offset += length(line) + 1;
    }
    const value = evidence.length ? candidate(field, evidence[0].snippet) : null;
    fields[field] = { value, original_value: value, evidence, corrected: false };
  }
  const state: State = { version: 1, schema: 'invoice-v1',
    provenance: { engine: ENGINE, offset_unit: 'unicode-code-points' }, source: { name, text }, fields, audit: [], errors: [] };
  state.errors = validate(state);
  exportJson(state); // Reject evidence expansion before publishing a new state.
  return state;
}
export function validate(state: State): string[] {
  const errors: string[] = [];
  const money: Partial<Record<Field, number>> = {};
  for (const field of FIELDS) {
    const data = state.fields[field];
    if (data.value === null) errors.push(`missing:${field}`);
    else {
      try {
        const normalized = normalize(field, data.value);
        if (MONEY_FIELDS.includes(field)) money[field] = cents(normalized);
      } catch { errors.push(`invalid:${field}`); }
    }
    if (!data.corrected && new Set(data.evidence.map(e => candidate(field, e.snippet))).size > 1) errors.push(`conflict:${field}`);
  }
  if (money.subtotal !== undefined && money.tax !== undefined && money.total !== undefined && money.subtotal + money.tax !== money.total) errors.push('mismatch:total');
  return errors;
}
export function correct(state: State, field: string, value: string, reason: string): State {
  if (!FIELDS.includes(field as Field) || typeof value !== 'string') throw new Error('Unknown field or non-text correction');
  if (typeof reason !== 'string' || !trim(reason) || length(reason) > 1000) throw new Error('A correction reason (1–1000 characters) is required');
  if (state.audit.length >= 1000) throw new Error('Audit limit reached');
  const key = field as Field;
  const normalized = normalize(key, value);
  const result: State = JSON.parse(JSON.stringify(state));
  const data = result.fields[key];
  result.audit.push({ sequence: result.audit.length + 1, field: key, before: data.value, after: normalized, reason: trim(reason) });
  data.value = normalized;
  data.corrected = true;
  result.errors = validate(result);
  exportJson(result); // Transactional: original state survives size rejection.
  return result;
}
function canonical(value: unknown): string {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value !== null && typeof value === 'object') {
    return '{' + Object.entries(value).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0).map(([key, val]) => JSON.stringify(key) + ':' + canonical(val)).join(',') + '}';
  }
  return JSON.stringify(value);
}
export function importState(raw: string): State {
  try {
    if (typeof raw !== 'string' || length(raw) > MAX_STATE) throw new Error('State too large');
    const state = JSON.parse(raw);
    if (!state || state.version !== 1) throw new Error('Unsupported state version');
    let rebuilt = extract(state.source.text, state.source.name);
    if (!Array.isArray(state.audit) || state.audit.length > 1000) throw new Error('Invalid audit');
    for (const entry of state.audit) rebuilt = correct(rebuilt, entry.field, entry.after, entry.reason);
    if (canonical(rebuilt) !== canonical(state)) throw new Error('State does not match source and audit replay');
    return rebuilt;
  } catch (error) { throw new Error(`Invalid workbench state: ${error instanceof Error ? error.message : 'malformed'}`); }
}
export function exportJson(state: State): string {
  // Match Python ensure_ascii=True, counting surrogate pairs as two escapes.
  // This shared ASCII wire-size budget keeps acceptance identical across ports.
  const raw = JSON.stringify(state, null, 2).replace(/[\u007f-\uffff]/g,
    unit => '\\u' + unit.charCodeAt(0).toString(16).padStart(4, '0')) + '\n';
  if (raw.length > MAX_STATE) throw new Error('State too large: serialized JSON exceeds limit');
  return raw;
}
export function exportCsv(state: State): string {
  const quote = (value: string) => '"' + value.replace(/"/g, '""') + '"';
  const values = FIELDS.map(field => {
    let value = state.fields[field].value ?? '';
    const stripped = value.trimStart();
    if (/^[=+\-@]/.test(stripped)) value = "'" + stripped;
    return quote(value);
  });
  return FIELDS.join(',') + '\r\n' + values.join(',') + '\r\n';
}
export interface StorageLike {
  getItem(key: string): string | null; setItem(key: string, value: string): void; removeItem(key: string): void;
}
export function save(storage: StorageLike, state: State): void {
  try { storage.setItem(STORAGE_KEY, exportJson(state)); }
  catch { throw new Error('Could not save: browser storage unavailable or quota exceeded. Export JSON instead.'); }
}
export function resume(storage: StorageLike): State {
  let raw: string | null;
  try { raw = storage.getItem(STORAGE_KEY); } catch { throw new Error('Browser storage is unavailable'); }
  if (raw === null) throw new Error('No saved workbench state');
  return importState(raw);
}
export function clearSaved(storage: StorageLike): void {
  try { storage.removeItem(STORAGE_KEY); } catch { throw new Error('Could not clear browser storage'); }
}
