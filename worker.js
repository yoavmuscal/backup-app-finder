// Cloudflare serves the files in public/ by itself. This only starts a rebuild on
// schedule, and each rebuild downloads the latest roster.
export default {
  fetch() {
    return new Response("Not found", { status: 404 });
  },
  async scheduled(event, env) {
    if (!env.DEPLOY_HOOK) throw new Error("Add the DEPLOY_HOOK secret in Cloudflare");
    const response = await fetch(env.DEPLOY_HOOK, { method: "POST" });
    if (!response.ok) throw new Error(`Deploy hook answered ${response.status}`);
  },
};
