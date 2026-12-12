"use client";
import {useEffect,useState,type FormEvent} from "react";
import {api,json,type Organization,type OrganizationRole} from "../lib/api";
type Member={id:string;email:string;role:OrganizationRole;created_at:string};
type Audit={id:number;actor_id:string;action:string;target_id:string;details:Record<string,unknown>;created_at:string};
export default function OrganizationWorkspace({organizations,onChanged}:{organizations:Organization[];onChanged:()=>Promise<void>}){
  const [selected,setSelected]=useState("");
  const [members,setMembers]=useState<Member[]>([]);
  const [audit,setAudit]=useState<Audit[]>([]);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const org=organizations.find(o=>o.id===selected)||organizations[0];
  const canManage=org?.role==="owner"||org?.role==="admin";
  const path=org?"/organizations/"+encodeURIComponent(org.id):"";
  useEffect(()=>{
    let live=true;setMembers([]);setAudit([]);
    if(canManage&&path)Promise.all([api<Member[]>(path+"/members"),api<Audit[]>(path+"/audit")]).then(([m,a])=>{if(live){setMembers(m);setAudit(a)}}).catch(e=>{if(live)setError(e.message)});
    return()=>{live=false};
  },[path,canManage,revision]);
  async function action(task:()=>Promise<void>){
    setBusy(true);setError("");
    try{await task();await onChanged();setRevision(x=>x+1)}catch(e){setError(e instanceof Error?e.message:"Operasi gagal")}finally{setBusy(false)}
  }
  function create(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const f=e.currentTarget;const data=new FormData(f);
    void action(async()=>{const o=await api<Organization>("/organizations",json("POST",{name:String(data.get("name"))}));setSelected(o.id);f.reset()})
  }
  function saveMember(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const f=e.currentTarget;const data=new FormData(f);
    void action(async()=>{await api(path+"/members",json("PUT",{email:String(data.get("email")),role:String(data.get("role"))}));f.reset()})
  }
  return <>
    {error&&<p className="error" role="alert">{error}</p>}
    <section className="panel"><h2>Workspace perusahaan</h2><form onSubmit={create}><label>Nama organisasi<input name="name" required maxLength={100} placeholder="Priangan Coffee"/></label><button className="primary" disabled={busy}>Buat organisasi</button></form></section>
    {org&&<section className="panel"><h2>Organisasi aktif</h2><label className="review-label">Pilih organisasi<select value={org.id} disabled={busy} onChange={e=>{setSelected(e.target.value);setError("")}}>{organizations.map(o=><option key={o.id} value={o.id}>{o.name} · {o.role}</option>)}</select></label><p>Role: <strong>{org.role}</strong></p><p className="muted">Pilih workspace organisasi saat membuat proyek baru. Proyek personal tidak otomatis dibagikan.</p></section>}
    {org&&canManage&&<>
      <section className="panel"><h2>Team membership</h2><p className="notice">Tambahkan hanya akun demo yang sudah terdaftar dan diverifikasi secara manual. Ini bukan undangan email.</p><form onSubmit={saveMember}><label>Email akun demo<input name="email" type="email" required maxLength={254}/></label><label>Role<select name="role"><option value="viewer">Viewer</option><option value="editor">Editor</option>{org.role==="owner"&&<option value="admin">Admin</option>}</select></label><button className="primary" disabled={busy}>Tambah / ubah anggota</button></form>
      {members.map(m=><div className="line" key={m.id}><div><strong>{m.email}</strong><small>{m.role}</small></div>{m.role!=="owner"&&(org.role==="owner"||m.role!=="admin")&&<button className="secondary" disabled={busy} onClick={()=>{if(window.confirm("Cabut akses "+m.email+"?"))void action(async()=>{await api(path+"/members/"+encodeURIComponent(m.id),{method:"DELETE"})})}}>Cabut akses</button>}</div>)}</section>
      <section className="panel"><h2>Organization audit trail</h2><button className="secondary" disabled={busy} onClick={()=>setRevision(x=>x+1)}>Refresh audit</button>{!audit.length&&<p className="muted">Belum ada aktivitas.</p>}{audit.map(a=><div className="line" key={a.id}><div><strong>{a.action}</strong><small>{new Date(a.created_at).toLocaleString("id-ID")} · {members.find(m=>m.id===a.actor_id)?.email??a.actor_id}</small><small>Target: {a.target_id}</small><details><summary>Metadata</summary><pre>{JSON.stringify(a.details,null,2)}</pre></details></div></div>)}</section>
    </>}
  </>
}
