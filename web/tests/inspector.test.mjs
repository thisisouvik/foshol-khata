import assert from "node:assert/strict";
import test from "node:test";
import { NextRequest } from "next/server.js";
import { POST } from "../src/app/inspector/api/route.ts";

test("inspector origin, session, input limits, throttling and logout", async (t) => {
  const origin = "https://demo.test";
  const password = "test-only-inspector";
  Object.assign(process.env, {
    INSPECTOR_ORIGIN: origin, INSPECTOR_PASSWORD: password,
    ADMIN_TOKEN: "only-a-local-test-token", DEMO_MODE: "false", VERCEL: "0",
    INSPECTOR_API_URL: "https://api.test",
  });
  const send = (body, headers = {}) => POST(new NextRequest(origin + "/inspector/api", {
    method: "POST", headers: {origin, "x-inspector":"1","content-type":"application/json", ...headers},
    body: JSON.stringify(body),
  }));
  const login = {action:"login", password};
  const farmers = {action:"farmers"};
  assert.equal((await send(login)).status,404);
  process.env.DEMO_MODE = "true";
  assert.equal((await send(login,{origin:"https://other.test"})).status,403);
  assert.equal((await send(login,{"x-inspector":"0"})).status,403);
  assert.equal((await send({action:"login",password:"a".repeat(4096)})).status,413);
  assert.equal((await send(farmers)).status,401);
  const result = await send(login);
  assert.equal(result.status,200);
  const session = result.cookies.get("fk-inspector");
  assert.ok(session.httpOnly && session.secure && session.sameSite === "strict");
  const cookie = "fk-inspector=" + session.value;
  assert.equal((await send(farmers,{cookie:cookie+".extra"})).status,401);
  assert.equal((await send(farmers,{cookie:cookie.slice(0,-1)+"z"})).status,401);
  const id = "00000000-0000-0000-0000-000000000001";
  assert.equal((await send({action:"reset",id},{cookie})).status,409);
  assert.equal((await send({action:"search",id,query:"q".repeat(201)},{cookie})).status,400);
  const upstream = t.mock.method(globalThis,"fetch",async () =>
    new Response(null,{status:429,headers:{"Retry-After":"17"}}));
  assert.equal((await send(farmers,{cookie})).headers.get("Retry-After"),"17");
  for (let i=0;i<4;i++) assert.equal((await send({action:"login",password:"wrong"})).status,401);
  const limited = await send(login,{"x-forwarded-for":"192.0.2.5"});
  assert.equal(limited.status,429);
  assert.ok(Number(limited.headers.get("Retry-After")) > 0);
  assert.match(limited.headers.get("cache-control"),/no-store/);

  assert.equal(upstream.mock.callCount(),1);
  // One of ten control attempts was the unconfirmed reset above.
  const control = {action:"followup-now", id};
  for (let i=0;i<9;i++) {
    assert.equal((await send(control,{cookie})).headers.get("Retry-After"),"17");
  }
  assert.equal((await send(control,{cookie})).status,429);
  assert.equal(upstream.mock.callCount(),10);
  assert.equal((await send({action:"logout"},{cookie})).cookies.get("fk-inspector").maxAge,0);
  // Prior requests consumed 24 slots after the origin and content checks.
  for (let i=0;i<96;i++) assert.equal((await send(farmers)).status,401);
  assert.equal((await send(farmers)).status,429);
});
