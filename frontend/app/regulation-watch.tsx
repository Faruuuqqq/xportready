"use client";
import {useEffect,useState} from "react";
import {api,projectPath} from "../lib/api";
type WatchSource={url:string;source_ids:string[];authority:string;status:"not_checked"|"baseline"|"change_detected";observed_at:string|null;last_seen_at:string|null;content_hash?:string;diff:{operation:string;before:string;after:string}[]};
type Watch={enabled:boolean;sources:WatchSource[];notice?:string};
const labels={not_checked:"Belum diperiksa",baseline:"Baseline tercatat",change_detected:"Perubahan terdeteksi"};
export default function RegulationWatch({projectId}:{projectId:string}){
  const [data,setData]=useState<Watch|null>(null);
  const [error,setError]=useState("");
  const [revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(true);
  useEffect(()=>{
    let live=true;setLoading(true);setError("");
    api<Watch>(projectPath(projectId)+"/regulation-watch").then(r=>{if(live)setData(r)}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});
    return()=>{live=false}
  },[projectId,revision]);
  return <><section className="panel"><div className="panel-head"><div><h2>Observed official sources</h2><p className="muted">Pemeriksaan dijalankan operator melalui CLI. Tombol refresh hanya membaca hasil tersimpan.</p></div><button className="secondary" disabled={loading} onClick={()=>setRevision(x=>x+1)}>Refresh</button></div><p className="notice">{data?.notice??"Perubahan halaman tidak otomatis mengubah checklist atau corpus RAG."}</p></section>
  {error&&<p className="error" role="alert">{error}</p>}
  {loading&&!data?<section className="panel">Memuat observasi…</section>:data&&!data.enabled?<section className="panel">Regulation watch membutuhkan profil PostgreSQL.</section>:data?.sources.map(s=><section className="panel" key={s.url}><div className="panel-head"><div><h2>{s.authority}</h2><small>{s.source_ids.join(", ")}</small></div><span className={"job-state "+(s.status==="change_detected"?"queued":"")}>{labels[s.status]}</span></div>
  <p><a href={s.url.startsWith("https://")?s.url:undefined} target="_blank" rel="noreferrer">Buka sumber resmi ↗</a></p>
  <p className="muted">Snapshot terakhir: {s.observed_at?new Date(s.observed_at).toLocaleString("id-ID"):"—"} · Terakhir diperiksa: {s.last_seen_at?new Date(s.last_seen_at).toLocaleString("id-ID"):"—"}</p>
  {s.content_hash&&<p className="muted">SHA-256: {s.content_hash.slice(0,16)}…</p>}
  {s.diff.length>0&&<details><summary>Preview perbedaan teks</summary>{s.diff.map((d,i)=><div className="watch-diff" key={i}><div><small>Sebelum</small><p>{d.before||"—"}</p></div><div><small>Sesudah</small><p>{d.after||"—"}</p></div></div>)}<p className="muted">Preview terbatas, bukan diff hukum lengkap.</p></details>}</section>)}</>
}
