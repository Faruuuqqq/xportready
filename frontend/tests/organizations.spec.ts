import {test,expect,type Page} from "@playwright/test";

test("organization creation, member access and viewer restrictions",async({browser})=>{
  test.setTimeout(90000);
  const ownerContext=await browser.newContext({baseURL:"http://localhost:3000"}), viewerContext=await browser.newContext({baseURL:"http://localhost:3000"});
  const owner=await ownerContext.newPage(),viewer=await viewerContext.newPage();
  const nonce=Date.now().toString();
  const ownerEmail="owner-"+nonce+"@example.test",viewerEmail="viewer-"+nonce+"@example.test";
  const organization="Coffee team "+nonce,project="Shared export "+nonce;
  async function register(page:Page,email:string){
    await page.goto("/");
    await page.getByRole("button",{name:"Belum punya akun? Daftar"}).click();
    await page.getByLabel("Email",{exact:true}).fill(email);
    await page.getByLabel("Password",{exact:true}).fill("synthetic-password");
    await page.getByRole("button",{name:"Daftar",exact:true}).click();
    await expect(page.getByRole("button",{name:"Organizations",exact:true})).toBeEnabled();
  }
  owner.setDefaultTimeout(10000);viewer.setDefaultTimeout(10000);
  try{
    console.log("Register viewer and owner");
    await register(viewer,viewerEmail);
    await register(owner,ownerEmail);
    console.log("Open organization workspace");
    await owner.getByRole("button",{name:"Organizations",exact:true}).click();
    await owner.getByLabel("Nama organisasi").fill(organization);
    await owner.getByRole("button",{name:"Buat organisasi",exact:true}).click();
    await expect(owner.getByRole("heading",{name:"Team membership"})).toBeVisible();
    await owner.getByLabel("Email akun demo").fill(viewerEmail);
    await owner.getByRole("button",{name:"Tambah / ubah anggota"}).click();
    await expect(owner.getByText(viewerEmail,{exact:true})).toBeVisible();
    await owner.getByRole("button",{name:"＋ Proyek baru"}).click();
    const dialog=owner.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.locator("select[name=organization_id]").selectOption({label:organization});
    await dialog.getByLabel("Nama proyek").fill(project);
    await dialog.getByRole("button",{name:"Buat proyek →"}).click();
    await expect(owner.getByRole("heading",{name:project,exact:true})).toBeVisible();
    console.log("Reload viewer");
    await viewer.reload();
    await expect(viewer.getByRole("heading",{name:project,exact:true})).toBeVisible();
    await viewer.getByRole("button",{name:"Requirements"}).click();
    await expect(viewer.getByLabel("Status Commercial invoice")).toBeDisabled();
    await viewer.getByRole("button",{name:"Documents"}).click();
    await expect(viewer.getByLabel("File invoice")).toBeDisabled();
    await viewer.getByRole("button",{name:"Assessments"}).click();
    await expect(viewer.getByRole("button",{name:"Buat assessment"})).toBeDisabled();
    await owner.getByRole("button",{name:"Organizations",exact:true}).click();
    await expect(owner.getByText("project.created",{exact:true})).toBeVisible();
    owner.once("dialog",d=>d.accept());
    await owner.getByRole("button",{name:"Cabut akses"}).click();
    await expect(owner.getByText("member.removed",{exact:true})).toBeVisible();
    await viewer.reload();
    await expect(viewer.getByText("Siapkan proyek ekspor kopi",{exact:true})).toBeVisible();
  }finally{await Promise.allSettled([ownerContext.close(),viewerContext.close()])}
});
