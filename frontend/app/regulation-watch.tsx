"use client";
import {useEffect,useState} from "react";
import {api,json,projectPath} from "../lib/api";
type CheckEntry={outcome:"baseline"|"changed"|"unchanged"|"failed";trigger:string;error_type:string|null;checked_at:string};
type SnapshotEntry={id:number;content_hash:string;observed_at:string;last_seen_at:string;previous_id:number|null;review_note:string|null;reviewed_at:string|null};
type WatchSource={check_history:CheckEntry[];snapshot_history:SnapshotEntry[];observation_id:number|null;last_check:{outcome:"baseline"|"changed"|"unchanged"|"failed";trigger:string;error_type:string|null;checked_at:string}|null;review:{note:string;reviewed_at:string}|null;url:string;source_ids:string[];authority:string;status:"not_checked"|"baseline"|"change_detected";observed_at:string|null;last_seen_at:string|null;content_hash?:string;diff:{operation:string;before:string;after:string}[]};
type Watch={enabled:boolean;sources:WatchSource[];notice?:string};
const labels={not_checked:"Belum diperiksa",baseline:"Baseline tercatat",change_detected:"Perubahan terdeteksi"};
export default function RegulationWatch({projectId,readOnly=false}:{projectId:string;readOnly?:boolean}){
  const [data,setData]=useState<Watch|null>(null);
  const [error,setError]=useState("");
  const [revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(true);
  const [notes,setNotes]=useState<Record<number,string>>({});
  const [saving,setSaving]=useState(false);
  useEffect(()=>{
    let live=true;setLoading(true);setError("");
    api<Watch>(projectPath(projectId)+"/regulation-watch").then(r=>{if(live)setData(r)}).catch(e=>{if(live)setError(e.message)}).finally(()=>{if(live)setLoading(false)});
    return()=>{live=false}
  },[projectId,revision]);
  async function acknowledge(s:WatchSource){
    if(readOnly||s.observation_id===null)return;
    setSaving(true);setError("");
    try{await api(projectPath(projectId)+"/regulation-watch/"+s.observation_id+"/review",json("POST",{note:notes[s.observation_id]}));setRevision(x=>x+1)}catch(e){setError(e instanceof Error?e.message:"Review gagal")}finally{setSaving(false)}
  }
  return <><section className="panel"><div className="panel-head"><div><h2>Observed official sources</h2><p className="muted">Pemeriksaan dijalankan operator melalui CLI atau scheduler opsional. Tombol refresh hanya membaca hasil tersimpan.</p></div><button className="secondary" disabled={loading} onClick={()=>setRevision(x=>x+1)}>Refresh</button></div><p className="notice">{data?.notice??"Perubahan halaman tidak otomatis mengubah checklist atau corpus RAG."}</p></section>
  {error&&<p className="error" role="alert">{error}</p>}
  {!!data?.sources.some(s=>s.status==="change_detected"&&!s.review)&&<section className="panel"><h2>Perubahan perlu ditinjau</h2><p>{data.sources.filter(s=>s.status==="change_detected"&&!s.review).length} sumber memiliki snapshot perubahan yang belum direview pada proyek ini.</p></section>}
  {loading&&!data?<section className="panel">Memuat observasi…</section>:data&&!data.enabled?<section className="panel">Regulation watch membutuhkan profil PostgreSQL.</section>:data?.sources.map(s=><section className="panel" key={s.url}><div className="panel-head"><div><h2>{s.authority}</h2><small>{s.source_ids.join(", ")}</small></div><span className={"job-state "+(s.status==="change_detected"?"queued":"")}>{labels[s.status]}</span></div>
  <p><a href={s.url.startsWith("https://")?s.url:undefined} target="_blank" rel="noreferrer">Buka sumber resmi ↗</a></p>
  <p className="muted">Snapshot terakhir: {s.observed_at?new Date(s.observed_at).toLocaleString("id-ID"):"—"} · Terakhir diperiksa: {s.last_seen_at?new Date(s.last_seen_at).toLocaleString("id-ID"):"—"}</p>
  {s.last_check&&<p className={s.last_check.outcome==="failed"?"error":"muted"}>Pemeriksaan terakhir: {s.last_check.outcome} · {s.last_check.trigger} · {new Date(s.last_check.checked_at).toLocaleString("id-ID")}{s.last_check.error_type?" · "+s.last_check.error_type+" (snapshot sukses sebelumnya tetap disimpan)":""}</p>}
  {s.content_hash&&<p className="muted">SHA-256: {s.content_hash.slice(0,16)}…</p>}
  {s.diff.length>0&&<details><summary>Preview perbedaan teks</summary>{s.diff.map((d,i)=><div className="watch-diff" key={i}><div><small>Sebelum</small><p>{d.before||"—"}</p></div><div><small>Sesudah</small><p>{d.after||"—"}</p></div></div>)}<p className="muted">Preview terbatas, bukan diff hukum lengkap.</p></details>}
  <details><summary>Riwayat pemeriksaan dan versi halaman</summary>
    <h3>10 pemeriksaan terakhir</h3>{!s.check_history?.length&&<p className="muted">Belum ada pemeriksaan tercatat.</p>}
    {s.check_history?.map((c,i)=><div className="line" key={i}><div><strong>{c.outcome}</strong><small>{c.trigger} · {new Date(c.checked_at).toLocaleString("id-ID")}</small></div>{c.error_type&&<span className="pill mismatch">{c.error_type}</span>}</div>)}
    <h3>10 snapshot terakhir</h3>{!s.snapshot_history?.length&&<p className="muted">Belum ada snapshot.</p>}
    {s.snapshot_history?.map(o=><div className="line" key={o.id}><div><strong>{o.previous_id?"Perubahan":"Baseline"} · #{o.id}</strong><small>{new Date(o.observed_at).toLocaleString("id-ID")} · {o.content_hash.slice(0,12)}…</small>{o.review_note&&<p>Review proyek: {o.review_note}</p>}</div></div>)}
  </details>
  {s.status==="change_detected"&&(s.review?<p><strong>Telah ditinjau:</strong> {s.review.note} · <small>{new Date(s.review.reviewed_at).toLocaleString("id-ID")}</small></p>:s.observation_id!==null&&<div><label className="review-label">Catatan review perubahan<textarea rows={2} readOnly={readOnly} maxLength={1500} value={notes[s.observation_id]??""} onChange={e=>setNotes(old=>({...old,[s.observation_id!]:e.target.value}))}/></label><button className="primary" disabled={saving||loading||readOnly||!notes[s.observation_id]?.trim()} onClick={()=>void acknowledge(s)}>Tandai telah ditinjau</button><p className="muted">Review tidak memperbarui corpus atau menetapkan keberlakuan hukum.</p></div>)}</section>)}</>
}
