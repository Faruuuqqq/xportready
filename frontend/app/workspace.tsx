"use client";
import { useEffect, useRef, useState, useCallback, type FormEvent, type ReactNode } from "react";
import { api, json, projectPath, ApiError, type Answer, type Fields, type Kind, type Project, type ProjectInput, type Report, type Session, type Source, type Status, type View, type JobList, type Organization } from "../lib/api";

import DocumentJobs from "./document-jobs";
import AssessmentRuns from "./assessment-runs";
import ResearchAgent from "./research-agent";
import RegulationWatch from "./regulation-watch";
import OrganizationWorkspace from "./organization-workspace";
import Icon from "./icons";
import BrandMark from "./brand-mark";

const views: {id:View;label:string;symbol:string}[] = [
  {id:"overview",label:"Overview",symbol:"▦"},
  {id:"requirements",label:"Requirements",symbol:"☷"},
  {id:"documents",label:"Documents",symbol:"▤"},
  {id:"advisor",label:"AI Advisor",symbol:"✧"},
  {id:"agent",label:"Research agent",symbol:"◇"},
  {id:"assessments",label:"Assessments",symbol:"◇"},
  {id:"watch",label:"Regulation watch",symbol:"◉"},
  {id:"sources",label:"Source library",symbol:"◎"},
  {id:"organizations",label:"Organizations",symbol:"▣"},
];
const viewGroups=[{label:"Preparation",ids:["overview","requirements","documents"]},{label:"Intelligence",ids:["advisor","agent","assessments","watch","sources"]},{label:"Administration",ids:["organizations"]}];
const labels = {pending:"Pending",review:"Perlu review",documented:"Terdokumentasi",match:"Konsisten",mismatch:"Tidak cocok"};
const questions = ["Apakah kopi mentah kering membutuhkan sertifikat fitosanitari?", "Apa saja dokumen PEB?", "Siapa yang mengurus food import notification?", "Bagaimana menentukan HS code kopi?"];
const fieldLabels: Record<keyof Fields,string> = {exporter:"Eksportir",destination:"Tujuan",product:"Produk",net_weight_kg:"Berat bersih (kg)"};
const input = (data:FormData,key:string) => String(data.get(key)??"");
function Heading({eyebrow,title,subtitle,action}:{eyebrow:string;title:string;subtitle:string;action?:ReactNode}) {
  return <div className="heading"><div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p className="muted">{subtitle}</p></div>{action}</div>;
}
function Panel({children,className=""}:{children:ReactNode;className?:string}) {return <section className={"panel "+className}>{children}</section>}
function Pill({value}:{value:keyof typeof labels}) {return <span className={"pill "+value}>{labels[value]}</span>}
function SourceLink({source}:{source?:Source}) {
  if(!source) return <span className="muted">Sumber tidak tersedia</span>;
  let href:string;
  try {const url=new URL(source.url);if(url.protocol!=="https:")throw Error();href=url.href;} catch {return <span>{source.authority}</span>}
  return <a href={href} target="_blank" rel="noreferrer">{source.authority} ↗</a>;
}

