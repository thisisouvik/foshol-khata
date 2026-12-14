// Read-only public deployment smoke test. Never supply credentials to this script.
import assert from "node:assert/strict";

const site = new URL(process.argv[2]);
assert(site.protocol === "https:" || ["localhost","127.0.0.1"].includes(site.hostname));
const username = process.argv[3] ?? "FosholKhatabot";
async function check(path, status, options = {}) {
  const response = await fetch(new URL(path, site.origin), {
    redirect: "manual", signal: AbortSignal.timeout(20000), ...options,
  });
  assert.equal(response.status, status, path + " returned " + response.status);
  console.log(status, path);
  return response;
}

const page = await (await check("/", 200)).text();
assert(page.includes("https://t.me/" + username + "?start=website"), "Check the public Telegram username");
for (const path of ["/brand.png", "/diary-bn.mp3", "/landing/mustard-breeze.mp4", "/landing/mustard-field.webp"]) {
  const response = await check(path, 200);
  assert.match(response.headers.get("content-type") ?? "", /^(image|audio|video)\//);
  await response.body?.cancel();
}
const health = await (await check("/healthz", 200)).json();
assert.equal(health.status, "ok");
assert.equal(health.service, "foshol-khata");
assert.equal(health.demo_mode, false);
await check("/admin/farmers", 404);
await check("/inspector/api", 404, {
  method: "POST", body: "{}", headers: { "content-type": "application/json" },
});
console.log("Public deployment checks passed. Test Telegram delivery separately.");
