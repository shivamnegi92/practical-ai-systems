import {Desk} from "./app.js";
// Validate before asking; cancellation preserves the current in-memory workspace.
export function resumeWorkspace(current:Desk,raw:string,confirmReplace:()=>boolean):Desk {
  const restored=Desk.fromJSON(raw);
  if(current.documents.length && current.toJSON()!==restored.toJSON() && !confirmReplace()) return current;
  return restored;
}
