/** Run against the isolated local preview after the two seeded diaries are indexed. */
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:3080";
const route = origin + "/inspector/api";
const headers = { "X-Inspector": "1", "Content-Type": "application/json", origin };
const page = await (await fetch(origin + "/inspector")).text();
assert(page.includes("Open inspector"));
assert(!page.includes(process.env.ADMIN_TOKEN));
assert(!page.includes(process.env.INSPECTOR_PASSWORD));
async function call(action, data = {}, expected = 200) {
  const response = await fetch(route, {
    method: "POST", headers, body: JSON.stringify({action, ...data}),
  });
  assert.equal(response.status,expected,action + " returned " + response.status);
  assert.match(response.headers.get("cache-control"), /no-store/);
  const cookie = response.headers.get("set-cookie");
  if (cookie) {
    assert.match(cookie, /HttpOnly/i);
    headers.cookie = cookie.split(";")[0];
  }
  return response.json();
}

await call("farmers",{},401);
await call("login",{password:"incorrect"},401);
await call("login",{password:process.env.INSPECTOR_PASSWORD});
headers.origin = "https://invalid.example";
await call("farmers",{},403);
headers.origin = origin;
const farmers = await call("farmers");
assert.equal(farmers.length,2);
assert.notEqual(farmers[0].id,farmers[1].id);
for (const [i, { id, channel }] of farmers.entries()) {
  assert.equal(channel, "inspector");
  const { memories, space } = await call("memories",{id});
  assert.equal(space,"user_"+id);
  assert.equal(memories.length,2);
  const title = memories[0].title;
  const other = title === "River bend" ? "Orchard edge" : "River bend";
  assert(memories.every(m=>m.title===title));
  const { traces } = await call("trace",{id});
  assert(traces.some(t=>t.sources.includes(memories[0].source)));
  assert(traces.some(t=>t.sources.some(s=>s.startsWith("https://"))));
  const hits = await call("search",{id,query:title});
  const { briefing } = await call("briefing",{id});
  assert(!JSON.stringify(hits).includes(other) && !briefing.includes(other));
  console.log("Diary",i+1,title,memories.length,"records",traces.length,"turns",hits.length,"hits",briefing.length,"briefing characters");
}
await call("logout");
await call("farmers",{},401);
console.log("Inspector API walkthrough passed.");
