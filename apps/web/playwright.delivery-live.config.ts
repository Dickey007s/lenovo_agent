import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// Deliberately separate from normal CI: successful splits use the configured provider.
if (process.env.DEMO2_DELIVERY_LIVE !== "1") throw new Error("This suite requires DEMO2_DELIVERY_LIVE=1");
const web = "http://localhost:3050";
const api = "http://localhost:8050";
const stamp = process.env.DEMO2_DELIVERY_STAMP ??= String(Date.now());
export default defineConfig({
  ...base, testDir: "./live-tests", testMatch: "delivery-units.spec.ts", retries: 0,
  timeout: 250_000, outputDir: "../../outputs/research/browser-delivery-" + stamp,
  use: {...base.use, baseURL: web, actionTimeout:15_000, trace: "off", video: "off"},
  webServer: [
    {command: '".venv/Scripts/python.exe" -m uvicorn services.api.app.main:app --host 127.0.0.1 --port 8050',
      cwd: "../..",env:{API_CORS_ORIGINS:web, STATE_STORE_MODE:"memory", DATABASE_DSN:"",LANGGRAPH_CHECKPOINT_DSN:""},
      url:api+"/v1/health",reuseExistingServer:false,timeout:120_000},
    {command: "node node_modules/next/dist/bin/next dev --webpack --hostname 127.0.0.1 --port 3050",
      env:{NEXT_DIST_DIR:".next-playwright-delivery",NEXT_PUBLIC_API_BASE_URL:api},
      url:web,reuseExistingServer:false,timeout:120_000}
  ]
});
