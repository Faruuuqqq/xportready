export type Status = "pending" | "review" | "documented";
export type Kind = "invoice" | "packing";
export type View = "overview" | "requirements" | "documents" | "advisor" | "sources";
export type Source = {id:string;authority:string;title:string;url:string;jurisdiction:string;topic:string;text:string;checked_on:string;score?:number};
export type Requirement = {id:string;label:string;owner:string;source:string;detail:string;critical:boolean;status:Status};
export type Fields = {exporter:string;destination:string;product:string;net_weight_kg:string};
export type Evidence = {page:number|null;method:"text"|"ocr"|"manual";value:string};
export type Document = {filename:string;fields:Fields;note:string;evidence?:Partial<Record<keyof Fields,Evidence>>};
export type ProjectInput = {name:string;roast:"green"|"roasted";decaf:boolean;dried:"yes"|"no"|"unknown";purpose:"business"|"personal"|"cultivation"|"other";weight_kg:number};
export type Project = ProjectInput & {id:string;origin:string;destination:string;hs_code:string;requirements:Requirement[];documents:Partial<Record<Kind,Document>>};
export type Finding = {severity:"review"|"mismatch"|"match";field:string;message:string};
export type Report = {project:Project;progress:number;open_requirements:Requirement[];findings:Finding[];notice:string};
export type Session = {enabled:boolean;authenticated:boolean;email?:string};
export type Answer = {mode:"abstain"|"llm"|"extractive";retrieval_mode?:string;answer:string;sources:Source[];notice?:string};
export class ApiError extends Error {
  constructor(public status:number, message:string) { super(message); }
}
export async function api<T>(path:string, options:RequestInit = {}):Promise<T> {
  const response = await fetch("/api"+path,{...options,cache:"no-store",credentials:"same-origin"});
  const data = await response.json().catch(()=>null);
  if (!response.ok) throw new ApiError(response.status,typeof data?.detail==="string"?data.detail:"Request gagal ("+response.status+")");
  return data as T;
}
export function json(method:string, body:unknown):RequestInit {
  return {method,headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};
}
export const projectPath = (id:string) => "/projects/"+encodeURIComponent(id);

export type DocumentJob = {id:string;project_id:string;kind:Kind;filename:string;sha256:string;state:"queued"|"running"|"succeeded"|"failed"|"applied";attempt:number;result:Document|null;error:string|null;created_at:string;updated_at:string};
export type JobList = {enabled:boolean;jobs:DocumentJob[]};
