// Cloudflare serves the files in public/ by itself. This does two other jobs:
// 1. On schedule, start a rebuild. Each rebuild downloads the latest roster.
// 2. Count how many visits reach each step. Only a step's name is stored: no class, schedule, ID or address.
export const STEPS = new Set([
  "opened", "data failed",
  "chose full class", "no full class",
  "chose requirement", "chose anything open",
  "results: some fit", "results: fit with a switch", "results: none fit",
  "next match", "live listing", "added class",
]);

export default {
  async fetch(request, env) {
    const { pathname, origin } = new URL(request.url);
    if (pathname !== "/step") return new Response("Not found", { status: 404 });
    if (request.method !== "POST" || request.headers.get("Origin") !== origin) return new Response(null, { status: 403 });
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
