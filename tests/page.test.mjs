// Clicks through the real page in a browser with a few made-up classes.
// Needs Playwright: npm install --no-save --no-package-lock playwright && npx playwright install chromium
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { after, before, test } from "node:test";
import { chromium } from "playwright";

const html = readFileSync(new URL("../public/index.html", import.meta.url));
const headers = Object.fromEntries(readFileSync(new URL("../public/_headers", import.meta.url), "utf8")
  .split("\n").filter((line) => line.startsWith("  ")).map((line) => line.trim().split(/: (.*)/s)));

const at = (time) => { const [h, m] = time.split(":").map(Number); return h * 60 + m; };
const sec = (nbr, days, start, end, more = {}) =>
  ({ nbr: String(nbr), ty: "LEC", sec: String(nbr).slice(-3), open: "O", meets: [{ d: days, s: at(start), e: at(end) }], ...more });
const course = (id, title, groups, more = {}) => ({
  id, title, career: "UG", cr: [3, 3], req: [{ v: "SBA-AG", d: "Social Science" }],
  groups: groups.map((secs) => ({ opt: [], secs })), ...more,
});
const roster = () => ({
  meta: { roster: "SP27", fetched: new Date().toISOString() },
  courses: [
    course("TEST 1000", "The full one", [[sec(10001, "TR", "13:25", "14:40", { open: "C" })]]),
    course("TEST 1100", "Fits the week", [[sec(11001, "MW", "14:55", "16:10")]]),
    course("TEST 1200", "Overlaps the week", [[sec(12001, "MWF", "10:10", "11:00")]]),
    course("TEST 1300", "Permission only", [[sec(13001, "F", "14:55", "16:10", { con: "P" })]]),
    course("TEST 1400", "Also full", [[sec(14001, "F", "8:00", "8:50", { open: "C" })]]),
    course("KEEP 2000", "One lecture", [[sec(20001, "MWF", "10:10", "11:00")]], { req: [] }),
    course("KEEP 2100", "Two lectures", [[sec(21001, "MW", "10:10", "11:25")], [sec(21002, "MW", "11:40", "12:55")]], { req: [] }),
    course("EVIL 6660", '<img src=x onerror="window.hacked=1">', [[sec(66601, "F", "16:30", "17:20")]]),
  ],
});

let browser, server, port;
before(async () => {
  server = createServer((request, response) => {
    const found = request.url.split("?")[0] === "/";
    response.writeHead(found ? 200 : 404, { ...headers, "Content-Type": "text/html; charset=utf-8" });
    response.end(found ? html : "");
  });
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  port = server.address().port;
  // finder.test stands in for the live address, where samples are off and steps are counted.
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || undefined,
    args: ["--host-resolver-rules=MAP finder.test 127.0.0.1"],
  });
});
after(async () => { await browser?.close(); server?.close(); });

async function open({ data = roster(), host = "localhost", viewport = { width: 390, height: 844 } } = {}) {
  const page = await browser.newPage({ viewport, reducedMotion: "reduce" });
  page.setDefaultTimeout(5000);
  page.data = data;
  page.errors = [];
  page.steps = [];
  page.on("pageerror", (error) => page.errors.push(error.message));
  await page.route(/fonts\.g/, (route) => route.abort());
  await page.route("**/roster.json", (route) => (page.data ? route.fulfill({ json: page.data }) : route.fulfill({ status: 404 })));
  await page.route("**/step", (route) => { page.steps.push(route.request().postData()); return route.fulfill({ status: 204 }); });
  await page.goto(`http://${host}:${port}/`);
  return page;
}
const settle = (page) => page.waitForTimeout(400); // clicks right after a new screen are ignored
const press = async (page, selector) => { await settle(page); await page.click(selector); };
async function chooseFull(page) {
  await page.fill("#t", "test 1000");
  await page.click('#to [data-id="TEST 1000"]');
  await settle(page);
  await page.selectOption("#col", "AG");
}
const keep = async (page, id) => { await settle(page); await page.fill("#q", id); await page.click(`#qo [data-id="${id}"]`); };
async function toResult(page, kept) {
  await chooseFull(page);
  await press(page, "#n2");
  for (const id of kept) await keep(page, id);
  await press(page, "#n3");
}
const saved = (page) => page.evaluate(() => JSON.parse(localStorage["bcf3:SP27"]));

