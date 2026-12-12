import type {ReactNode} from "react";
const paths:Record<string,ReactNode>={
 overview:<><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></>,
 requirements:<><rect x="5" y="4" width="15" height="17" rx="2"/><path d="m8 10 1.5 1.5L12 8m2 2h3m-9 6h9M9 4V2h7v2"/></>,
 documents:<><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z"/><path d="M14 3v6h6M8 13h8m-8 4h8"/></>,
 advisor:<><path d="m12 2 2.7 7.3L22 12l-7.3 2.7L12 22l-2.7-7.3L2 12l7.3-2.7Z"/><path d="m20 2 2 2m-2 0 2-2"/></>,
 agent:<><rect x="8" y="2" width="8" height="6" rx="1"/><rect x="2" y="16" width="8" height="6" rx="1"/><rect x="14" y="16" width="8" height="6" rx="1"/><path d="M12 8v4H6v4m6-4h6v4"/></>,
 assessments:<><path d="M12 22S4 18 4 10V5l8-3 8 3v5c0 8-8 12-8 12Z"/><path d="m8 11 3 3 5-5"/></>,
 watch:<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/></>,
 sources:<><path d="M4 4h5v16H4zm7 0h5v16h-5zm7 1 3-1 3 15-3 1z"/></>,
 organizations:<><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 8h1m4 0h1M9 12h1m4 0h1M10 21v-5h4v5"/></>,
 arrow:<><path d="M5 19 19 5M9 5h10v10"/></>,
 menu:<><path d="M4 6h16M4 12h16M4 18h16"/></>,
 close:<><path d="m6 6 12 12M18 6 6 18"/></>,
 chevron:<path d="m14 6-6 6 6 6"/>,
 plus:<path d="M12 5v14M5 12h14"/>,
 check:<path d="m5 12 4 4L19 6"/>,
 info:<><circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/></>
};
export default function Icon({name,size=18}:{name:string;size?:number}){return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">{paths[name]??paths.info}</svg>}
