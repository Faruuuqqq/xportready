"use client";
import {useEffect,useState} from "react";
import {api,json,projectPath,type AssessmentRun} from "../lib/api";
export default function AssessmentRuns({projectId,readOnly=false}:{projectId:string;readOnly?:boolean}){
  const [runs,setRuns]=useState<AssessmentRun[]>([]);
  const [enabled,setEnabled]=useState<boolean|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notes,setNotes]=useState<Record<string,string>>({});
  const path=projectPath(projectId)+"/assessments";
  async function refresh(){
    const response=await api<{enabled:boolean;runs:AssessmentRun[]}>(path);
    setEnabled(response.enabled);setRuns(response.runs);
  }
  useEffect(()=>{
    let active=true;
    api<{enabled:boolean;runs:AssessmentRun[]}>(path).then(r=>{if(active){setEnabled(r.enabled);setRuns(r.runs)}}).catch(e=>{if(active)setError(String(e.message??e))});
    return()=>{active=false};
  },[path]);
  async function action(task:()=>Promise<unknown>){
    setBusy(true);setError("");
    try{await task();await refresh()}catch(e){setError(e instanceof Error?e.message:"Operasi gagal")}finally{setBusy(false)}
  }
  function download(run:AssessmentRun){
    const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="xportready-assessment-"+run.id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <>
    {error&&<p className="error" role="alert">{error}</p>}
    {enabled===null?<section className="panel">Memuat assessment…</section>:!enabled?<section className="panel">Riwayat assessment membutuhkan profil PostgreSQL.</section>:<>
    <section className="panel"><div className="panel-head"><div><h2>Generate compliance draft</h2><p className="muted">LangGraph · curated evidence · deterministic gap analysis</p></div><button className="primary" disabled={busy||readOnly} onClick={()=>void action(()=>api(path,{method:"POST"}))}>Buat assessment</button></div><p className="notice">Review laporan bukan persetujuan ekspor. Sumber regulasi dan bukti dokumen masih perlu dikonfirmasi.</p></section>
    {!runs.length&&<section className="panel">Belum ada draf assessment.</section>}
    {runs.map(run=><section className="panel assessment" key={run.id}>
      <div className="panel-head"><div><h2>{run.result.project_name}</h2><small>{new Date(run.created_at).toLocaleString("id-ID")}</small></div><span className={"job-state "+(run.stale?"failed":run.state==="awaiting_review"?"queued":"applied")}>{run.stale?"Snapshot usang":run.state==="awaiting_review"?"Menunggu review":run.state==="reviewed"?"Telah direview":"Ditolak"}</span></div>
      <div className="assessment-metrics"><div><small>Kandidat HS</small><strong>{run.result.hs_code_candidate}</strong></div><div><small>Progres dokumentasi</small><strong>{run.result.documentation_progress}%</strong></div><div><small>Critical gaps</small><strong>{run.result.critical_gaps}</strong></div></div>
      <h3>Temuan dan tindak lanjut</h3>
      {run.result.gaps.map(g=><div className="line" key={g.id}><div><strong>{g.label}</strong><p>{g.reason}</p><small>{g.owner}{g.source_ids.length?" · "+g.source_ids.join(", "):""}</small></div><span className={"pill "+(g.severity==="critical"?"mismatch":"review")}>{g.severity==="critical"?"Critical":"Review"}</span></div>)}
      <details><summary>Sumber dan workflow trace</summary>{run.result.evidence.map(s=><p key={s.id}><a href={s.url.startsWith("https://")?s.url:undefined} target="_blank" rel="noreferrer">{s.id} · {s.authority}</a> · {s.title}</p>)}<p className="muted">{run.result.trace.join(" → ")}</p></details>
      <p className="notice">{run.result.notice}</p>
      {run.state==="awaiting_review"?<div><label className="review-label">Catatan review<textarea rows={2} readOnly={readOnly} maxLength={1500} value={notes[run.id]??""} onChange={e=>setNotes(old=>({...old,[run.id]:e.target.value}))}/></label><div className="job-actions"><button className="primary" disabled={busy||readOnly||run.stale||!notes[run.id]?.trim()} onClick={()=>void action(()=>api(path+"/"+run.id+"/review",json("POST",{decision:"reviewed",note:notes[run.id]})))}>Tandai telah direview</button><button className="secondary" disabled={busy||readOnly||!notes[run.id]?.trim()} onClick={()=>void action(()=>api(path+"/"+run.id+"/review",json("POST",{decision:"rejected",note:notes[run.id]})))}>Tolak draf</button></div></div>:<p><strong>Catatan review: </strong>{run.review_note}</p>}
      <button className="secondary" onClick={()=>download(run)}>Unduh snapshot JSON</button>
    </section>)}</>}
  </>
}
