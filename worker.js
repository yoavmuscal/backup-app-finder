// Cloudflare serves the files in public/ by itself. This does two other jobs:
// 1. On schedule, start a rebuild. Each rebuild downloads the latest roster.
// 2. Count how many visits reach each step. Only a step's name is stored: no class, schedule, ID or address.
export const STEPS = new Set([
  "opened", "data failed", "page error",
  "chose full class", "no full class",
  "chose requirement", "chose anything open",
  "results: some fit", "results: fit with a switch", "results: none fit",
  "next match", "live listing", "added class",
]);

const NOT_FOUND = `<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found</title>
<style>body{margin:0;min-height:100vh;display:grid;place-content:center;gap:16px;padding:24px;background:#0a1f4d;color:#eef3ff;font:18px/1.45 system-ui,sans-serif}h1{margin:0;font-weight:500}a{color:inherit;text-underline-offset:4px}</style>
<h1>This page doesn't exist</h1><a href="/">Find an open class</a></html>`;

export default {
  async fetch(request, env) {
    const { pathname, origin } = new URL(request.url);
    if (pathname !== "/step") return new Response(NOT_FOUND, { status: 404, headers: { "Content-Type": "text/html; charset=utf-8", "X-Content-Type-Options": "nosniff" } });
    if (request.method !== "POST" || request.headers.get("Origin") !== origin) return new Response(null, { status: 403 });
    if (Number(request.headers.get("Content-Length")) > 40) return new Response(null, { status: 413 }); // step names are short
    const step = await request.text();
    if (!STEPS.has(step)) return new Response(null, { status: 400 });
    env.COUNTS?.writeDataPoint({ indexes: [step], blobs: [step] });
    return new Response(null, { status: 204 });
  },
  async scheduled(event, env) {
    if (!env.DEPLOY_HOOK) throw new Error("Add the DEPLOY_HOOK secret in Cloudflare");
    const response = await fetch(env.DEPLOY_HOOK, { method: "POST" });
    if (!response.ok) throw new Error(`Deploy hook answered ${response.status}`);
  },
};
