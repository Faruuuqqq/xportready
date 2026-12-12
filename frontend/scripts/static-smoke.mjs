import {chromium} from "@playwright/test";
import assert from "node:assert/strict";
const root=process.env.STATIC_BASE_URL||"http://127.0.0.1:4173/xportready/";
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:1280,height:900}});
 const api=[];const failures=[];
 page.on("request",r=>{if(new URL(r.url()).pathname.includes("/api/"))api.push(r.url())});
 page.on("response",r=>{if(r.status()>=400&&r.url().startsWith(root))failures.push(r.url()+" "+r.status())});
 await page.goto(root);
 await page.getByRole("heading",{name:/Persiapkan ekspor/}).waitFor();
 await page.getByRole("link",{name:"Coba demo tanpa akun"}).first().click();
 await page.getByText("Demo interaktif · tanpa akun",{exact:true}).waitFor();
 await page.getByRole("button",{name:/Documents/}).click();
 assert.match(await page.getByRole("status").innerText(),/20 kg/);
 await page.getByRole("button",{name:"Samakan berat menjadi 500 kg"}).click();
 assert.match(await page.getByRole("status").innerText(),/Berat konsisten/);
 await page.reload();
 await page.getByText("Demo interaktif · tanpa akun",{exact:true}).waitFor();
 await page.getByRole("button",{name:/Documents/}).click();
 assert.match(await page.getByRole("status").innerText(),/20 kg/);
 assert.equal(await page.getByRole("link",{name:"Workspace asli",exact:true}).count(),0);
 assert.deepEqual(api,[]);
 assert.deepEqual(failures,[]);
 console.log("Static portfolio tour passed, including base path, asset loading, navigation and reload; zero API requests.");
}finally{await browser.close()}
