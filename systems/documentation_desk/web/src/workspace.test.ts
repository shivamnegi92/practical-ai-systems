import {test} from "node:test";
import {strict as assert} from "node:assert";
import {readFileSync} from "node:fs";
import {Desk,SAMPLE} from "./app.js";
import {resumeWorkspace} from "./workspace.js";
test("resume never silently discards active workspace",()=>{
  const current=new Desk([{id:"unsaved",text:"Unsaved project notes contain a password reset policy."}]);
  const saved=new Desk(SAMPLE).toJSON();let asked=false;
  const result=resumeWorkspace(current,saved,()=>{asked=true;return false;});
  assert.equal(asked,true);assert.equal(result,current);
  assert.equal(resumeWorkspace(new Desk(),saved,()=>{throw Error("No prompt needed");}).documents.length,2);
  assert.throws(()=>resumeWorkspace(current,"broken",()=>true));
});
test("UI resume uses guarded replacement",()=>{
  assert.match(readFileSync("src/main.ts","utf8"),/resumeWorkspace\(desk,raw/);
});
