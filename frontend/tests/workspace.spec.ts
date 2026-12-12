import {test,expect} from "@playwright/test";

test("export preparation flow connects to actual API",async({page})=>{
  await page.goto("/");
  await page.getByRole("button",{name:"＋ Proyek baru"}).click();
  const dialog=page.getByRole("dialog");
  const name="E2E Coffee "+Date.now();
  await dialog.getByLabel("Nama proyek").fill(name);
  await dialog.getByLabel("Dikeringkan?").selectOption("yes");
  await dialog.getByRole("button",{name:"Buat proyek →"}).click();
  await expect(page.getByRole("heading",{name,exact:true})).toBeVisible();
  await expect(page.getByText("0901.11",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Requirements"}).click();
  await page.getByLabel("Status Commercial invoice").selectOption("documented");
  await expect(page.getByText("14% terdokumentasi")).toBeVisible();
  await page.getByRole("button",{name:"Documents"}).click();
  const text=(kg:number)=>Buffer.from("Exporter: Demo Coffee\nDestination: Japan\nProduct: Arabica\nNet weight: "+kg+" kg");
  await page.getByLabel("File invoice").setInputFiles({name:"invoice.txt",mimeType:"text/plain",buffer:text(500)});
  await page.getByRole("button",{name:"Unggah & ekstrak"}).first().click();
  await expect(page.getByText("invoice.txt",{exact:true})).toBeVisible();
  await page.getByLabel("File packing").setInputFiles({name:"packing.txt",mimeType:"text/plain",buffer:text(480)});
  await page.getByRole("button",{name:"Unggah & ekstrak"}).last().click();
  await expect(page.getByText("Invoice: 500 | Packing list: 480",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"AI Advisor"}).click();
  await page.getByLabel("Pertanyaan").fill("Apakah kopi mentah membutuhkan sertifikat fitosanitari?");
  await page.getByRole("button",{name:"Cari bukti & jawab →"}).click();
  await expect(page.getByText("Retrieval: lexical",{exact:true})).toBeVisible();
  await expect(page.getByText(/JP-PLANT-01 ·/).first()).toBeVisible();
  await page.getByRole("button",{name:"Research agent"}).click();
  await page.getByLabel("Pertanyaan agent").fill("Periksa kesiapan dokumen invoice");
  await page.getByRole("button",{name:"Jalankan agent"}).click();
  await expect(page.getByRole("heading",{name:"Research evidence"})).toBeVisible();
  await expect(page.getByRole("heading",{name:"inspect document findings"})).toBeVisible();
  await page.getByRole("button",{name:"Regulation watch"}).click();
  await expect(page.getByText("Regulation watch membutuhkan profil PostgreSQL.")).toBeVisible();
  await page.getByRole("button",{name:"Overview"}).click();
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"Unduh laporan JSON"}).click();
  expect((await download).suggestedFilename()).toBe("xportready-report.json");
});


test("source library filters and narrow viewport",async({page})=>{
  await page.setViewportSize({width:360,height:780});
  await page.goto("/");
  await page.getByRole("button",{name:"Buka navigasi"}).click();
  await page.getByRole("button",{name:"Source library"}).click();
  await page.getByLabel("Cari sumber regulasi").fill("JP-DOC-01");
  await expect(page.getByRole("heading",{name:"Documents for import clearance (FAQ 1107)"})).toBeVisible();
  await expect(page.getByText(/1 dari 11 sumber/)).toBeVisible();
  await page.getByLabel("Filter yurisdiksi").selectOption("ID");
  await expect(page.getByRole("heading",{name:"Tidak ada sumber yang cocok"})).toBeVisible();
  await page.getByRole("button",{name:"Reset filter"}).click();
  await expect(page.getByText("11 dari 11 sumber")).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBeTruthy();
});


