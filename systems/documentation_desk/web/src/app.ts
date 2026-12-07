// Standalone lexical baseline, matching app.py. Never sends document text anywhere.
export interface Doc { id: string; text: string }
export interface Passage { id: string; document_id: string; start: number; end: number; text: string }
export interface Hit extends Passage { score: number; coverage: number }
export interface Answer { question: string; text: string; abstained: boolean; evidence: Hit[]; retrieved: Hit[]; mode: string; revision: number; model?: string; selected_id?: string | null }
const length=(text:string)=>[...text].length;
const STOP = new Set("a an and are as at be by can do does for from has have how i in is it its much of on or our that the their this to was we what when where which who why will with you your".split(" "));
export const ABSTAIN = "I can't find a sufficiently matching passage in these documents.";
export const SAMPLE: Doc[] = [
  {id:"billing.md",text:"The Pro subscription costs $8 per month.\n\nAnnual subscriptions receive a 20 percent discount."},
  {id:"accounts.md",text:"Password reset links expire after 30 minutes."},
];
export function tokens(text: string): Set<string> {
  const result = new Set<string>();
  for (let word of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) {
    if (STOP.has(word)) continue;
    for (const suffix of ["ing","ed","es","s"]) {
      if (word.length > suffix.length + 2 && word.endsWith(suffix)) { word=word.slice(0,-suffix.length); break; }
    }
    result.add(word);
  }
  return result;
}
export function validateDocuments(value: unknown): Doc[] {
  if (!Array.isArray(value) || value.length<1 || value.length>50) throw Error("Import between 1 and 50 documents.");
  const ids=new Set<string>(); const result: Doc[]=[];
  for (const item of value) {
    if (!item || typeof item!=="object" || Array.isArray(item) || Object.keys(item).sort().join(",")!=="id,text") throw Error("Each document needs exactly id and text fields.");
    const {id,text}=item;
    if (typeof id!=="string" || !id.trim() || length(id)>120 || /[\x00-\x1f]/.test(id)) throw Error("Document IDs must be nonempty printable text up to 120 characters.");
    if (typeof text!=="string" || !text.trim() || length(text)>100000) throw Error("Each document needs nonempty text up to 100,000 characters.");
    if (ids.has(id)) throw Error(`Duplicate document ID: ${id}`);
    ids.add(id); result.push({id,text});
  }
  if (result.reduce((sum,doc)=>sum+length(doc.text),0)>500000) throw Error("Combined document text exceeds 500,000 characters.");
  return result;
}
export function parseDocuments(raw: string): Doc[] {
  if (raw.length>4000000) throw Error("Import exceeds 4 MB text limit.");
  let value: unknown; try { value=JSON.parse(raw); } catch { throw Error("Import must be a JSON array of {id, text} documents."); }
  return validateDocuments(value);
}
function passages(docs: Doc[]): Passage[] {
  const result: Passage[]=[];
  for (const doc of docs) for (const match of doc.text.matchAll(/[^\n.!?]+(?:[.!?]+|(?=\n|$))/g)) {
    const raw=match[0],text=raw.trim();
    if (text && length(text)<=2000) {
      const codeUnitStart=match.index!+raw.length-raw.trimStart().length;
      const start=[...doc.text.slice(0,codeUnitStart)].length;
      result.push({id:`${doc.id}#${start}`,document_id:doc.id,start,end:start+[...text].length,text});
    }
  }
  return result;
}
function canonical(value: unknown): string {
  if (Array.isArray(value)) return "["+value.map(canonical).join(",")+"]";
  if (value && typeof value==="object") return "{"+Object.keys(value).sort().map(key=>JSON.stringify(key)+":"+canonical((value as Record<string,unknown>)[key])).join(",")+"}";
  return JSON.stringify(value);
}
export class Desk {
  documents: Doc[]=[]; history: Answer[]=[]; revision=0; private candidates: Passage[]=[];
  constructor(documents?: Doc[]) { if (documents!==undefined) this.importDocuments(documents); }
  importDocuments(value: unknown,replace=false): void {
    const incoming=validateDocuments(value);
    const documents=validateDocuments(replace ? incoming : [...this.documents,...incoming]);
    const candidates=passages(documents);
    if (candidates.length>5000) throw Error("Too many sentences; use fewer than 5,000 passages.");
    this.documents=documents; this.candidates=candidates; this.history=[]; this.revision++;
  }
  answer(question: string): Answer {
    if (typeof question!=="string" || !question.trim() || length(question)>1000) throw Error("Ask a nonempty question up to 1,000 characters.");
    const query=tokens(question), indexed=this.candidates.map(p=>tokens(p.text));
    const frequencies=new Map([...query].map(word=>[word,indexed.filter(bag=>bag.has(word)).length]));
    const ranked: Hit[]=[];
    this.candidates.forEach((passage,index)=> {
      const shared=[...query].filter(word=>indexed[index].has(word));
      if (shared.length) ranked.push({...passage,score:shared.reduce((sum,word)=>sum+Math.log(1+(indexed.length+1)/((frequencies.get(word)??0)+1)),0),coverage:shared.length/query.size});
    });
    ranked.sort((a,b)=>b.score-a.score || (a.id<b.id?-1:a.id>b.id?1:0));
    const hits=ranked.slice(0,3).map(hit=>({...hit,score:Number(hit.score.toFixed(6)),coverage:Number(hit.coverage.toFixed(6))}));
    const accepted=!!hits.length && query.size>=2 && hits[0].coverage>=0.8 && [...query].filter(t=>tokens(hits[0].text).has(t)).length>=2;
    return {question:question.trim(),text:accepted?hits[0].text:ABSTAIN,abstained:!accepted,evidence:accepted?hits.slice(0,1):[],retrieved:hits,mode:"lexical-extractive-baseline",revision:this.revision};
  }
  ask(question: string): Answer { const answer=this.answer(question); this.history=[...this.history,answer].slice(-200); return answer; }
  toJSON(): string { return JSON.stringify({version:1,revision:this.revision,documents:this.documents,history:this.history},null,2); }
  static fromJSON(raw: string): Desk {
    if (typeof raw!=="string" || raw.length>12000000) throw Error("Saved workspace exceeds size limit.");
    let data; try {data=JSON.parse(raw);} catch {throw Error("Saved workspace is not valid JSON.");}
    if (!data || data.version!==1) throw Error("Unsupported workspace version.");
    if (!Number.isInteger(data.revision) || data.revision<0) throw Error("Invalid workspace revision.");
    if (!Array.isArray(data.documents)) throw Error("Invalid saved documents.");
    const desk=data.documents.length?new Desk(data.documents):new Desk();
    if (canonical(data.documents)!==canonical(desk.documents) || (data.documents.length && data.revision<1)) throw Error("Invalid saved documents.");
    desk.revision=data.revision;
    if (!Array.isArray(data.history) || data.history.length>200) throw Error("Invalid saved answer history.");
    for (const answer of data.history) {
      if(!answer) throw Error("Invalid saved answer.");
      let expected=desk.answer(answer.question);
      if(answer.mode==="local-model-passage-selection") {
        if(typeof answer.model!=="string"||!answer.model.trim()||length(answer.model)>200) throw Error("Invalid saved model ID.");
        const eligible=expected.retrieved.filter(hit=>hit.id===answer.selected_id && hit.coverage>=0.8);
        expected={...expected,mode:"local-model-passage-selection",model:answer.model,selected_id:eligible[0]?.id??null,text:eligible[0]?.text??ABSTAIN,evidence:eligible.slice(0,1),abstained:!eligible.length};
      }
      if(canonical(answer)!==canonical(expected)) throw Error("Saved answer failed evidence verification.");
    }
    desk.history=data.history; return desk;
  }
}