test("suggests only open classes that fit, easiest to join first, and gives the class number", async () => {
  const page = await open();
  await toResult(page, ["KEEP 2000"]);
  assert.equal(await page.innerText("#pick h1"), "TEST 1100");
  const list = await page.$$eval("#list [data-try]", (all) => all.map((e) => e.dataset.try));
  assert.deepEqual([...list].sort(), ["EVIL 6660", "TEST 1100", "TEST 1300"]);
  assert.equal(list.at(-1), "TEST 1300"); // permission needed
  assert.equal(await page.getAttribute("#pick .live", "href"), "https://classes.cornell.edu/browse/roster/SP27/class/TEST/1100");
  await press(page, "#use");
  assert.match(await page.innerText("#pick"), /TEST 1100 is in your week[\s\S]*11001/);
  await page.reload();
  assert.match(await page.innerText("#pick"), /TEST 1100 is in your week/);
  assert.deepEqual(page.errors, []);
});

test("a double tap does not skip a question", async () => {
  const page = await open();
  await chooseFull(page);
  await settle(page);
  await page.dblclick("#n2");
  assert.ok(await page.isVisible("#p3"));
});

test("a guessed section moves when a later class clashes with it, but a confirmed one stays", async () => {
  const page = await open();
  await chooseFull(page);
  await press(page, "#n2");
  await keep(page, "KEEP 2100");
  await keep(page, "KEEP 2000");
  assert.deepEqual((await saved(page)).kept[0].nbrs, ["21002"]);
  const sure = await open();
  await chooseFull(sure);
  await press(sure, "#n2");
  await keep(sure, "KEEP 2100");
  await sure.click("[data-yes]");
  await keep(sure, "KEEP 2000");
  assert.deepEqual((await saved(sure)).kept[0].nbrs, ["21001"]);
  assert.match(await sure.innerText("#p3"), /Overlaps something else/);
});

test("saved classes survive new data, and a cancelled one is named", async () => {
  const page = await open();
  await toResult(page, ["KEEP 2000", "KEEP 2100"]);
  const before = (await saved(page)).kept.map((k) => k.nbrs);
  page.data.courses.find((c) => c.id === "KEEP 2100").groups.reverse();
  await page.reload();
  await page.waitForSelector("#pick h1");
  assert.deepEqual((await saved(page)).kept.map((k) => k.nbrs), before);
  page.data.courses = page.data.courses.filter((c) => c.id !== "KEEP 2000");
  await page.reload();
  assert.match(await page.innerText("#pick"), /KEEP 2000 is no longer in Cornell's list/);
});

test("says so when nothing fits", async () => {
  const data = roster();
  data.courses = data.courses.filter((c) => !/TEST 1[13]00|EVIL/.test(c.id));
  const page = await open({ data });
  await toResult(page, ["KEEP 2000"]);
  assert.match(await page.innerText("#pick"), /No open class fits yet/);
});

test("on the live site, sends only step names and contacts nobody else", async () => {
  const page = await open({ host: "finder.test" });
  const hosts = new Set();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await toResult(page, ["KEEP 2000"]);
  await press(page, "#use");
  await page.evaluate(() => setTimeout(() => { throw new Error("AEM 1200 is private"); }));
  await page.waitForTimeout(200);
  assert.deepEqual(page.steps, ["opened", "chose full class", "chose requirement", "results: some fit", "added class", "page error"]);
  assert.deepEqual([...hosts].filter((h) => h !== "finder.test"), []);
});

test("on the live site, never shows sample classes when the data is missing", async () => {
  const page = await open({ host: "finder.test", data: null });
  await page.getByText("Class data didn't load").waitFor();
  assert.ok(!(await page.isVisible("#start")));
  assert.deepEqual(page.steps, ["data failed"]);
});

test("shows text from Cornell as text, never as code", async () => {
  const page = await open();
  await page.fill("#t", "evil");
  await toResult(page, []);
  assert.equal(await page.locator('img[src="x"]').count(), 0);
  assert.equal(await page.evaluate(() => window.hacked), undefined);
});

test("fits small phones to large screens", async () => {
  for (const [width, height] of [[320, 568], [390, 844], [768, 1024], [1440, 900]]) {
    const page = await open({ viewport: { width, height } });
    const wide = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok((await wide()) <= 0, `first screen at ${width}`);
    await toResult(page, ["KEEP 2000"]);
    assert.ok((await wide()) <= 0, `suggestion at ${width}`);
    assert.ok(await page.locator("#use").isVisible());
    await page.close();
  }
});
