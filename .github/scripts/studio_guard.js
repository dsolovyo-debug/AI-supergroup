#!/usr/bin/env node
// Studio safety guard (Claude, 2026-12-04, at Dmitry's request).
// Runs inside "Sync from Google Drive" AFTER the Drive files are copied and BEFORE
// anything is committed. If a check fails, the sync stops and main is left as it was.
//
// Checks:
//  1. Every inline <script> in index.html parses (node --check).
//  2. The page renders without a JavaScript error.
//  3. A crafted session file loaded with "Load JSON" runs no script (now and after reload).
//  4. A crafted catalog.json (titles, lyrics, ids, audio links) runs no script and
//     produces no javascript: links.
//
// Usage: node .github/scripts/studio_guard.js [path/to/index.html]
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");
const { chromium } = require("playwright");

const htmlPath = path.resolve(process.argv[2] || "index.html");
const html = fs.readFileSync(htmlPath, "utf8");
const PAYLOAD = '<img src=x onerror="window.__xss=(window.__xss||0)+1">';
const failures = [];
const fail = (msg) => { failures.push(msg); console.log("FAIL: " + msg); };
const pass = (msg) => console.log("ok:   " + msg);

// 1. Inline scripts parse
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "studio-guard-"));
const scripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)].map((m) => m[1]);
scripts.forEach((code, i) => {
  const f = path.join(tmp, `inline${i}.js`);
  fs.writeFileSync(f, code);
  try { execFileSync(process.execPath, ["--check", f], { stdio: "pipe" }); pass(`inline script ${i} parses`); }
  catch (e) { fail(`inline script ${i} has a syntax error: ${String(e.stderr || e.message).split("\n").slice(0, 4).join(" ")}`); }
});

const evilCatalog = JSON.stringify({
  tracks: [{
    id: 'x" onmouseover="window.__xss=(window.__xss||0)+1', bandId: "", bandName: PAYLOAD,
    title: PAYLOAD, lyrics: PAYLOAD, bpm: PAYLOAD, key: PAYLOAD,
    audioUrl: "javascript:window.__xss=(window.__xss||0)+1",
  }],
});

async function openPage(browser, catalogBody) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await ctx.route("**/*", async (route) => {
    const u = new URL(route.request().url());
    if (u.hostname === "studio.test") {
      if (u.pathname === "/" || u.pathname === "/index.html") return route.fulfill({ body: html, contentType: "text/html" });
      if (u.pathname === "/catalog.json") return route.fulfill({ body: catalogBody, contentType: "application/json" });
      const local = path.join(path.dirname(htmlPath), decodeURIComponent(u.pathname));
      if (fs.existsSync(local) && fs.statSync(local).isFile()) return route.fulfill({ body: fs.readFileSync(local) });
      return route.fulfill({ status: 404, body: "" });
    }
    // No network in the guard: external CDNs (Tailwind, fonts) and APIs get an empty reply.
    return route.fulfill({ status: 200, body: "", contentType: "application/javascript" });
  });
  await page.goto("http://studio.test/");
  await page.waitForTimeout(1500);
  return { ctx, page, errors };
}

(async () => {
  const browser = await chromium.launch();
  try {
    // 2 + 3: normal render, then a crafted session file
    const realCatalog = fs.existsSync(path.join(path.dirname(htmlPath), "catalog.json"))
      ? fs.readFileSync(path.join(path.dirname(htmlPath), "catalog.json"), "utf8") : '{"tracks":[]}';
    const a = await openPage(browser, realCatalog);
    if (a.errors.length) fail(`page throws on load: ${a.errors.slice(0, 3).join(" | ")}`); else pass("page loads without JavaScript errors");

    const hasInput = await a.page.$("#loadSessionInput");
    const hasApp = await a.page.evaluate(() => typeof app !== "undefined" && Array.isArray(app.bands) && app.bands.length > 0);
    if (!hasInput || !hasApp) {
      fail("Load JSON test could not run (#loadSessionInput or app.bands is missing). If the feature was renamed, update this guard; otherwise the page is broken.");
    } else {
      const evil = await a.page.evaluate((P) => {
        const bands = JSON.parse(JSON.stringify(app.bands));
        bands.forEach((b) => {
          b.bandName = P + (b.bandName || "");
          (b.members || []).forEach((m) => { m.name = P + (m.name || ""); m.flaw = P; m.slot = P; m.model = P; m.moniker = P; });
        });
        return JSON.stringify({ bands });
      }, PAYLOAD);
      const f = path.join(tmp, "crafted-session.json");
      fs.writeFileSync(f, evil);
      await a.page.setInputFiles("#loadSessionInput", f);
      await a.page.waitForTimeout(1200);
      // open the band picker and audition lists if they exist, so their templates render too
      await a.page.evaluate(() => { try { document.getElementById("bandPickerBtn")?.click(); } catch (e) {} });
      await a.page.waitForTimeout(300);
      const n1 = await a.page.evaluate(() => window.__xss || 0);
      await a.page.reload();
      await a.page.waitForTimeout(1500);
      const n2 = await a.page.evaluate(() => window.__xss || 0);
      if (n1 || n2) fail(`crafted session file ran script: ${n1} handler(s) after Load JSON, ${n2} after reload (escape every field that goes into innerHTML)`);
      else pass("crafted session file runs no script (after load and after reload)");
    }
    await a.ctx.close();

    // 4: crafted catalog
    const c = await openPage(browser, evilCatalog);
    await c.page.evaluate(() => { try { app.showAllBandReleases = true; renderReleasesFeed(); } catch (e) {} });
    await c.page.waitForTimeout(300);
    await c.page.evaluate(() => document.querySelectorAll("details").forEach((d) => (d.open = true)));
    await c.page.waitForTimeout(300);
    const n3 = await c.page.evaluate(() => window.__xss || 0);
    const jsLinks = await c.page.evaluate(() => [...document.querySelectorAll("a[href]")].filter((a) => /^\s*javascript:/i.test(a.getAttribute("href"))).length);
    if (n3) fail(`crafted catalog.json ran script: ${n3} handler(s)`); else pass("crafted catalog.json runs no script");
    if (jsLinks) fail(`crafted catalog.json produced ${jsLinks} javascript: link(s) (use safeUrl() for href)`); else pass("no javascript: links from catalog data");
    await c.ctx.close();
  } finally {
    await browser.close();
  }
  if (failures.length) {
    console.log(`\nSTUDIO GUARD FAILED (${failures.length}). Nothing was committed; main is unchanged.`);
    process.exit(1);
  }
  console.log("\nSTUDIO GUARD PASSED");
})().catch((e) => { console.log("FAIL: guard crashed: " + e.message); process.exit(1); });
