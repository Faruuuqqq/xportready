"use client";
import {useEffect,useState} from "react";
import {api,json,projectPath,type DocumentJob,type JobList} from "../lib/api";

const labels={queued:"Dalam antrean",running:"Diproses",succeeded:"Siap diperiksa",failed:"Gagal",applied:"Diterapkan"};
export default function DocumentJobs({projectId,revision,onApplied,disabled,onAvailability}:{projectId:string;revision:number;onApplied:()=>Promise<void>;disabled:boolean;onAvailability:(enabled:boolean)=>void}){
  const [jobs,setJobs]=useState<DocumentJob[]>([]);
  const [enabled,setEnabled]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [pollError,setPollError]=useState("");
  const path=projectPath(projectId)+"/document-jobs";
  useEffect(()=>{
    let live=true;
    async function poll(){
      try{const data=await api<JobList>(path);if(live){setJobs(data.jobs);setEnabled(data.enabled);onAvailability(data.enabled);setPollError("")}}
      catch(e){if(live)setPollError(e instanceof Error?e.message:"Gagal memuat job")}
    }
    void poll();const interval=setInterval(poll,2500);
    return()=>{live=false;clearInterval(interval)}
  },[path,revision,onAvailability]);
  async function action(job:DocumentJob,name:"apply"|"retry"){
    setBusy(true);setError("");
    try{
      await api(path+"/"+encodeURIComponent(job.id)+"/"+name,json("POST",{}));
      if(name==="apply")await onApplied();
      const data=await api<JobList>(path);setJobs(data.jobs);
    }catch(e){setError(e instanceof Error?e.message:"Operasi gagal")}finally{setBusy(false)}
  }
  if(!enabled&&!error&&!pollError)return null;
  return <section className="panel jobs-panel"><div className="panel-head"><div><h2>Document processing</h2><p className="muted">Antrean, ekstraksi, dan persetujuan hasil dokumen.</p></div><span className="tag">Async worker</span></div>
    {(error||pollError)&&<p className="error" role="alert">{error||pollError}</p>}
    {!jobs.length&&<p className="muted">Belum ada pekerjaan dokumen.</p>}
    {jobs.map(j=><article className="job" key={j.id}><div className="panel-head"><div><strong>{j.filename}</strong><p className="muted">{j.kind==="invoice"?"Commercial invoice":"Packing list"} · Attempt {j.attempt}</p></div><span className={"job-state "+j.state}>{labels[j.state]}</span></div>
      {j.error&&<p className="error">{j.error}</p>}
      {j.result&&(j.state==="succeeded"||j.state==="applied")&&<div className="job-fields">{Object.entries(j.result.fields).map(([key,value])=><div key={key}><small>{key}</small><strong>{value||"Perlu review"}</strong></div>)}</div>}
      <div className="job-actions"><a className="secondary" href={"/api"+path+"/"+encodeURIComponent(j.id)+"/original"} download>Unduh asli</a>
      {j.state==="succeeded"&&<button disabled={disabled||busy} className="primary" onClick={()=>void action(j,"apply")}>Terapkan hasil ekstraksi</button>}
      {(j.state==="failed"||((j.state==="queued"||j.state==="running")&&Date.now()-Date.parse(j.updated_at)>300000))&&j.attempt<5&&<button disabled={disabled||busy} className="secondary" onClick={()=>void action(j,"retry")}>Ulangi pekerjaan</button>}</div>
    </article>)}
    <p className="muted">Hasil tidak mengubah data proyek sebelum diterapkan. Periksa sumber dan nilai terhadap dokumen asli.</p>
  </section>
}
