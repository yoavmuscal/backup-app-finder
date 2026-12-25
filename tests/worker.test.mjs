import assert from "node:assert/strict";
import { test } from "node:test";
import worker, { STEPS } from "../worker.js";

const site = "https://finder.example";
const post = (body, headers = {}) =>
  new Request(site + "/step", { method: "POST", body, headers: { Origin: site, "Content-Length": String(body.length), ...headers } });
const run = async (request) => {
  const saved = [];
  const response = await worker.fetch(request, { COUNTS: { writeDataPoint: (point) => saved.push(point) } });
  return { status: response.status, saved, text: await response.text() };
};

test("saves only the step's name", async () => {
  for (const step of STEPS) {
    const { status, saved } = await run(post(step));
    assert.equal(status, 204);
    assert.deepEqual(saved, [{ indexes: [step], blobs: [step] }]);
  }
});

test("turns away everything else and saves nothing", async () => {
  const cases = [
    [post("AEM 1200"), 400],
    [post("opened", { Origin: "https://other.example" }), 403],
    [new Request(site + "/step"), 403],
    [post("x".repeat(5000)), 413],
    [new Request(site + "/nope"), 404],
  ];
  for (const [request, expected] of cases) {
    const { status, saved } = await run(request);
    assert.equal(status, expected);
    assert.equal(saved.length, 0);
  }
});

test("the 404 page leads back to the site", async () => {
  assert.match((await run(new Request(site + "/nope"))).text, /<a href="\/">/);
});

test("a refresh that can't start fails loudly", async (t) => {
  await assert.rejects(worker.scheduled({}, {}), /DEPLOY_HOOK/);
  t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 500 }));
  await assert.rejects(worker.scheduled({}, { DEPLOY_HOOK: "https://hook.example" }), /500/);
});
