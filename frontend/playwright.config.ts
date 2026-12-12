import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  use: {baseURL:"http://localhost:3000", browserName:"chromium", trace:"retain-on-failure"},
  webServer: [
    {command:"python -m uvicorn app.main:app --host 127.0.0.1 --port 8000",cwd:"..",url:"http://127.0.0.1:8000/api/health",reuseExistingServer:false,timeout:60_000,
      env:{EXPORTREADY_DB:process.env.E2E_DB||"/tmp/xportready-e2e.db",XPORTREADY_AUTH:"local",DATABASE_URL:"",GEMINI_API_KEY:"",XPORTREADY_RETRIEVAL:"lexical"}},
    {command:"npm run start -- --hostname 127.0.0.1",url:"http://localhost:3000",reuseExistingServer:false,timeout:60_000}
  ]
});
