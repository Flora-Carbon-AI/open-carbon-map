// Opens the built site in a real browser, checks that the map draws and the main paths work, and saves pictures.
// Run by .github/workflows/look.yml. Usage: node tests/look.mjs http://localhost:3000 pictures/
import { chromium, devices } from "playwright";
import { mkdirSync } from "node:fs";

const [, , base = "http://localhost:3000", out = "pictures"] = process.argv;
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const faults = [];
const expect = (ok, what) => { console.log(`${ok ? "ok  " : "FAIL"} ${what}`); if (!ok) faults.push(what); };

async function open(name, options, dark = false) {
  const context = await browser.newContext(options);
  if (dark) await context.addInitScript(() => localStorage.setItem("open-carbon-map-theme", "dark"));
  const page = await context.newPage();
  page.on("pageerror", (e) => expect(false, `${name}: page error ${e.message}`));
  await page.goto(base);
  const ready = await page.getByRole("button", { name: "Reset map extent" }).waitFor({ timeout: 40000 }).then(() => true, () => false);
  expect(ready, `${name}: the map draws`);
  await page.waitForTimeout(4000);
  return page;
}
const shot = (page, name) => page.screenshot({ path: `${out}/${name}.jpg`, type: "jpeg", quality: 70 });

/** Zoom on a spot of the world view, given as a share of the map's width and height. */
async function zoomAt(page, x, y, steps) {
  const box = await page.locator(".om-map canvas").first().boundingBox();
  await page.mouse.move(box.x + box.width * x, box.y + box.height * y);
  for (let i = 0; i < steps; i++) { await page.mouse.wheel(0, -240); await page.waitForTimeout(350); }
  await page.waitForTimeout(3500);
}

const desk = await open("computer", { viewport: { width: 1440, height: 810 } });
await shot(desk, "1-world");
await desk.getByRole("searchbox").fill("Rajasthan solar");
await desk.getByRole("button", { name: "Records", exact: true }).click();
await desk.waitForTimeout(1200);
await shot(desk, "2-search-state");
await desk.locator("button.om-row, .om-row").first().click().catch(() => expect(false, "a found record opens"));
await desk.waitForTimeout(4500);
await shot(desk, "3-project");
await desk.getByRole("searchbox").fill("").catch(() => {});
await desk.waitForTimeout(2500);
await shot(desk, "4-around-the-project");
await desk.getByRole("button", { name: "Data and sources" }).click();
await desk.waitForTimeout(600);
await shot(desk, "5-sources");

const night = await open("dark", { viewport: { width: 1440, height: 810 } }, true);
await zoomAt(night, 0.68, 0.45, 4);
await shot(night, "6-dark-zoomed");

const phone = await open("phone", { ...devices["Pixel 7"] });
await shot(phone, "7-phone");
await phone.getByRole("searchbox").fill("Karnataka");
await phone.waitForTimeout(1200);
await shot(phone, "8-phone-search");

await browser.close();
if (faults.length) { console.error(`${faults.length} checks failed`); process.exit(1); }
