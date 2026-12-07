import { clearSaved, correct, exportCsv, exportJson, extract, FIELDS, importState, MAX_STATE, MAX_TEXT, resume, save, State } from './app.js';

const element = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const input = element<HTMLTextAreaElement>('text');
const message = element<HTMLOutputElement>('message');
let state: State | null = null;
let inputName = 'pasted.txt';
let rawFileText: string | null = null;
let dirty = false;
let loading = false;
const notify = (text: string) => { message.textContent = text; };
function attempt(action: () => void): void {
  try { action(); } catch (error) { notify(error instanceof Error ? error.message : 'Operation failed'); }
}
function needState(): State {
  if (!state) throw new Error('Extract or resume an invoice first');
  return state;
}
function replaceAllowed(): boolean {
  return !dirty || window.confirm('Replace current unsaved review? Export or save first to keep it.');
}
function render(): void {
  const fields = element<HTMLDivElement>('fields');
  fields.replaceChildren();
  for (const id of ['save', 'export-json', 'export-csv']) element<HTMLButtonElement>(id).disabled = !state;
  element('errors').textContent = state ? (state.errors.length ? `Needs review: ${state.errors.join(', ')}` : 'All fixed-schema validation checks pass. Still verify against the original invoice.') : 'No active review.';
  element('source').textContent = state?.source.text ?? '';
  element('audit').textContent = JSON.stringify(state?.audit ?? [], null, 2);
  if (!state) return;
  for (const field of FIELDS) {
    const data = state.fields[field];
    const article = document.createElement('article');
    if (state.errors.some(error => error.endsWith(`:${field}`))) article.className = 'issue';
    const heading = document.createElement('h3');
    heading.textContent = field.replace(/_/g, ' ');
    article.append(heading);
    const original = document.createElement('p');
    original.textContent = `Original: ${data.original_value ?? '(missing)'} · ${data.corrected ? 'Human-corrected' : 'Extracted, unreviewed'}`;
    article.append(original);
    const evidence = document.createElement('pre');
    evidence.textContent = data.evidence.length ? data.evidence.map(e => `[${e.start}, ${e.end}) ${JSON.stringify(e.snippet)}`).join('\n') : 'No original evidence. Any correction is reviewer-provided.';
    const evidenceLabel = document.createElement('p');
    evidenceLabel.textContent = 'Original evidence — Unicode code-point offsets, end-exclusive:';
    article.append(evidenceLabel, evidence);
    const form = document.createElement('form');
    const valueLabel = document.createElement('label');
    valueLabel.htmlFor = `value-${field}`;
    valueLabel.textContent = `Current ${field.replace(/_/g, ' ')}`;
    const value = document.createElement('input');
    value.id = valueLabel.htmlFor;
    value.value = data.value ?? '';
    value.required = true;
    const reasonLabel = document.createElement('label');
    reasonLabel.htmlFor = `reason-${field}`;
    reasonLabel.textContent = 'Reason for correction / conflict resolution';
    const reason = document.createElement('input');
    reason.id = reasonLabel.htmlFor;
    reason.required = true;
    reason.maxLength = 1000;
    const apply = document.createElement('button');
    apply.type = 'submit';
    apply.textContent = `Apply ${field.replace(/_/g, ' ')} correction`;
    form.append(valueLabel, value, reasonLabel, reason, apply);
    form.addEventListener('submit', event => {
      event.preventDefault();
      attempt(() => {
        state = correct(needState(), field, value.value, reason.value);
        dirty = true;
        render();
        element<HTMLInputElement>(`value-${field}`).focus();
        notify(`Applied ${field} correction. Original evidence retained. Not saved automatically.`);
      });
    });
    article.append(form);
    fields.append(article);
  }
}
function activate(next: State): void {
  state = next;
  dirty = true;
  render();
  element('review-heading').focus();
}
element('extract').addEventListener('click', () => attempt(() => {
  if (loading) throw new Error('Wait for file import to finish');
  if (!replaceAllowed()) return;
  activate(extract(rawFileText ?? input.value, inputName));
  notify('Extraction ready for review. Deterministic baseline, not SLM.');
}));
input.addEventListener('input', () => { inputName = 'pasted.txt'; rawFileText = null; });
async function readFile(file: File, limit: number): Promise<string> {
  if (file.size > limit * 4) throw new Error('File exceeds size limit');
  const buffer = await file.arrayBuffer();
  const text = new TextDecoder('utf-8', { fatal: true }).decode(buffer);
  if (Array.from(text).length > limit) throw new Error('File exceeds size limit');
  return text;
}
for (const [id, limit] of [['text-file', MAX_TEXT], ['state-file', MAX_STATE]] as const) {
  element<HTMLInputElement>(id).addEventListener('change', async event => {
    const control = event.target as HTMLInputElement;
    const file = control.files?.[0];
    if (!file || loading) return;
    loading = true;
    try {
      const raw = await readFile(file, limit);
      if (id === 'text-file') {
        input.value = raw;
        rawFileText = raw; // Textarea normalizes CRLF; retain untouched imported source until edited.
        inputName = file.name;
        notify('Text loaded. Choose Extract to start a new review.');
      } else {
        const next = importState(raw);
        if (replaceAllowed()) { activate(next); notify('JSON state imported and audit replay validated.'); }
      }
    } catch (error) { notify(error instanceof Error ? error.message : 'File import failed'); }
    finally { loading = false; control.value = ''; }
  });
}
element('save').addEventListener('click', () => attempt(() => {
  save(window.localStorage, needState());
  dirty = false;
  notify('Snapshot explicitly saved in this browser, unencrypted.');
}));
element('resume').addEventListener('click', () => attempt(() => {
  const next = resume(window.localStorage);
  if (replaceAllowed()) { activate(next); dirty = false; notify('Local snapshot resumed.'); }
}));
element('clear-saved').addEventListener('click', () => attempt(() => {
  if (!window.confirm('Delete the saved local snapshot? In-memory work and downloaded files remain.')) return;
  clearSaved(window.localStorage);
  notify('Local snapshot deleted. In-memory work and downloads are unchanged.');
}));
element('reset').addEventListener('click', () => {
  if (!replaceAllowed()) return;
  state = null;
  dirty = false;
  input.value = '';
  rawFileText = null;
  inputName = 'pasted.txt';
  render();
  notify('In-memory work discarded. Delete saved snapshot separately if needed.');
  input.focus();
});
function download(text: string, extension: string, type: string): void {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = `invoice-review.${extension}`;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notify(`Exported ${extension.toUpperCase()}; ${needState().errors.length} unresolved issue(s). Export is not approval.`);
}
element('export-json').addEventListener('click', () => attempt(() => download(exportJson(needState()), 'json', 'application/json')));
element('export-csv').addEventListener('click', () => attempt(() => download(exportCsv(needState()), 'csv', 'text/csv;charset=utf-8')));
window.addEventListener('beforeunload', event => {
  if (dirty) { event.preventDefault(); event.returnValue = ''; }
});
render();
