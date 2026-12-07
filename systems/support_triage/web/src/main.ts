import { emptyState, importTickets, review, serialize, restore, exportCSV, loadStorage, saveStorage,
  INTENTS, URGENCIES, IMPORT_BYTES, STATE_BYTES, STORAGE_KEY } from "./app.js";
import type { State, Intent, Urgency, Ticket } from "./app.js";

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const error = byId("error"), status = byId("status"), queue = byId("tickets");
let state: State = emptyState();
let protectedStorage = false;
let dirty = false;
function message(text: string, problem = "") { status.textContent = text; error.textContent = problem; }
function download(raw: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([raw], { type }));
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function persist(text: string) {
  let problem = "";
  if (protectedStorage) problem = "Existing saved data was not overwritten. Export this tab, then explicitly restore a backup or clear to enable saving.";
  else {
    try { problem = saveStorage(window.localStorage, state); }
    catch { problem = "Storage is blocked. This tab only: export JSON now."; }
  }
  dirty = Boolean(problem);
  message(text + (problem ? " — not saved" : " — saved on this browser"), problem);
}
function commit(next: State, text: string) { state = next; persist(text); render(); }
function element<K extends keyof HTMLElementTagNameMap>(tag: K, text = "") {
  const node = document.createElement(tag); node.textContent = text; return node;
}
function selectField(values: readonly string[], selected: string, caption: string, id: string) {
  const wrapper = element("div"), label = element("label", caption), select = element("select");
  label.htmlFor = id; select.id = id;
  for (const value of values) { const option = element("option", value); option.value = value; select.append(option); }
  select.value = selected; wrapper.append(label, select); return { wrapper, select };
}
function card(ticket: Ticket, index: number) {
  const article = element("article"); article.className = "ticket";
  const heading = element("h3", `${ticket.id} · ${ticket.subject}`); article.append(heading);
  const badge = element("span", `${ticket.intent} / ${ticket.urgency} · ${ticket.reviewed ? "human reviewed" : "needs review"}`);
  badge.className = "badge" + (ticket.intent === "abstain" || ticket.urgency === "abstain" ? " warn" : "");
  const body = element("p", ticket.body || "(No body)"); body.className = "body";
  article.append(badge, body, element("p", `Baseline (not an SLM): ${ticket.prediction.intent} / ${ticket.prediction.urgency}. ${ticket.prediction.reason}. Cues: ${ticket.prediction.evidence.join(", ") || "none"}.`));
  const form = element("form"); form.setAttribute("aria-label", `Review ${ticket.id}`);
  const grid = element("div"); grid.className = "review-grid";
  const intent = selectField(INTENTS, ticket.intent, "Correct intent", `intent-${index}`);
  const urgency = selectField(URGENCIES, ticket.urgency, "Correct urgency", `urgency-${index}`);
  grid.append(intent.wrapper, urgency.wrapper);
  const label = element("label", "Review reason (required, max 500 characters)");
  const reason = element("textarea"); reason.id = `reason-${index}`; reason.rows = 2; reason.maxLength = 500; reason.required = true; label.htmlFor = reason.id;
  const save = element("button", "Save human review"); save.type = "submit";
  form.append(grid, label, reason, save);
  form.addEventListener("submit", event => {
    event.preventDefault();
    try {
      commit(review(state, ticket.id, intent.select.value as Intent, urgency.select.value as Urgency, reason.value), `Review recorded for ${ticket.id}`);
      byId<HTMLTextAreaElement>(`reason-${index}`).focus();
    } catch (problem) { message("Review not recorded", String(problem)); }
  });
  const history = element("details"), summary = element("summary", "Audit history & original baseline");
  const audit = element("pre", JSON.stringify({ prediction: ticket.prediction, audit: state.audit.filter(e => e.ticket_id === ticket.id) }, null, 2));
  history.append(summary, audit); article.append(form, history); return article;
}
function render() {
  queue.replaceChildren();
  byId("counts").textContent = `${state.tickets.length} tickets · ${state.tickets.filter(t => !t.reviewed).length} unreviewed`;
  if (!state.tickets.length) { const empty = element("p", "Your queue is clear. Import a ticket array to begin."); empty.className = "empty"; queue.append(empty); }
  state.tickets.forEach((ticket, index) => queue.append(card(ticket, index)));
}
byId("import-form").addEventListener("submit", event => {
  event.preventDefault();
  try { commit(importTickets(state, byId<HTMLTextAreaElement>("ticket-json").value), "Ticket batch imported and baseline classified"); }
  catch (problem) { message("Import rejected; workspace unchanged", String(problem)); }
});
byId("ticket-file").addEventListener("change", async event => {
  const control = event.target as HTMLInputElement;
  try {
    const file = control.files?.[0]; if (!file) return;
    if (file.size > IMPORT_BYTES) throw Error("Ticket import exceeds 1 MiB");
    const raw = await file.text();
    commit(importTickets(state, raw), "Ticket file imported and baseline classified");
  } catch (problem) { message("File import rejected; workspace unchanged", String(problem)); }
  finally { control.value = ""; }
});
byId("backup-file").addEventListener("change", async event => {
  const control = event.target as HTMLInputElement;
  try {
    const file = control.files?.[0]; if (!file) return;
    if (file.size > STATE_BYTES) throw Error("Backup exceeds 8 MiB");
    const next = restore(await file.text());
    if (!window.confirm("Replace current workspace and saved data with this validated backup? Export current work first.")) return;
    protectedStorage = false; commit(next, "Backup restored");
  } catch (problem) { message("Restore rejected; workspace unchanged", String(problem)); }
  finally { control.value = ""; }
});
byId("export-json").addEventListener("click", () => {
  try { download(serialize(state), "triage-backup.json", "application/json"); message("JSON backup downloaded; keep it private", error.textContent || ""); }
  catch (problem) { message("Export failed", String(problem)); }
});
byId("export-csv").addEventListener("click", () => {
  try { download(exportCSV(state), "triage-tickets.csv", "text/csv;charset=utf-8"); message("Spreadsheet-safe CSV downloaded (full audit is in JSON)", error.textContent || ""); }
  catch (problem) { message("Export failed", String(problem)); }
});
byId("recovery").addEventListener("click", () => {
  try { download(window.localStorage.getItem(STORAGE_KEY) ?? "", "triage-raw-recovery.txt", "text/plain"); message("Raw saved data downloaded", error.textContent || ""); }
  catch { message("Recovery unavailable", "Browser storage cannot be read. Export current tab JSON instead."); }
});
byId("clear").addEventListener("click", () => {
  if (!window.confirm("Permanently clear all tickets and audit history in this browser workspace? Download a JSON backup first. This cannot be undone.")) return;
  try {
    window.localStorage.removeItem(STORAGE_KEY); state = emptyState(); protectedStorage = false; dirty = false;
    byId<HTMLTextAreaElement>("ticket-json").value = ""; render(); message("Workspace and saved data cleared");
  } catch { message("Clear failed; workspace retained", "Browser storage could not be cleared. Use browser site-data settings."); }
});
window.addEventListener("beforeunload", event => { if (dirty) { event.preventDefault(); event.returnValue = ""; } });
window.addEventListener("storage", event => {
  if (event.key === STORAGE_KEY || event.key === null) {
    protectedStorage = true; dirty = true;
    message("Another tab changed saved data", "This tab will not overwrite it. Export work, then reload or explicitly restore a backup.");
  }
});
try {
  const loaded = loadStorage(window.localStorage); state = loaded.state; protectedStorage = Boolean(loaded.error);
  message("Local workspace ready", loaded.error);
} catch { protectedStorage = true; message("Temporary workspace ready", "Storage unavailable. Export JSON to keep your work."); }
render();
