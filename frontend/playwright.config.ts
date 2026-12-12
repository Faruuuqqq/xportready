import { defineConfig } from "@playwright/test";

const auth=!!process.env.E2E_AUTH_DATABASE_URL;

export default defineConfig({
  testMatch: auth ? "**/organizations.spec.ts" : "**/workspace.spec.ts",
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {baseURL:"http://localhost:3000", browserName:"chromium",actionTimeout:10000,navigationTimeout:15000, trace:"retain-on-failure"},
  webServer: [
    {command:"python -m uvicorn app.main:app --host 127.0.0.1 --port 8000",cwd:"..",url:"http://127.0.0.1:8000/api/health",reuseExistingServer:false,timeout:60_000,stdout:"pipe",stderr:"pipe",
      env:{EXPORTREADY_DB:process.env.E2E_DB||"/tmp/xportready-e2e.db",XPORTREADY_AUTH:auth?"required":"local",DATABASE_URL:process.env.E2E_AUTH_DATABASE_URL||"",XPORTREADY_ORIGIN:"http://localhost:3000",XPORTREADY_COOKIE_SECURE:"false",XPORTREADY_ALLOW_REGISTRATION:"true",GEMINI_API_KEY:"",XPORTREADY_RETRIEVAL:"lexical"}},
    {command:"npm run start -- --hostname 127.0.0.1",url:"http://localhost:3000",reuseExistingServer:false,timeout:60_000}
  ]
});
