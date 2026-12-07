// Standalone parity port of ../app.py: rules only, never an SLM.
export const IMPORT_BYTES = 1048576;
export const STATE_BYTES = 8388608;
export const INTENTS = ["billing", "account", "technical", "abstain"] as const;
export const URGENCIES = ["low", "normal", "high", "abstain"] as const;
export const METHOD = "rules-baseline-v1 (not an SLM)";
export type Intent = typeof INTENTS[number];
export type Urgency = typeof URGENCIES[number];
type Labels = { intent: Intent; urgency: Urgency };
export type Prediction = Labels & { method: string; evidence: string[]; reason: string };
export type Ticket = Labels & { id: string; subject: string; body: string; prediction: Prediction; reviewed: boolean };
export type Audit = { seq: number; at: string; action: "import" | "review"; ticket_id: string;
  before: Labels | null; after: Labels; reason: string };
export type State = { version: 1; tickets: Ticket[]; audit: Audit[] };
const RULES: Record<string, string[]> = {
  billing: ["invoice", "refund", "payment", "charged", "billing"],
  account: ["password", "login", "signin", "account", "locked"],
  technical: ["crash", "error", "bug", "outage", "broken"],
};
const bytes = (raw: string) => new TextEncoder().encode(raw).length;
const object = (value: unknown): value is Record<string, any> => value !== null && typeof value === "object" && !Array.isArray(value);
const keys = (value: unknown, expected: string[]) => object(value) && Object.keys(value).sort().join("|") === [...expected].sort().join("|");
// Deep equality without property-order dependence (JSON state may come from Python).
function equal(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => equal(v, b[i]));
  return object(a) && object(b) && keys(a, Object.keys(b)) && Object.keys(a).every(k => equal(a[k], b[k]));
}
function bounded(value: unknown, limit: number, name: string, nonempty = true): asserts value is string {
  if (typeof value !== "string" || Array.from(value).length > limit || (nonempty && !value.trim()))
    throw Error(`${name} must be a string of 1–${limit} characters`);
}
function parse(raw: string, limit: number): unknown {
  if (typeof raw !== "string" || bytes(raw) > limit) throw Error(`JSON exceeds ${limit} UTF-8 bytes`);
  try { return JSON.parse(raw); } catch { throw Error("Malformed JSON"); }
}
export function run(text: string): Prediction {
  bounded(text, 4201, "text");
  const normalized = text.replace(/[A-Z]/g, c => c.toLowerCase()).replace(/[^a-z0-9]+/g, " ").trim();
  const padded = ` ${normalized} `;
  const contains = (word: string) => padded.includes(` ${word} `);
  const matches = Object.entries(RULES).map(([label, words]) => [label, words.filter(contains)] as const);
  const labels = matches.filter(([, words]) => words.length).map(([label]) => label);
  const negated = ["not", "never", "without"].some(contains);
  const intent = (labels.length === 1 && !negated ? labels[0] : "abstain") as Intent;
  const high = ["urgent", "outage", "breach", "blocked"].some(contains);
  const low = ["whenever", "no rush", "low priority"].some(contains);
  let urgency: Urgency = high && low ? "abstain" : high ? "high" : low ? "low" : "normal";
  if (intent === "abstain" && !high && !low) urgency = "abstain";
  return { intent, urgency, method: METHOD, evidence: matches.flatMap(([, words]) => words),
    reason: intent !== "abstain" ? "Single intent cue" : "Missing, conflicting or negated intent cues" };
}
export function emptyState(): State { return { version: 1, tickets: [], audit: [] }; }
function input(value: unknown): asserts value is { id: string; subject: string; body: string } {
  if (!keys(value, ["id", "subject", "body"])) throw Error("Each ticket requires exactly id, subject and body");
  const ticket = value as Record<string, unknown>;
  bounded(ticket.id, 64, "id"); bounded(ticket.subject, 200, "subject"); bounded(ticket.body, 4000, "body", false);
  if (ticket.id !== ticket.id.trim() || /[\x00-\x1f\x7f]/.test(ticket.id)) throw Error("IDs cannot contain control characters or edge whitespace");
}
function labels(value: unknown): value is Labels {
  return keys(value, ["intent", "urgency"]) && INTENTS.includes((value as Labels).intent) && URGENCIES.includes((value as Labels).urgency);
}
function current(ticket: Labels): Labels { return { intent: ticket.intent, urgency: ticket.urgency }; }
export function validateState(value: unknown): asserts value is State {
  if (!keys(value, ["version", "tickets", "audit"])) throw Error("Unsupported saved state");
  const state = value as State;
  if (state.version !== 1 || !Array.isArray(state.tickets) || state.tickets.length > 500 || !Array.isArray(state.audit) || state.audit.length > 5000)
    throw Error("Unsupported saved state or ticket/audit bounds exceeded");
  const ids = new Set<string>();
  for (const ticket of state.tickets) {
    if (!keys(ticket, ["id", "subject", "body", "intent", "urgency", "prediction", "reviewed"])) throw Error("Malformed stored ticket");
    input({ id: ticket.id, subject: ticket.subject, body: ticket.body });
    if (ids.has(ticket.id) || !labels(current(ticket)) || typeof ticket.reviewed !== "boolean") throw Error("Duplicate ID or invalid stored labels");
    ids.add(ticket.id);
    if (!equal(ticket.prediction, run(ticket.subject + "\n" + ticket.body))) throw Error("Stored baseline does not match rules version");
  }
  const latest = new Map<string, Labels>();
  const reviewed = new Set<string>();
  for (const [index, event] of state.audit.entries()) {
    if (!keys(event, ["seq", "at", "action", "ticket_id", "before", "after", "reason"]) || event.seq !== index + 1 ||
      !ids.has(event.ticket_id) || !["import", "review"].includes(event.action)) throw Error("Malformed audit event");
    bounded(event.at, 40, "audit timestamp"); bounded(event.reason, 500, "audit reason");
    if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(event.at) || !labels(event.after)) throw Error("Invalid audit values");
    if (event.action === "import") {
      const ticket = state.tickets.find(t => t.id === event.ticket_id)!;
      if (event.before !== null || latest.has(event.ticket_id) || !equal(event.after, current(ticket.prediction)))
        throw Error("Invalid baseline import audit");
    } else {
      if (!labels(event.before) || !equal(latest.get(event.ticket_id), event.before)) throw Error("Broken review audit chain");
      reviewed.add(event.ticket_id);
    }
    latest.set(event.ticket_id, event.after);
  }
  for (const ticket of state.tickets) {
    if (!equal(latest.get(ticket.id), current(ticket)) || ticket.reviewed !== reviewed.has(ticket.id)) throw Error("Saved labels disagree with audit");
  }
}
export function serialize(state: State): string {
  validateState(state);
  const raw = JSON.stringify(state, null, 2) + "\n";
  if (bytes(raw) > STATE_BYTES) throw Error("Saved state exceeds 8 MiB; export and clear before continuing");
  return raw;
}
export function restore(raw: string): State { const state = parse(raw, STATE_BYTES); validateState(state); return state; }
function append(state: State, action: Audit["action"], ticket: Ticket, before: Labels | null, reason: string) {
  state.audit.push({ seq: state.audit.length + 1, at: new Date().toISOString(), action,
    ticket_id: ticket.id, before, after: current(ticket), reason });
}
export function importTickets(state: State, raw: string): State {
  validateState(state);
  const batch = parse(raw, IMPORT_BYTES);
  if (!Array.isArray(batch) || !batch.length || batch.length + state.tickets.length > 500) throw Error("Import a nonempty array; maximum 500 total tickets");
  const result: State = JSON.parse(JSON.stringify(state));
  const ids = new Set(state.tickets.map(t => t.id));
  for (const source of batch) {
    input(source);
    if (ids.has(source.id)) throw Error(`Duplicate ID: ${source.id}`);
    ids.add(source.id);
    const prediction = run(source.subject + "\n" + source.body);
    const ticket = { ...source, prediction, ...current(prediction), reviewed: false };
    result.tickets.push(ticket);
    append(result, "import", ticket, null, "Imported; deterministic baseline applied");
  }
  serialize(result);
  return result;
}
export function review(state: State, id: string, intent: Intent, urgency: Urgency, reason: string): State {
  validateState(state); bounded(reason, 500, "Review reason");
  if (!labels({ intent, urgency })) throw Error("Unknown intent or urgency");
  const result: State = JSON.parse(JSON.stringify(state));
  const ticket = result.tickets.find(t => t.id === id);
  if (!ticket) throw Error("Ticket ID not found");
  const before = current(ticket);
  Object.assign(ticket, { intent, urgency, reviewed: true });
  append(result, "review", ticket, before, reason.trim());
  serialize(result);
  return result;
}
export function exportCSV(state: State): string {
  validateState(state);
  const fields = ["id", "subject", "body", "intent", "urgency", "reviewed"] as const;
  function cell(value: unknown) {
    let text = String(value);
    if (/^[\s\x00-\x1f]*[=+@-]/.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text;
    return '"' + text.replace(/"/g, '""') + '"';
  }
  return [fields.map(cell).join(","), ...state.tickets.map(t => fields.map(f => cell(t[f])).join(","))].join("\r\n") + "\r\n";
}
export const STORAGE_KEY = "support-triage-v1";
export function loadStorage(storage: Pick<Storage, "getItem">): { state: State; error: string } {
  try { const raw = storage.getItem(STORAGE_KEY); return { state: raw === null ? emptyState() : restore(raw), error: "" }; }
  catch { return { state: emptyState(), error: "Saved browser data is malformed or inaccessible. It was not overwritten. Export recovery data or explicitly clear before saving." }; }
}
export function saveStorage(storage: Pick<Storage, "setItem">, state: State): string {
  try { storage.setItem(STORAGE_KEY, serialize(state)); return ""; }
  catch { return "Could not save browser state (quota, blocked storage, or invalid data). Changes remain in this tab only: export JSON now."; }
}
