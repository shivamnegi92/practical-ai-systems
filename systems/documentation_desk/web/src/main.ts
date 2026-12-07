import { Desk, SAMPLE, parseDocuments } from "./app.js";
import {resumeWorkspace} from "./workspace.js";
const get=<T extends HTMLElement>(id:string)=>document.getElementById(id) as T;
let desk=new Desk();
const status=get<HTMLOutputElement>("status"), answer=get<HTMLDivElement>("answer");
const key="pas-documentation-desk-v1";
function report(message:string,error=false) {status.textContent=message;status.setAttribute("role",error?"alert":"status");}
function attempt(action:()=>void) {try {action();} catch(error) {report(error instanceof Error?error.message:String(error),true);}}
function line(tag:string,text:string,parent:HTMLElement) {const node=document.createElement(tag);node.textContent=text;parent.append(node);return node;}
function render() {
  get("count").textContent=`${desk.documents.length} documents · revision ${desk.revision} · ${desk.history.length} saved answers`;
  const docs=get("documents");docs.replaceChildren();
  for(const doc of desk.documents) line("li",`${doc.id} — ${doc.text.length.toLocaleString()} characters`,docs);
  const history=get("history");history.replaceChildren();
  for(const item of [...desk.history].reverse()) {
    const detail=document.createElement("details");line("summary",`${item.abstained?"Abstained":"Extracted"}: ${item.question}`,detail);
    line("p",item.text,detail);line("small",`Revision ${item.revision}; ${item.mode}`,detail);history.append(detail);
  }
  get<HTMLButtonElement>("ask").disabled=!desk.documents.length;
  get<HTMLButtonElement>("export").disabled=!desk.documents.length;
}
function showAnswer(result:ReturnType<Desk["ask"]>) {
  answer.replaceChildren();line("h3",result.abstained?"Abstained — review the retrieved passages":"Extracted answer",answer);
  line("p",result.text,answer);
  line("p","Lexical overlap is not factual verification. Conflicting or outdated documents can still produce a misleading answer.",answer);
  for(const hit of result.retrieved) {
    const detail=document.createElement("details");detail.open=true;
    line("summary",`${hit.document_id} · offsets ${hit.start}–${hit.end} · lexical coverage ${Math.round(hit.coverage*100)}%`,detail);
    line("blockquote",hit.text,detail);answer.append(detail);
  }
}
get("import-form").addEventListener("submit",event=>{event.preventDefault();attempt(()=>{
  const incoming=parseDocuments(get<HTMLTextAreaElement>("import-text").value);
  const replace=get<HTMLInputElement>("replace").checked;
  if(replace && desk.documents.length && !confirm("Replace current documents and clear the in-memory answer history? Saved browser copies remain until overwritten or forgotten.")) return;
  desk.importDocuments(incoming,replace);answer.replaceChildren();render();report(`Imported ${incoming.length} documents. History reset for the new corpus. Save explicitly to keep this revision.`);
});});
get("sample").addEventListener("click",()=>{get<HTMLTextAreaElement>("import-text").value=JSON.stringify(SAMPLE,null,2);report("Synthetic sample loaded into the import editor. Choose Import documents.");});
get<HTMLInputElement>("file").addEventListener("change",event=>{const file=(event.target as HTMLInputElement).files?.[0];if(!file)return;
  if(file.size>4000000){report("File exceeds 4 MB.",true);return;}
  file.text().then(text=>{get<HTMLTextAreaElement>("import-text").value=text;report("File read locally. Choose Import documents to validate it.");}).catch(()=>report("Could not read this file.",true));
});
get("ask-form").addEventListener("submit",event=>{event.preventDefault();attempt(()=>{showAnswer(desk.ask(get<HTMLInputElement>("question").value));render();report("Answer recorded in memory. Inspect the source passages before relying on it.");});});
get("save").addEventListener("click",()=>attempt(()=>{localStorage.setItem(key,desk.toJSON());report("Saved on this browser and origin. Anyone with access to this browser profile may read it.");}));
get("resume").addEventListener("click",()=>attempt(()=>{const raw=localStorage.getItem(key);if(!raw)throw Error("No saved workspace on this origin.");const restored=resumeWorkspace(desk,raw,()=>confirm("Replace your current in-memory workspace and answer history with the saved copy? Export unsaved work first."));if(restored===desk){report("Resume cancelled; current workspace preserved.");return;}desk=restored;answer.replaceChildren();render();report("Saved workspace validated and restored.");}));
get("forget").addEventListener("click",()=>attempt(()=>{if(confirm("Remove this desk's saved browser copy? In-memory documents stay open.")){localStorage.removeItem(key);report("Saved browser copy removed. In-memory workspace remains open.");}}));
get("clear").addEventListener("click",()=>{if(confirm("Clear the in-memory workspace? Saved browser copies and downloaded exports are not removed.")){desk=new Desk();answer.replaceChildren();render();report("In-memory workspace cleared.");}});
get("export").addEventListener("click",()=>attempt(()=>{
  const blob=new Blob([desk.toJSON()],{type:"application/json"}),url=URL.createObjectURL(blob),link=document.createElement("a");
  link.href=url;link.download="documentation-workspace.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);report("Workspace exported with documents, source evidence and answer history.");
}));
get("restore-form").addEventListener("submit",event=>{event.preventDefault();attempt(()=>{
  const next=Desk.fromJSON(get<HTMLTextAreaElement>("restore-text").value);
  if(desk.documents.length&&!confirm("Replace the in-memory workspace with this validated export?"))return;
  desk=next;answer.replaceChildren();render();report("Export restored after evidence verification. Browser storage was not changed.");
});});
render();
