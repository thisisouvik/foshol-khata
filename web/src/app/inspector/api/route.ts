import { createHmac, timingSafeEqual } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";

const cookie = "fk-inspector";
const lifetime = 3600;

function respond(body: unknown, status = 200) {
  return NextResponse.json(body, { status, headers: { "Cache-Control": "private, no-store" } });
}

function equal(a: string, b: string) {
  const x = Buffer.from(a), y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

export async function POST(request: NextRequest) {
  const password = process.env.INSPECTOR_PASSWORD;
  const token = process.env.ADMIN_TOKEN;
  if (process.env.VERCEL === "1" && (!process.env.INSPECTOR_API_URL ||
      !process.env.INSPECTOR_ORIGIN?.startsWith("https://"))) return respond({}, 404);
  if (process.env.DEMO_MODE !== "true" || !password || password.length < 16 ||
      !token || password === token) return respond({error: "Inspector disabled"}, 404);
  if (request.headers.get("x-inspector") !== "1" ||
      request.headers.get("origin") !== process.env.INSPECTOR_ORIGIN ||
      request.headers.get("content-type") !== "application/json") return respond({}, 403);

  const input = await request.json().catch(() => null);
  if (!input || typeof input.action !== "string") return respond({}, 400);
  const {action, id, query, confirm} = input;
  const sign = (expiry: number) => createHmac("sha256", token)
    .update(password + "." + expiry).digest("hex");
  const now = Math.floor(Date.now()/1000);
  const denied = () => respond({error:"Sign in again."},401);
  if (action === "login" || action === "logout") {
    const login = action === "login";
    if (login && (typeof input.password !== "string" || !equal(input.password,password))) return denied();
    const end = now + lifetime;
    const result = respond({ok:true});
    result.cookies.set(cookie, login ? end + "." + sign(end) : "", {
      httpOnly:true, secure:process.env.INSPECTOR_ORIGIN?.startsWith("https://"),
      path:"/inspector", sameSite:"strict", maxAge:login ? lifetime : 0,
    });
    return result;
  }

  const [deadline, signature] = (request.cookies.get(cookie)?.value ?? "").split(".");
  if (!signature || !(Number(deadline) > now) || !equal(signature,sign(Number(deadline)))) return denied();

  let path = "farmers";
  let method = "GET";
  let body;
  if (action !== "farmers") {
    if (typeof id !== "string" || !/^[a-f0-9-]{36}$/.test(id)) return respond({},400);
    if (["memories","trace","briefing","search"].includes(action)) {
      path = "farmers/" + id + "/" + action;
      if (action === "search") {
        if (typeof query !== "string" || query.length > 200) return respond({},400);
        method = "POST";
        body = JSON.stringify({query});
      }
    } else if (["reset","followup-now","alert"].includes(action)) {
      method = "POST";
      path = "demo/" + action + "?farmer_id=" + id;
      if (action === "reset") {
        if (confirm !== id) return respond({},409);
        path += "&confirm=" + id;
      }
      if (action === "alert") path += "&region=Gosaba&event_id=" + crypto.randomUUID();
    } else return respond({},400);
  }

  try {
    const api = await fetch((process.env.INSPECTOR_API_URL || "http://127.0.0.1:8000") + "/admin/" + path, {
      method, body, cache:"no-store", redirect:"error", signal:AbortSignal.timeout(45000),
      headers:{"X-Admin-Token":token,"Content-Type":"application/json"},
    });
    if (!api.ok) {
      const reason = api.status === 409 ? (await api.json()).detail : "Unable to load demo data.";
      return respond({error:reason},api.status === 401 ? 502 : api.status);
    }
    return respond(await api.json());
  } catch {
    return respond({error:"Inspector API unavailable. Check the demo server."},502);
  }
}
