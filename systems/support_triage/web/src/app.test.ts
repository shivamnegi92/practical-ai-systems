import { test } from "node:test";
import { strict as assert } from "node:assert";
import * as baseline from "./app.js";

// Namespace lookup makes the first red failure explain the missing behavior.
const api = baseline as unknown as Record<string, (...args: any[]) => any>;
const ticket = { id: "T1", subject: "Invoice question", body: "refund please" };
function ready() {
  assert.equal(typeof api.importTickets, "function", "atomic ticket importer must exist");
  return api.importTickets(api.emptyState(), JSON.stringify([ticket]));
}
test("atomic import validates malformed, duplicate, typed and bounded data", () => {
  const state = ready();
  assert.equal(state.tickets[0].intent, "billing");
  const before = JSON.stringify(state);
  for (const raw of ["oops", "{}", "[null]", '[{"id":3}]', JSON.stringify([ticket, ticket]),
    JSON.stringify([ticket]), JSON.stringify([{ ...ticket, body: 2 }]),
    JSON.stringify([{ ...ticket, subject: "x".repeat(201) }]), " ".repeat(1048577)]) {
    assert.throws(() => api.importTickets(state, raw));
    assert.equal(JSON.stringify(state), before);
  }
});
test("bounded classifier abstains on ambiguity, negation and OOD", () => {
  ready();
  for (const text of ["refund password", "hello there", "not a refund", "recharge my teleportation device"])
    assert.equal(api.run(text).intent, "abstain");
  assert.equal(api.run("password reset").intent, "account");
  assert.equal(api.run("outage everyone cannot use service").urgency, "high");
  assert.equal(api.run("invoice whenever no rush").urgency, "low");
  assert.equal(api.run("invoice urgent no rush").urgency, "abstain");
});
test("review preserves prediction, adds reasoned audit, roundtrips", () => {
  const state = ready();
  const changed = api.review(state, "T1", "account", "high", "Verified account issue");
  assert.equal(state.tickets[0].reviewed, false);
  assert.equal(changed.tickets[0].reviewed, true);
  assert.deepEqual(changed.audit.at(-1).before, { intent: "billing", urgency: "normal" });
  assert.equal(changed.audit.at(-1).reason, "Verified account issue");
  assert.deepEqual(api.restore(api.serialize(changed)), changed);
  for (const reason of ["", " "]) assert.throws(() => api.review(state, "T1", "account", "high", reason));
  assert.throws(() => api.review(state, "missing", "account", "high", "why"));
  for (const raw of ["{}", "{", JSON.stringify({ ...changed, version: 9 }),
    JSON.stringify({ ...changed, audit: [{}] })]) assert.throws(() => api.restore(raw));
});
test("JSON and spreadsheet-safe CSV exports", () => {
  ready();
  for (const prefix of ["=", "+", "-", "@", "\t=", "\r+", "  ="]) {
    const state = api.importTickets(api.emptyState(), JSON.stringify([{ ...ticket, subject: prefix + 'SUM(1,2)"\nhello' }]));
    assert.ok(api.exportCSV(state).includes('"\'' + prefix));
    assert.deepEqual(api.restore(api.serialize(state)), state);
  }
});
test("storage errors are surfaced without overwriting malformed data", () => {
  ready();
  const storage = { getItem: () => "broken", setItem: () => { throw Error("quota"); } };
  assert.match(api.loadStorage(storage).error, /stored|saved/i);
  assert.match(api.saveStorage(storage, api.emptyState()), /save|quota/i);
  assert.equal(api.loadStorage({ getItem: () => null }).state.tickets.length, 0);
});

test("shared Python evaluation fixtures produce identical metrics", async () => {
  const { readFile } = await import("node:fs/promises");
  const cases = JSON.parse(await readFile(new URL("../../eval/cases.json", import.meta.url), "utf8"));
  const results = JSON.parse(await readFile(new URL("../../eval/results.json", import.meta.url), "utf8"));
  const correct = cases.filter((c: any) => {
    const p = api.run(c.text); return p.intent === c.intent && p.urgency === c.urgency;
  }).length;
  assert.equal(Number((correct / cases.length).toFixed(4)), (results.metrics ?? results).joint_accuracy);
  assert.equal(correct, 12);
});
test("malformed audit field types reject safely", () => {
  const state = ready();
  for (const change of [{ ticket_id: [] }, { action: [] }, { seq: true }, { reason: null }, { at: 3 }]) {
    const bad = JSON.parse(JSON.stringify(state)); Object.assign(bad.audit[0], change);
    assert.throws(() => api.restore(JSON.stringify(bad)));
  }
});
test("storage roundtrip preserves full reviewed audit", () => {
  let saved: string | null = null;
  const storage = { getItem: () => saved, setItem: (_key: string, value: string) => { saved = value; } };
  const state = api.review(ready(), "T1", "account", "high", "Verified");
  assert.equal(api.saveStorage(storage, state), "");
  assert.deepEqual(api.loadStorage(storage).state, state);
});
test("audit tampering and total queue bounds reject atomically", () => {
  const state = ready();
  const before = JSON.stringify(state);
  for (const patch of [{ intent: "account" }, { reviewed: true }, { prediction: {} }]) {
    const bad = JSON.parse(before); Object.assign(bad.tickets[0], patch);
    assert.throws(() => api.restore(JSON.stringify(bad)));
  }
  const oversized = Array.from({ length: 501 }, (_, i) => ({ ...ticket, id: `T${i}` }));
  assert.throws(() => api.importTickets(state, JSON.stringify(oversized)));
  assert.equal(JSON.stringify(state), before);
});
test("accepted near-limit imports and reviews always export restorable JSON", () => {
  let state = api.emptyState();
  let nextId = 0;
  // Control characters expand sixfold in JSON: exercise serialized bytes, not text length.
  const batch = (count: number) => JSON.stringify(Array.from({ length: count }, () =>
    ({ id: `BOUND-${nextId++}`, subject: "Invoice", body: "\u0000".repeat(4000) })));
  for (let index = 0; index < 8; index++) state = api.importTickets(state, batch(40));
  while (true) {
    const before = api.serialize(state);
    try { state = api.importTickets(state, batch(1)); }
    catch (error) {
      assert.match(String(error), /8 MiB/);
      assert.equal(api.serialize(state), before);
      assert.deepEqual(api.restore(before), state);
      break;
    }
  }
  while (true) {
    const before = api.serialize(state);
    try { state = api.review(state, "BOUND-0", "billing", "normal", "\u{1f680}".repeat(500)); }
    catch (error) {
      assert.match(String(error), /8 MiB/);
      assert.equal(api.serialize(state), before);
      assert.deepEqual(api.restore(before), state);
      break;
    }
  }
});
