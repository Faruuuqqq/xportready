"use client";
import {useState,type FormEvent} from "react";
import {api,json,projectPath,type Source,type Finding,type Requirement} from "../lib/api";
type ToolResult=
  {tool:"search_regulations";result:{sources:Source[];retrieval_mode:string}}|
  {tool:"inspect_requirements";result:{requirements:Pick<Requirement,"id"|"label"|"owner"|"status"|"source">[]}}|
  {tool:"inspect_document_findings";result:{findings:Finding[]}};
type AgentRun={selection_mode:string;calls:{name:string;args:Record<string,string>}[];results:ToolResult[];trace:string[];notice:string};
export default function ResearchAgent({projectId}:{projectId:string}){
  const [question,setQuestion]=useState("");
  const [provider,setProvider]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [run,setRun]=useState<AgentRun|null>(null);
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setBusy(true);setError("");setRun(null);
    try{setRun(await api<AgentRun>(projectPath(projectId)+"/research-agent",json("POST",{question,use_provider:provider})))}
    catch(e){setError(e instanceof Error?e.message:"Agent gagal")}finally{setBusy(false)}
  }
  return <><section className="panel"><h2>Read-only research</h2><form onSubmit={submit}><label>Pertanyaan agent<textarea value={question} onChange={e=>setQuestion(e.target.value)} rows={4} minLength={3} maxLength={1200} required placeholder="Periksa kesiapan dokumen invoice dan persyaratan ekspor."/></label>
  <label className="agent-consent"><input type="checkbox" checked={provider} onChange={e=>setProvider(e.target.checked)}/> Gunakan Gemini untuk memilih tools (opsional)</label>
  <p className="muted">Jika diaktifkan, pertanyaan dan atribut produk non-identitas dikirim ke provider AI. Jangan masukkan informasi rahasia. Hasil tools tetap lokal.</p><button disabled={busy} className="primary">{busy?"Menjalankan tools…":"Jalankan agent"}</button></form></section>
  {error&&<p className="error" role="alert">{error}</p>}
  {run&&<section className="panel" aria-live="polite"><div className="panel-head"><h2>Research evidence</h2><span className="tag">{run.selection_mode}</span></div>
  <div className="agent-trace" aria-label="Execution trace">{run.trace.map((step,i)=><span key={i}><b>{String(i+1).padStart(2,"0")}</b>{step}</span>)}</div>
  {run.results.map(r=><article className="agent-result" key={r.tool}><h3>{r.tool.replaceAll("_"," ")}</h3>
  {r.tool==="search_regulations"?<><p className="muted">Retrieval: {r.result.retrieval_mode}</p>{r.result.sources.length===0&&<p>Bukti tidak cukup.</p>}{r.result.sources.map(s=><div className="citation" key={s.id}><strong>{s.id} · {s.title}</strong><p>{s.text}</p><a href={s.url.startsWith("https://")?s.url:undefined} target="_blank" rel="noreferrer">{s.authority} ↗</a></div>)}</>:r.tool==="inspect_requirements"?r.result.requirements.map(r=><div className="line" key={r.id}><div>{r.label}<small>{r.owner} · {r.source}</small></div><span className={"pill "+r.status}>{r.status}</span></div>):r.result.findings.map((f,i)=><div className="line" key={i}><div>{f.field}<small>{f.message}</small></div><span className={"pill "+f.severity}>{f.severity}</span></div>)}
  </article>)}<details><summary>Tool calls dan execution trace</summary><pre>{JSON.stringify(run.calls,null,2)}</pre><p>{run.trace.join(" → ")}</p></details><p className="notice">{run.notice}</p></section>}</>
}