export default function Workspace(){
  const [session,setSession]=useState<Session|null>(null);
  const [projects,setProjects]=useState<Project[]>([]);
  const [organizations,setOrganizations]=useState<Organization[]>([]);
  const [report,setReport]=useState<Report|null>(null);
  const [sources,setSources]=useState<Source[]>([]);
  const [view,setView]=useState<View>("overview");
  const [compact,setCompact]=useState(false);
  const [mobileNav,setMobileNav]=useState(false);
  const [requirementFilter,setRequirementFilter]=useState("all");
  const [asked,setAsked]=useState("");
  const [busy,setBusy]=useState(false);
  const inFlight=useRef(false);
  const [sourceQuery,setSourceQuery]=useState("");
  const [sourceCountry,setSourceCountry]=useState("");
  const [jobsEnabled,setJobsEnabled]=useState(false);
  const [jobRevision,setJobRevision]=useState(0);
  const onJobsAvailability=useCallback((enabled:boolean)=>setJobsEnabled(enabled),[]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [question,setQuestion]=useState("");
  const [jurisdiction,setJurisdiction]=useState("");
  const [topic,setTopic]=useState("");
  const [asOf,setAsOf]=useState("");
  const [answer,setAnswer]=useState<Answer|null>(null);
  const [authMode,setAuthMode]=useState<"login"|"register">("login");
  const modal=useRef<HTMLDialogElement>(null);
  const project=report?.project;
  const activeOrg=organizations.find(o=>o.id===project?.organization_id);
  const readOnly=!!project?.organization_id&&(!activeOrg||activeOrg.role==="viewer");
  const locked=session?.enabled&&!session.authenticated;
  const mismatchCount=report?.findings.filter(f=>f.severity==="mismatch").length??0;
  const pendingCount=project?.requirements.filter(r=>r.status==="pending").length??0;
  const reviewCount=project?.requirements.filter(r=>r.status==="review").length??0;
  const sourceById=(id:string)=>sources.find(s=>s.id===id);
  const visibleSources=sources.filter(s=>(!sourceCountry||s.jurisdiction===sourceCountry)&&[s.id,s.title,s.authority,s.topic,s.text].join(" ").toLowerCase().includes(sourceQuery.trim().toLowerCase()));
  function handleError(e:unknown){
    if(e instanceof ApiError && e.status===401 && session?.enabled){
      setSession({enabled:true,authenticated:false});setOrganizations([]);setProjects([]);setReport(null);setAnswer(null);
    }
    setError(e instanceof Error?e.message:"Terjadi kesalahan.");
  }
  async function getOrganizations(){
    try{return await api<Organization[]>("/organizations")}catch(e){if(e instanceof ApiError&&e.status===404)return [];throw e}
  }
  async function refresh(id?:string){
    const [list,orgs]=await Promise.all([api<Project[]>("/projects"),getOrganizations()]);
    const next=list.find(p=>p.id===id)||list[0];
    const updated=next?await api<Report>(projectPath(next.id)+"/report"):null;
    const jobState=next?await api<JobList>(projectPath(next.id)+"/document-jobs"):null;
    setOrganizations(orgs);setJobsEnabled(jobState?.enabled??false);setProjects(list);setReport(updated);
  }
  async function run(task:()=>Promise<void>){
    if(inFlight.current)return;inFlight.current=true;setBusy(true);setError("");
    try{await task()}catch(e){handleError(e)}finally{inFlight.current=false;setBusy(false)}
  }
  useEffect(()=>{
    let active=true;
    async function start(){
      try{
        const [s,src]=await Promise.all([api<Session>("/auth/session"),api<Source[]>("/sources")]);
        if(!active)return;setSession(s);setSources(src);
        if(!s.enabled||s.authenticated){
          const [list,orgs]=await Promise.all([api<Project[]>("/projects"),getOrganizations()]);
          const initial=list[0]?await api<Report>(projectPath(list[0].id)+"/report"):null;
          const jobState=list[0]?await api<JobList>(projectPath(list[0].id)+"/document-jobs"):null;
          if(active){setOrganizations(orgs);setJobsEnabled(jobState?.enabled??false);setProjects(list);setReport(initial)}
        }
      }catch(e){if(active)setError(e instanceof Error?e.message:"Gagal memuat workspace")}
      finally{if(active)setLoading(false)}
    }
    void start();return()=>{active=false};
  },[]);
  function authenticate(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const data=new FormData(e.currentTarget);
    void run(async()=>{const s=await api<Session>("/auth/"+authMode,json("POST",{email:input(data,"email"),password:input(data,"password")}));setSession(s);setView("overview");await refresh()});
  }
  function create(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const data=new FormData(e.currentTarget);
    const body:ProjectInput={name:input(data,"name"),roast:input(data,"roast") as ProjectInput["roast"],decaf:input(data,"decaf")==="true",dried:input(data,"dried") as ProjectInput["dried"],purpose:input(data,"purpose") as ProjectInput["purpose"],weight_kg:Number(input(data,"weight_kg"))};
    void run(async()=>{const oid=input(data,"organization_id");const p=await api<Project>("/projects"+(oid?"?organization_id="+encodeURIComponent(oid):""),json("POST",body));await refresh(p.id);modal.current?.close();setAnswer(null);setQuestion("");setView("overview")});
  }
  function openDemo(){
    void run(async()=>{
      const existing=projects.find(p=>p.demo===true);
      const p=existing??await api<Project>("/projects/demo",json("POST",{}));
      await refresh(p.id);setView("overview");setMobileNav(false);setAnswer(null);setQuestion("");setAsked("");
    });
  }
  function changeStatus(id:string,status:Status){
    if(!project)return;const pid=project.id;
    void run(async()=>{await api(projectPath(pid)+"/requirements/"+encodeURIComponent(id),json("PATCH",{status}));await refresh(pid)});
  }
  function upload(e:FormEvent<HTMLFormElement>,kind:Kind){
    e.preventDefault();const form=e.currentTarget;const data=new FormData(form);if(!project)return;const pid=project.id;
    void run(async()=>{if(jobsEnabled){await api(projectPath(pid)+"/document-jobs/"+kind,{method:"POST",body:data});setJobRevision(n=>n+1)}else{await api(projectPath(pid)+"/documents/"+kind,{method:"POST",body:data});await refresh(pid)}form.reset()});
  }
  function edit(e:FormEvent<HTMLFormElement>,kind:Kind){
    e.preventDefault();const data=new FormData(e.currentTarget);if(!project)return;const pid=project.id;
    void run(async()=>{const fields=Object.fromEntries(Object.keys(fieldLabels).map(k=>[k,input(data,k)]));await api(projectPath(pid)+"/documents/"+kind+"/fields",json("PUT",fields));await refresh(pid)});
  }
  function ask(e:FormEvent<HTMLFormElement>){
    e.preventDefault();if(!project)return;const pid=project.id;setAnswer(null);setAsked(question);
    void run(async()=>{setAnswer(await api<Answer>(projectPath(pid)+"/advisor",json("POST",{question,jurisdiction:jurisdiction||null,topic:topic||null,as_of:asOf||null})))});
  }
  function download(){
    if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
    const anchor=document.createElement("a");anchor.href=url;anchor.download="xportready-report.json";anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const selectProject=(id:string)=>void run(async()=>{setAnswer(null);setQuestion("");setJobsEnabled(false);await refresh(id)});
  const signOut=()=>void run(async()=>{await api("/auth/logout",json("POST",{}));setSession({enabled:true,authenticated:false});setOrganizations([]);setProjects([]);setReport(null);setAnswer(null);setQuestion("")});
  const changeView=(next:View)=>{setView(next);setMobileNav(false);setError("")};
  return <div className={"shell"+(compact?" compact":"")+(mobileNav?" nav-open":"")}>
    <a className="skip-link" href="#main-content">Lewati navigasi</a>
    <aside className="sidebar">
      <div className="brand"><span className="brandmark"><BrandMark/></span><div className="brand-word">XportReady<small>TRADE INTELLIGENCE</small></div><button className="nav-toggle" aria-label={mobileNav?"Tutup navigasi":"Buka navigasi"} aria-expanded={mobileNav} onClick={()=>setMobileNav(v=>!v)}><Icon name={mobileNav?"close":"menu"}/></button></div>
      <div className="workspace-select"><label htmlFor="project-select">EXPORT WORKSPACE</label><select id="project-select" disabled={busy||loading||!!locked} value={project?.id??""} onChange={e=>selectProject(e.target.value)}>{!projects.length&&<option value="">Belum ada proyek</option>}{projects.map(p=><option key={p.id} value={p.id}>{p.name}{p.organization_id?" · "+(organizations.find(o=>o.id===p.organization_id)?.name??"Organization"):""}</option>)}</select><button className="new" disabled={busy||loading||!!locked||!session} onClick={()=>modal.current?.showModal()}>＋ Proyek baru</button><button className="demo-button" disabled={busy||loading||!!locked||!session} onClick={openDemo}><Icon name="advisor" size={15}/> {projects.some(p=>p.demo)?"Buka demo":"Coba demo workspace"}</button></div>
      <nav aria-label="Workspace navigation">{viewGroups.filter(g=>g.label!=="Administration"||session?.authenticated).map(g=><div key={g.label} className="nav-group"><span className="nav-section">{g.label}</span>{views.filter(v=>g.ids.includes(v.id)).map(v=><button key={v.id} disabled={busy||loading||!!locked} aria-current={view===v.id?"page":undefined} className={view===v.id?"active":""} aria-label={v.label} title={v.label} onClick={()=>changeView(v.id)}><Icon name={v.id}/><span className="nav-text">{v.label}</span></button>)}</div>)}</nav>
      <div className="sidebar-footer"><a className="product-link" href="/demo">Demo tanpa akun <Icon name="arrow" size={13}/></a><a className="product-link" href="/welcome">Tentang XportReady <Icon name="arrow" size={13}/></a><span className="dot"/> Evidence-first prototype<small>Indonesia → Jepang · Kopi</small></div>
    </aside>
    <main id="main-content" tabIndex={-1}>
      <header className="top"><div className="breadcrumb"><button className="collapse-control" aria-label={compact?"Perluas sidebar":"Ringkas sidebar"} onClick={()=>setCompact(v=>!v)}><Icon name="menu"/></button><span>Workspace</span><span className="crumb-slash">/</span><strong>{views.find(v=>v.id===view)?.label}</strong></div><div className="account"><span>{session?.email??"Local workspace"}</span>{session?.authenticated&&<button className="ghost" disabled={busy} onClick={signOut}>Keluar</button>}<span className="tag release-label">Release candidate</span></div></header>
      <div className="content" aria-busy={busy||loading}>
        {error&&<div className="error" role="alert">{error}<button aria-label="Tutup pesan" onClick={()=>setError("")}>×</button></div>}
        {project?.demo&&!locked&&<div className="demo-banner"><Icon name="info"/><div><strong>Workspace demo · Data sintetis</strong><p>Contoh pengiriman 500 kg. Perbedaan berat sengaja dibuat untuk mendemonstrasikan validasi. Bukan data perusahaan atau izin ekspor.</p></div><button className="secondary" onClick={()=>changeView("documents")}>Lihat contoh</button></div>}
        {readOnly&&!locked&&<p className="notice">Workspace {activeOrg?.name??"organisasi"} · akses baca saja.</p>}
        {loading?<Panel><p role="status">Memuat workspace…</p></Panel>:!session?<Panel>Backend belum dapat dihubungi. Periksa konfigurasi API lalu muat ulang halaman.</Panel>:locked?<><Heading eyebrow="SECURE WORKSPACE" title={authMode==="login"?"Masuk ke XportReady":"Buat akun demo"} subtitle="Data proyek dipisahkan berdasarkan akun."/><Panel className="login"><form onSubmit={authenticate}><label>Email<input name="email" type="email" required maxLength={254} autoComplete="username"/></label><label>Password<input name="password" type="password" required minLength={12} maxLength={128} autoComplete={authMode==="login"?"current-password":"new-password"}/></label><button className="primary" disabled={busy}>{authMode==="login"?"Masuk":"Daftar"}</button></form><button className="ghost" disabled={busy} onClick={()=>setAuthMode(authMode==="login"?"register":"login")}>{authMode==="login"?"Belum punya akun? Daftar":"Sudah punya akun? Masuk"}</button></Panel></>:view==="organizations"?<><Heading eyebrow="TEAM WORKSPACE" title="Organizations" subtitle="Kelola tim, akses proyek bersama, dan audit aktivitas."/><OrganizationWorkspace organizations={organizations} onChanged={()=>refresh(project?.id)}/></>:view==="sources"?<>
          <Heading eyebrow="REGULATORY LIBRARY" title="Sumber regulasi" subtitle="Ringkasan sumber resmi yang dikurasi. Bukan database hukum lengkap."/><Panel className="library-controls"><div className="library-filter"><label>Cari sumber regulasi<input type="search" value={sourceQuery} onChange={e=>setSourceQuery(e.target.value)} placeholder="Cari ID, otoritas, topik atau kata kunci…"/></label><label>Filter yurisdiksi<select value={sourceCountry} onChange={e=>setSourceCountry(e.target.value)}><option value="">Semua yurisdiksi</option><option value="ID">Indonesia</option><option value="JP">Jepang</option></select></label></div><div className="panel-head"><p className="muted" role="status">{visibleSources.length} dari {sources.length} sumber</p><button className="ghost" onClick={()=>{setSourceQuery("");setSourceCountry("")}}>Reset filter</button></div></Panel>{!visibleSources.length&&<Panel className="empty"><h2>Tidak ada sumber yang cocok</h2><p>Coba ubah kata kunci atau yurisdiksi.</p></Panel>}<div className="source-grid">{visibleSources.map(s=><Panel key={s.id}><div className="inline"><span className="tag">{s.jurisdiction}</span><small>{s.id} · {s.topic}</small></div><h2>{s.title}</h2><p>{s.text}</p><small>Ditinjau {s.checked_on} · <SourceLink source={s}/></small></Panel>)}</div>
        </>:!project||!report?<><Heading eyebrow="GET STARTED" title="Rencanakan ekspor pertama" subtitle="Dari klasifikasi produk hingga pemeriksaan dokumen."/><Panel className="empty"><div className="empty-icon">↗</div><h2>Siapkan proyek ekspor kopi</h2><p>Mulai dari proyek baru atau jelajahi contoh pengiriman kopi sintetis yang siap diperiksa.</p><div className="empty-actions"><button className="primary" disabled={busy} onClick={openDemo}>Coba demo workspace</button><button className="secondary" disabled={busy} onClick={()=>modal.current?.showModal()}>Buat proyek baru →</button></div></Panel></>:view==="overview"?<>
          <Heading eyebrow="EXPORT PROJECT" title={project.name} subtitle="Ringkasan kesiapan dan langkah tindak lanjut." action={<span className="route">Indonesia <b>→</b> Japan</span>}/>
          <div className="project-summary"><div><span className="eyebrow">SHIPMENT WORKSPACE</span><h2>Indonesia <span className="route-arrow">→</span> Jepang</h2><p>{project.roast==="green"?"Green coffee":"Roasted coffee"} · {project.decaf?"Dekafeinasi":"Non-dekafeinasi"} · {project.weight_kg.toLocaleString("id-ID")} kg</p></div><div className="summary-actions"><button className="secondary" onClick={()=>changeView("documents")}><Icon name="documents"/> Periksa dokumen</button><button className="primary" onClick={()=>changeView("advisor")}><Icon name="advisor"/> Tanya advisor</button></div></div><div className="stats"><Panel className="metric-panel"><div className="metric-kicker"><span className="metric-symbol" aria-hidden="true">✓</span><small>Progres dokumentasi</small></div><strong className="metric">{report.progress}%</strong><progress aria-label="Progres dokumentasi" max={100} value={report.progress}/><small>Bukan probabilitas lolos ekspor</small></Panel><Panel className="metric-panel"><div className="metric-kicker"><span className="metric-symbol" aria-hidden="true">#</span><small>Kandidat HS Code</small></div><strong className="metric">{project.hs_code}</strong><small>Konfirmasi klasifikasi nasional</small></Panel><Panel className="metric-panel"><div className="metric-kicker"><span className="metric-symbol" aria-hidden="true">↗</span><small>Rencana berat bersih</small></div><strong className="metric">{project.weight_kg.toLocaleString("id-ID")} <em>kg</em></strong><small>{project.roast==="green"?"Green coffee":"Roasted coffee"}</small></Panel></div>
          <div className="workflow-strip"><div><small>Checklist pending</small><strong>{pendingCount}</strong></div><div><small>Perlu review</small><strong>{reviewCount}</strong></div><div><small>Dokumen tersedia</small><strong>{Object.keys(project.documents).length}/2</strong></div><div><small>Field tidak cocok</small><strong className={mismatchCount?"attention":""}>{mismatchCount}</strong></div></div><div className="two"><Panel><div className="panel-head"><h2>Prioritas persyaratan</h2><span className="tag">{report.open_requirements.length} terbuka</span></div>{report.open_requirements.slice(0,5).map(r=><div className="line" key={r.id}><div><strong>{r.label}</strong><small>{r.owner}</small></div><Pill value={r.status}/></div>)}{!report.open_requirements.length&&<p>Tidak ada item terbuka; verifikasi otoritas tetap diperlukan.</p>}<button className="secondary" onClick={()=>changeView("requirements")}>Buka checklist →</button></Panel><Panel><div className="panel-head"><h2>Document review</h2><span className="tag">{Object.keys(project.documents).length}/2</span></div>{report.findings.filter(f=>f.severity!=="match").map((f,i)=><div className="line" key={i}><span>{f.message}</span><Pill value={f.severity}/></div>)}{!report.findings.some(f=>f.severity!=="match")&&<p>Tidak ada selisih yang terdeteksi pada field yang telah diperiksa.</p>}<button className="secondary" onClick={()=>changeView("documents")}>Periksa dokumen →</button></Panel></div><p className="notice">{report.notice}</p><button className="primary" onClick={download}>Unduh laporan JSON</button>
        </>:view==="requirements"?<>
          <Heading eyebrow="PREPARATION CHECKLIST" title="Persyaratan ekspor" subtitle="Daftar terarah berdasarkan konteks produk dan sumber resmi." action={<span className="route">{report.progress}% terdokumentasi</span>}/><div className="filter-tabs" aria-label="Filter persyaratan">{[["all","Semua"],["pending","Pending"],["review","Perlu review"],["documented","Terdokumentasi"]].map(([id,label])=><button key={id} className={requirementFilter===id?"selected":""} aria-pressed={requirementFilter===id} onClick={()=>setRequirementFilter(id)}>{label}</button>)}</div><Panel>{!project.requirements.some(r=>requirementFilter==="all"||r.status===requirementFilter)&&<p className="muted">Tidak ada persyaratan dengan status ini.</p>}{project.requirements.filter(r=>requirementFilter==="all"||r.status===requirementFilter).map(r=><div className="line requirement" key={r.id}><div><h3>{r.label}</h3><small>{r.owner} · <SourceLink source={sourceById(r.source)}/></small><p>{r.detail}</p></div><select aria-label={"Status "+r.label} value={r.status} disabled={busy||readOnly} onChange={e=>changeStatus(r.id,e.target.value as Status)}>{(["pending","review","documented"] as Status[]).map(s=><option key={s} value={s}>{labels[s]}</option>)}</select></div>)}</Panel><p className="notice">Status ditandai pengguna, bukan persetujuan otoritas. Checklist belum mencakup seluruh kewajiban.</p>
        </>:view==="documents"?<>
          <Heading eyebrow="DOCUMENT INTELLIGENCE" title="Pemeriksaan dokumen" subtitle="Bandingkan data invoice dan packing list."/>{project.demo&&<Panel className="demo-files"><h2>Contoh dokumen sintetis</h2><p>Unduh fixture awal untuk mencoba upload, ekstraksi, atau koreksi. File contoh tetap sama meskipun field proyek sudah diedit.</p><div className="summary-actions"><a className="secondary" href={"/api"+projectPath(project.id)+"/demo-files/invoice"}>Invoice TXT</a><a className="secondary" href={"/api"+projectPath(project.id)+"/demo-files/packing"}>Packing list TXT</a></div></Panel>}<Panel className="comparison"><div className="panel-head"><h2>Perbandingan field</h2><span className="tag">{mismatchCount} tidak cocok</span></div><div className="table-scroll"><table><thead><tr><th>Field</th><th>Invoice</th><th>Packing list</th><th>Validasi</th></tr></thead><tbody>{(Object.keys(fieldLabels) as (keyof Fields)[]).map(k=>{const finding=report.findings.find(f=>f.field===k);return <tr key={k}><th>{fieldLabels[k]}</th><td>{project.documents.invoice?.fields[k]||"—"}</td><td>{project.documents.packing?.fields[k]||"—"}</td><td><Pill value={finding?.severity??"review"}/></td></tr>})}</tbody></table></div></Panel><div className="two">{(["invoice","packing"] as Kind[]).map(kind=>{const d=project.documents[kind];return <Panel key={kind}><h2>{kind==="invoice"?"Commercial invoice":"Packing list"}</h2><form className="upload" onSubmit={e=>upload(e,kind)}><label>PDF atau TXT<input aria-label={"File "+kind} name="file" type="file" accept=".pdf,.txt" disabled={readOnly} required/></label><button className="primary" disabled={busy||readOnly}>{jobsEnabled?"Unggah ke antrean":"Unggah & ekstrak"}</button></form>{d?<><small>{d.filename}</small><form key={JSON.stringify(d.fields)} onSubmit={e=>edit(e,kind)}>{(Object.keys(fieldLabels) as (keyof Fields)[]).map(k=><label key={k}>{fieldLabels[k]}<input name={k} defaultValue={d.fields[k]} readOnly={readOnly}/>{d.evidence?.[k]&&<small>{d.evidence[k]?.method==="manual"?"Koreksi manual":("Halaman "+d.evidence[k]?.page+" · "+d.evidence[k]?.method?.toUpperCase())}</small>}</label>)}<button className="secondary" disabled={busy||readOnly}>Simpan koreksi</button></form></>:<p className="muted">Belum ada dokumen.</p>}</Panel>})}</div><Panel><h2>Hasil validasi</h2>{report.findings.map((f,i)=><div className="line" key={i}><div><strong>{f.field}</strong><small>{f.message}</small></div><Pill value={f.severity}/></div>)}</Panel><DocumentJobs key={project.id} projectId={project.id} revision={jobRevision} onApplied={()=>refresh(project.id)} disabled={busy||readOnly} onAvailability={onJobsAvailability}/><p className="notice">Ekstraksi berbasis label terbatas. Periksa nilai terhadap dokumen asli. PDF scan memerlukan profil OCR opsional.</p>
        </>:view==="watch"?<><Heading eyebrow="REGULATORY MONITORING" title="Regulation watch" subtitle="Tinjau perubahan halaman sumber resmi. Perubahan belum dianggap aturan baru."/><RegulationWatch key={project.id} projectId={project.id} readOnly={readOnly}/></>:view==="agent"?<><Heading eyebrow="AGENTIC RESEARCH" title="Research agent" subtitle="Pilih alat baca untuk memeriksa bukti, persyaratan, dan temuan dokumen."/><ResearchAgent key={project.id} projectId={project.id}/></>:view==="assessments"?<><Heading eyebrow="COMPLIANCE WORKFLOW" title="Assessment & review" subtitle="Tinjau draf berbasis bukti dan gap analysis sebelum menggunakan laporan."/><AssessmentRuns key={project.id} projectId={project.id} readOnly={readOnly}/></>:<>
          <Heading eyebrow="REGULATORY INTELLIGENCE" title="AI Export Advisor" subtitle="Cari jawaban berdasarkan bukti regulasi yang terkurasi."/><div className="advisor-grid"><Panel className="advisor-compose"><div className="panel-head"><h2>Mulai riset</h2><span className="tag">Scoped evidence</span></div><div className="suggestions">{questions.map(q=><button className="secondary" key={q} disabled={busy} onClick={()=>setQuestion(q)}>{q}</button>)}</div><form onSubmit={ask}><div className="filter-grid"><label>Yurisdiksi<select value={jurisdiction} onChange={e=>setJurisdiction(e.target.value)}><option value="">Semua sumber</option><option value="ID">Indonesia</option><option value="JP">Japan</option></select></label><label>Topik<select value={topic} onChange={e=>setTopic(e.target.value)}><option value="">Semua topik</option>{["classification","customs","documents","food safety","plant quarantine"].map(t=><option key={t} value={t}>{t}</option>)}</select></label><label>Tanggal berlaku (opsional)<input type="date" value={asOf} onChange={e=>setAsOf(e.target.value)}/></label></div><p className="muted">Filter tanggal hanya menggunakan sumber dengan tanggal keberlakuan yang telah diverifikasi.</p><label>Pertanyaan<textarea value={question} onChange={e=>setQuestion(e.target.value)} required minLength={3} maxLength={1200} rows={3} placeholder="Tanyakan persyaratan ekspor kopi…"/></label><button className="primary" disabled={busy}>Cari bukti &amp; jawab →</button></form>{busy&&!answer&&<p role="status" className="muted">Memproses permintaan…</p>}</Panel><Panel className="advisor-result"><div className="panel-head"><h2>Jawaban &amp; bukti</h2><Icon name="sources"/></div>{!answer&&<div className="research-empty"><Icon name="advisor" size={32}/><h3>Mulai dengan pertanyaan</h3><p>Jawaban, mode retrieval, dan sumber resmi akan muncul di sini.</p></div>}{answer&&<div className="answer" aria-live="polite"><div className="question-bubble">{asked}</div><div className="inline"><span className="tag">{answer.mode==="llm"?"Gemini RAG":answer.mode==="abstain"?"Bukti tidak cukup":"Bukti terkait (bukan jawaban terverifikasi)"}</span><small>Retrieval: {answer.retrieval_mode??"lexical"}</small></div>{answer.provenance&&<p className="muted">Sumber dalam cakupan: {answer.provenance.eligible_sources}/{answer.provenance.corpus_sources} · Rerank: {answer.provenance.reranking}{answer.provenance.as_of?" · "+answer.provenance.as_of:""}</p>}{answer.mode==="abstain"&&<p className="notice" role="status">Sistem tidak memberikan jawaban substantif karena bukti belum cukup. Periksa sumber resmi atau konsultasikan dengan pihak berwenang.</p>}<p className="answer-text">{answer.answer}</p>{answer.sources.length>0&&<h3 className="evidence-heading">Sumber yang ditemukan ({answer.sources.length})</h3>}{answer.sources.map(s=><div className="citation" key={s.id}><strong>{s.id} · {s.title}</strong><p>{s.text}</p><small><SourceLink source={s}/> · {s.checked_on}</small></div>)}</div>}</Panel></div><p className="notice">Jawaban bukan nasihat hukum atau izin ekspor. Jangan masukkan informasi rahasia.</p>
        </>}
      </div><footer>Alat pendukung persiapan ekspor · Gunakan data sintetis · Konfirmasi sumber resmi sebelum pengiriman.</footer>
    </main>
    <dialog ref={modal} aria-labelledby="new-title" onCancel={e=>{if(inFlight.current)e.preventDefault()}}><form onSubmit={create}><div className="panel-head"><div><p className="eyebrow">NEW EXPORT PROJECT</p><h2 id="new-title">Rencanakan ekspor</h2></div><button type="button" className="ghost" aria-label="Tutup dialog" disabled={busy} onClick={()=>modal.current?.close()}>×</button></div>{session?.authenticated&&<label htmlFor="new-project-workspace">Workspace<select id="new-project-workspace" aria-label="Workspace" name="organization_id"><option value="">Personal workspace</option>{organizations.filter(o=>o.role!=="viewer").map(o=><option key={o.id} value={o.id}>{o.name}</option>)}</select></label>}<label>Nama proyek<input name="name" required maxLength={100} placeholder="Priangan Coffee — Japan"/></label><div className="two"><label>Bentuk kopi<select name="roast"><option value="green">Green coffee</option><option value="roasted">Roasted coffee</option></select></label><label>Dekafeinasi<select name="decaf"><option value="false">Tidak</option><option value="true">Ya</option></select></label><label>Dikeringkan?<select name="dried"><option value="unknown">Belum diketahui</option><option value="yes">Ya</option><option value="no">Tidak</option></select></label><label>Tujuan penggunaan<select name="purpose"><option value="business">Pangan / bisnis</option><option value="personal">Pribadi</option><option value="cultivation">Budidaya</option><option value="other">Lainnya</option></select></label></div><label>Berat bersih (kg)<input type="number" name="weight_kg" defaultValue={500} min="0.01" max="10000000" step="any" required/></label><p className="muted">Scope: kopi Indonesia → Jepang.</p>{error&&<p role="alert" className="error">{error}</p>}<button className="primary" disabled={busy}>Buat proyek →</button></form></dialog>
  </div>
}
