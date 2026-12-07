import { test } from "node:test";
import { strict as assert } from "node:assert";
import { Desk, parseDocuments } from "./app.js";
const docs = [
  {id:"billing.md",text:"The Pro subscription costs $8 per month.\n\nAnnual subscriptions receive a 20 percent discount."},
  {id:"accounts.md",text:"Password reset links expire after 30 minutes."},
];
test("import, ask, evidence, save and restore", () => {
  const desk = new Desk(docs);
  const answer = desk.ask("How much does the Pro subscription cost?");
  assert.equal(answer.abstained, false); assert.match(answer.text, /\$8/);
  const evidence = answer.evidence[0];
  assert.equal(docs[0].text.slice(evidence.start, evidence.end), evidence.text);
  assert.deepEqual(Desk.fromJSON(desk.toJSON()).history, desk.history);
});
test("empty, unsupported and sentence mismatch questions", () => {
  const desk = new Desk(docs);
  assert.equal(desk.ask("Does it support interstellar teleportation?").abstained, true);
  assert.equal(desk.ask("the and a").abstained, true);
  assert.throws(() => desk.ask(""));
  const mixed = new Desk([{id:"mixed",text:"Pro subscription exists. Dinosaur migration costs $99."}]);
  assert.equal(mixed.ask("What does Pro subscription migration cost?").abstained, true);
});
test("atomic validation, duplicates and prototype-safe IDs", () => {
  const desk = new Desk(docs); const before = desk.toJSON();
  for (const value of [[docs[0],docs[0]], [{id:"x",text:""}], [{id:"x",text:3}], {}]) {
    assert.throws(() => desk.importDocuments(value)); assert.equal(desk.toJSON(), before);
  }
  assert.throws(() => desk.importDocuments([docs[0]]));
  assert.throws(() => parseDocuments("broken"));
  assert.equal(new Desk([{id:"__proto__",text:"Password reset links expire in thirty minutes."}]).ask("When do password reset links expire?").abstained,false);
});
test("replacement clears stale history; corrupted saved answers rejected", () => {
  const desk = new Desk(docs); desk.ask("When do password reset links expire?");
  const data = JSON.parse(desk.toJSON()); data.history[0].text = "fabricated";
  assert.throws(() => Desk.fromJSON(JSON.stringify(data)));
  desk.importDocuments([{id:"new",text:"Support opens at nine."}], true);
  assert.equal(desk.history.length,0); assert.equal(desk.revision,2);
  assert.throws(() => Desk.fromJSON('{"version":999}'));
});
test("Python model-selection exports restore without invoking a model",()=>{
  const desk=new Desk(docs);const answer=desk.answer("When do password reset links expire?");
  const selected={...answer,mode:"local-model-passage-selection",model:"test-approved-id",selected_id:answer.evidence[0].id};
  const state=JSON.parse(desk.toJSON());state.history=[selected];
  assert.deepEqual(Desk.fromJSON(JSON.stringify(state)).history,[selected]);
});
test("unpunctuated lines preserve code-point evidence offsets",()=>{
  const desk=new Desk([{id:"unicode",text:"\u{1F600}\nPassword reset links expire after 30 minutes\nSupport opens daily"}]);
  const result=desk.ask("When do password reset links expire?");
  assert.equal(result.abstained,false);assert.equal(result.evidence[0].start,2);
  assert.deepEqual(Desk.fromJSON(desk.toJSON()).history,desk.history);
});
test("non-BMP passage limits count code points consistently with Python",()=>{
  const desk=new Desk([{id:"a",text:"\u{1F600}".repeat(1000)+" password reset."}]);
  assert.equal(desk.ask("password reset").abstained,false);
  assert.deepEqual(Desk.fromJSON(desk.toJSON()).history,desk.history);
});
test("history bounded; HTML retained only as inert text", () => {
  const desk = new Desk([{id:"x",text:"<script>alert(1)</script> Password reset links expire after 30 minutes."}]);
  for (let i=0;i<205;i++) desk.ask("When do password reset links expire?");
  assert.equal(desk.history.length,200);
  assert.match(desk.documents[0].text, /<script>/);
});
