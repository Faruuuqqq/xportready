"use client";
import Link from "next/link";
import {useState} from "react";
import Icon from "../icons";
import BrandMark from "../brand-mark";
import source from "./sample-source.json";

const portfolioOnly=process.env.NEXT_PUBLIC_PORTFOLIO_ONLY==="true";
const requirements=["Konfirmasi klasifikasi HS","Konfirmasi prosedur PEB","Commercial invoice","Packing list","Koordinasi food import notification","Konfirmasi persyaratan keamanan pangan","Konfirmasi karantina tumbuhan"];
const steps=[["overview","Overview"],["documents","Documents"],["requirements","Checklist"],["advisor","Evidence"],["assessments","Review"]];
export default function PublicDemo(){
 const [step,setStep]=useState(0);
 const [weight,setWeight]=useState("480");
 const [checked,setChecked]=useState([false,false,true,false,false,false,false]);
 const [question,setQuestion]=useState("documents");
 const [showEvidence,setShowEvidence]=useState(false);
 const valid=/^\d+(\.\d+)?$/.test(weight)&&Number.isFinite(Number(weight))&&Number(weight)>0&&Number(weight)<=10000000;
 const matched=valid&&Number(weight)===500;
 const progress=Math.round(checked.filter(Boolean).length/requirements.length*100);
 function reset(){setWeight("480");setChecked([false,false,true,false,false,false,false]);setQuestion("documents");setShowEvidence(false);setStep(0)}
 return <div className="welcome demo-public">
  <header className="welcome-nav"><Link href="/welcome" className="welcome-brand"><span className="brandmark"><BrandMark/></span>XportReady</Link><nav aria-label="Demo navigation"><Link className="secondary" href="/welcome">Tentang produk</Link>{portfolioOnly?<a className="primary" href="https://github.com/Faruuuqqq/xportready">Source code</a>:<Link className="primary" href="/">Workspace asli</Link>}</nav></header>
  <main className="public-demo-main">
   <div className="demo-banner"><Icon name="info"/><div><strong>Demo interaktif · tanpa akun</strong><p>Simulasi browser dengan data sintetis. Tidak memanggil API, tidak menyimpan proyek, tidak menjalankan model AI, dan bukan penilaian hukum.</p></div><button className="secondary" onClick={reset}>Reset demo</button></div>
   <div className="heading"><div><p className="eyebrow">GUIDED PRODUCT TOUR</p><h1>Priangan Coffee · Japan</h1><p className="muted">Indonesia → Jepang · Green coffee · 500 kg</p></div><span className="route">Skenario sintetis</span></div>
   <div className="tour-layout"><nav aria-label="Tahapan demo" className="tour-steps">{steps.map(([id,name],i)=><button key={id} aria-current={step===i?"step":undefined} onClick={()=>setStep(i)} className={step===i?"selected":""}><Icon name={id}/><span>{name}</span><small>0{i+1}</small></button>)}</nav>
   <section className="tour-body">
   {step===0&&<><div className="stats"><section className="panel"><small>Kandidat HS</small><strong className="metric">0901.11</strong><small>Perlu konfirmasi</small></section><section className="panel"><small>Progres dokumentasi</small><strong className="metric">{progress}%</strong><progress aria-label="Progres demo" value={progress} max={100}/></section><section className="panel"><small>Validasi berat</small><strong className="metric">{matched?"Sama":valid?"Selisih":"Review"}</strong><small>Invoice vs packing list</small></section></div><section className="panel"><h2>Mulai dari perbedaan dokumen</h2><p>Invoice mencatat 500 kg, sedangkan packing list awal mencatat 480 kg. Periksa perbedaan, lalu tandai checklist dan baca contoh bukti.</p></section></>}
   {step===1&&<section className="panel comparison"><h2>Bandingkan dokumen</h2><p>Ubah berat packing list untuk melihat validasi aritmetika lokal.</p><div className="two demo-documents"><div><small>COMMERCIAL INVOICE</small><h3>500 kg</h3><p>Demo Coffee · Japan · Arabica green coffee</p></div><div><small>PACKING LIST</small><label>Berat packing list (kg)<input value={weight} onChange={e=>setWeight(e.target.value)} inputMode="decimal" maxLength={20}/></label><p>Demo Coffee · Japan · Arabica green coffee</p></div></div><div role="status" className={matched?"demo-banner":"notice"}>{!valid?"Masukkan berat positif yang valid.":matched?"Berat konsisten: 500 kg pada kedua dokumen.":"Selisih berat: "+Math.abs(500-Number(weight)).toLocaleString("id-ID",{maximumFractionDigits:6})+" kg. Perlu konfirmasi."}</div><button className="secondary" onClick={()=>setWeight("500")}>Samakan berat menjadi 500 kg</button><p className="muted">Koreksi ini hanya mengubah simulasi, bukan dokumen asli atau checklist.</p></section>}
   {step===2&&<section className="panel"><div className="panel-head"><h2>Checklist persiapan</h2><span className="tag">{progress}% terdokumentasi</span></div><progress aria-label="Progres demo" value={progress} max={100}/>{requirements.map((r,i)=><label className="tour-check" key={r}><input type="checkbox" checked={checked[i]} onChange={e=>setChecked(v=>v.map((c,j)=>j===i?e.target.checked:c))}/><span>{r}</span><small>{checked[i]?"Terdokumentasi":"Belum"}</small></label>)}<p className="notice">Status ditandai manual. Progres bukan probabilitas lolos ekspor.</p></section>}
   {step===3&&<section className="panel"><h2>Contoh evidence-first advisor</h2><p>Pilih salah satu contoh pertanyaan. Ini adalah cuplikan tetap, bukan pencarian atau jawaban AI langsung.</p><label>Pertanyaan contoh<select value={question} onChange={e=>{setQuestion(e.target.value);setShowEvidence(false)}}><option value="documents">Apa dokumen pelengkap PEB?</option><option value="tariff">Berapa tarif impor kopi yang tepat?</option></select></label><button className="primary" onClick={()=>setShowEvidence(true)}>Lihat contoh hasil</button>{showEvidence&&(question==="documents"?<div className="citation"><strong>{source.id} · {source.title}</strong><p>{source.text}</p><a href={source.url} target="_blank" rel="noreferrer">{source.authority} ↗</a><small> · Ringkasan kurasi; keberlakuan belum diverifikasi</small></div>:<p className="notice" role="status">Contoh abstention: corpus tidak menyediakan tarif numerik yang cukup untuk menjawab pertanyaan ini.</p>)}</section>}
   {step===4&&<section className="panel"><h2>Review ringkasan demo</h2><div className="line"><span>Checklist belum terdokumentasi</span><strong>{checked.filter(v=>!v).length}</strong></div><div className="line"><span>Perbandingan berat</span><strong>{matched?"Konsisten":"Perlu review"}</strong></div><p className="notice">Tidak ada keputusan kelayakan hukum. Ringkasan dihitung di browser, bukan hasil LangGraph assessment. Workspace asli menyediakan review berbasis bukti dan audit.</p>{portfolioOnly?<a className="primary" href="https://github.com/Faruuuqqq/xportready">Lihat source code &amp; setup</a>:<Link className="primary" href="/">Buka workspace asli</Link>}</section>}
   <div className="tour-actions"><button className="secondary" disabled={step===0} onClick={()=>setStep(s=>s-1)}>Sebelumnya</button><span className="muted">{step+1} / {steps.length}</span><button className="primary" disabled={step===steps.length-1} onClick={()=>setStep(s=>s+1)}>Lanjut →</button></div>
   </section></div>
  </main><footer>Demo browser-only · Tidak menyimpan perubahan · Data sintetis</footer>
 </div>
}