test("capture actual synthetic product screens",async({page},testInfo)=>{
  await page.setViewportSize({width:1440,height:1000});
  await page.goto("/");
  await page.getByRole("button",{name:"＋ Proyek baru"}).click();
  const dialog=page.getByRole("dialog");
  await dialog.getByLabel("Nama proyek").fill("Priangan Coffee · Japan");
  await dialog.getByLabel("Dikeringkan?").selectOption("yes");
  await dialog.getByRole("button",{name:"Buat proyek →"}).click();
  await expect(page.getByRole("heading",{name:"Priangan Coffee · Japan",exact:true})).toBeVisible();
  async function capture(name:string){
    await page.screenshot({path:testInfo.outputPath(name+".png"),fullPage:true,animations:"disabled"});
  }
  await capture("01-overview");
  await page.getByRole("button",{name:"Documents",exact:true}).click();
  for(const [kind,kg] of [["invoice",500],["packing",480]] as const){
    await page.getByLabel("File "+kind).setInputFiles({name:kind+".txt",mimeType:"text/plain",buffer:Buffer.from("Exporter: Demo Coffee\nDestination: Japan\nProduct: Arabica\nNet weight: "+kg+" kg")});
    await page.getByRole("button",{name:"Unggah & ekstrak"}).nth(kind==="invoice"?0:1).click();
    await expect(page.getByText(kind+".txt",{exact:true})).toBeVisible();
  }
  await expect(page.getByText("Invoice: 500 | Packing list: 480",{exact:true})).toBeVisible();
  await capture("02-documents");
  await page.getByRole("button",{name:"AI Advisor"}).click();
  await page.getByLabel("Pertanyaan").fill("Apa dokumen pelengkap PEB?");
  await page.getByRole("button",{name:"Cari bukti & jawab →"}).click();
  await expect(page.getByText("Retrieval: lexical",{exact:true})).toBeVisible();
  await capture("03-advisor");
  await page.getByRole("button",{name:"Source library"}).click();
  await expect(page.getByText("11 dari 11 sumber")).toBeVisible();
  await capture("04-library");
  await page.setViewportSize({width:390,height:844});
  await page.getByRole("button",{name:"Buka navigasi"}).click();
  await page.getByRole("button",{name:"Overview",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Priangan Coffee · Japan",exact:true})).toBeVisible();
  await capture("05-mobile");
});


test("welcome page and responsive workspace navigation",async({page},testInfo)=>{
  await page.setViewportSize({width:1440,height:1000});
  await page.goto("/welcome");
  await expect(page.getByRole("heading",{name:/Persiapkan ekspor/})).toBeVisible();
  await page.screenshot({path:testInfo.outputPath("00-welcome.png"),fullPage:true});
  await page.getByRole("link",{name:"Buka workspace"}).first().click();
  await expect(page.getByRole("button",{name:"Overview",exact:true})).toBeEnabled();
  await page.getByRole("button",{name:"Ringkas sidebar"}).click();
  await expect(page.locator(".shell")).toHaveClass(/compact/);
  await page.getByRole("button",{name:"Perluas sidebar"}).click();
  await page.setViewportSize({width:390,height:844});
  await page.getByRole("button",{name:"Buka navigasi"}).click();
  await page.getByRole("button",{name:"Source library"}).click();
  await expect(page.getByRole("heading",{name:"Sumber regulasi"})).toBeVisible();
  await expect(page.getByRole("button",{name:"Buka navigasi"})).toHaveAttribute("aria-expanded","false");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBeTruthy();
});


test("one-click demo uses actual project data and preserves existing projects",async({page},testInfo)=>{
  await page.goto("/");
  const demoButton=page.locator(".sidebar .demo-button");
  await expect(demoButton).toBeEnabled();
  await demoButton.click();
  await expect(page.getByRole("heading",{name:"Demo · Priangan Coffee",exact:true})).toBeVisible();
  await expect(page.getByText("Workspace demo · Data sintetis",{exact:true})).toBeVisible();
  const pid=await page.locator("#project-select").inputValue();
  await page.getByRole("button",{name:"Documents",exact:true}).click();
  await expect(page.getByText("Invoice: 500 | Packing list: 480",{exact:true})).toBeVisible();
  const row=page.getByRole("row",{name:/Berat bersih/});
  await expect(row).toContainText("500");await expect(row).toContainText("480");
  const dl=page.waitForEvent("download");await page.getByRole("link",{name:"Packing list TXT",exact:true}).click();
  expect((await dl).suggestedFilename()).toBe("demo-packing.txt");
  await page.screenshot({path:testInfo.outputPath("06-demo-documents.png"),fullPage:true});
  await demoButton.click();await expect(page.getByRole("heading",{name:"Demo · Priangan Coffee",exact:true})).toBeVisible();
  expect(await page.locator("#project-select").inputValue()).toBe(pid);
  await page.screenshot({path:testInfo.outputPath("07-demo-overview.png"),fullPage:true});
});


test("public interactive demo works without API and resets local state",async({page},testInfo)=>{
  const requests:string[]=[];
  await page.route("**/api/**",route=>{requests.push(route.request().url());return route.abort()});
  await page.goto("/demo");
  await expect(page.getByText("Demo interaktif · tanpa akun",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:/Documents/}).click();
  await expect(page.getByRole("status")).toContainText("20 kg");
  await page.getByRole("button",{name:"Samakan berat menjadi 500 kg"}).click();
  await expect(page.getByRole("status")).toContainText("Berat konsisten");
  await page.getByRole("button",{name:/Checklist/}).click();
  await page.getByRole("checkbox",{name:/Packing list/}).check();
  await expect(page.getByText("29% terdokumentasi")).toBeVisible();
  await page.getByRole("button",{name:/Evidence/}).click();
  await page.getByRole("button",{name:"Lihat contoh hasil"}).click();
  await expect(page.getByText(/ID-DOC-01 ·/)).toBeVisible();
  await page.getByLabel("Pertanyaan contoh").selectOption("tariff");
  await page.getByRole("button",{name:"Lihat contoh hasil"}).click();
  await expect(page.getByRole("status")).toContainText("Contoh abstention");
  await page.getByRole("button",{name:"Reset demo"}).click();
  await page.getByRole("button",{name:/Documents/}).click();
  await expect(page.getByRole("status")).toContainText("20 kg");
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBeTruthy();
  await page.screenshot({path:testInfo.outputPath("08-public-demo.png"),fullPage:true});
  expect(requests).toEqual([]);
});
