"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { ArrowRight, BookOpen, Clock3, CloudLightning, Fingerprint, Leaf, LockKeyhole, LogOut, RefreshCw, Search, Trash2 } from "lucide-react";
import s from "./inspector.module.css";

type Farmer = { id: string; channel: string; pending: boolean };
type Entry = { day: string | null; kind: string; title: string; content: string; source: string };
type Trace = { id: number; at: string; kind: string; ms: number; flags: string[]; sources: string[]; stages: { name: string; ms: number }[] };
type Hit = { memory_id: string; content: string; created_at?: string; metadata?: { source_id?: string } };
type Data = { memories?: Entry[]; traces?: Trace[]; briefing?: string };
const tabs = { memories: "Timeline", trace: "Turn trace", briefing: "Briefing" };
type Tab = keyof typeof tabs;
const controls = {
  "followup-now": "Bring follow-up forward",
  alert: "Simulate Gosaba alert",
  reset: "Reset test farmer",
};
type Action = keyof typeof controls;

async function api(action: string, data: Record<string,string> = {}, signal?: AbortSignal) {
  const res = await fetch("/inspector/api", {
    method: "POST", headers: { "Content-Type": "application/json", "X-Inspector":"1" },
    body: JSON.stringify({action, ...data}), signal,
  });
  if (res.status === 401 && action !== "login") {
    window.location.reload();
    throw new Error("Session expired.");
  }
  const result = await res.json();
  if (!res.ok) throw new Error(res.status === 401 ? "Check your inspector password." : result.error || "Request declined.");
  return result;
}

function stamp(date: string) {
  return new Date(date).toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Kolkata"}) + " IST";
}

export default function Inspector() {
  const [farmers, setFarmers] = useState<Farmer[] | null>(null);
  const [index, choose] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load(password?: string) {
    setBusy(true);
    setError("");
    try {
      if (password) await api("login",{password});
      const list = await api("farmers");
      choose(0);
      setFarmers(list);
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  const selected = farmers?.[index];

  return <main lang="en" className={farmers ? s.shell : s.welcome}>
    <header className={s.bar}>
      <div><Image alt="" src="/brand.png" width={40} height={40} /> Foshol Khata</div>
      {farmers && <button onClick={async () => {
        setFarmers(null);
        try { await api("logout"); } catch { setError("Sign-out failed. Close this browser session."); }
      }}><LogOut/>Sign out</button>}
    </header>
    {!farmers ? <form className={s.login} onSubmit={e => {
      e.preventDefault();
      void load(String(new FormData(e.currentTarget).get("password")));
    }}>
      <span className={s.label}><LockKeyhole/> Private demo</span>
      <h1>Diary <em>inspector</em></h1>
      <p>Review field records, trace a reply and test reminders with disposable accounts.</p>
      <label>Inspector password<input required type="password" autoComplete="current-password" name="password"/></label>
      <button className={s.primary} disabled={busy}>{busy ? "Opening…" : "Open inspector"}<ArrowRight/></button>
    </form> : <section className={s.content}>
      <div className={s.head}>
        <div><span className={s.label}><Leaf/> Private demo</span><h1>Diary <em>inspector</em></h1></div>
        {selected && <label>Test farmer<select value={index} onChange={e=>choose(Number(e.target.value))}>
          {farmers.map((f,i)=><option key={f.id} value={i}>{f.channel==="inspector"?"Seeded":"Telegram"} · {f.id.slice(0,8)}</option>)}
        </select></label>}
      </div>
      {selected ? <Workspace key={selected.id} farmer={selected} reset={() => {
        setFarmers(current=>current?.filter(f=>f.id!==selected.id) ?? null);
        choose(0);
      }}/> : <div className={s.panel}><h2>No test farmers</h2><p>Seed a demo diary or allow a disposable Telegram account in the demo server settings.</p>
        <button onClick={()=>load()} disabled={busy}><RefreshCw/>Reload</button></div>}
    </section>}
    {error && <p className={s.error} role="alert">{error}</p>}
  </main>;
}

function Workspace({farmer, reset}: {farmer: Farmer; reset: ()=>void}) {
  const {id} = farmer;
  const [tab,setTab] = useState<Tab>("memories");
  const [query,search] = useState("");
  const [revision,refresh] = useState(0);
  const [action,confirm] = useState<Action|null>(null);
  const [notice,notify] = useState("");
  const [working,lock] = useState(false);
  const [pending,setPending] = useState(farmer.pending);
  const synthetic = farmer.channel === "inspector";

  async function run() {
    if (!action) return;
    lock(true);
    notify("");
    try {
      const result = await api(action,{id,confirm:id});
      if (action==="reset") {reset();return;}
      notify(action==="alert" ? (result.queued ? "SIMULATED alert queued." : "No active hosted drill. Join with /drill first.") :
        "Follow-up due " + stamp(result.due) + ". Delivery requires a running Telegram worker.");
    } catch(e) {
      if (action==="reset") setPending(true);
      notify((e as Error).message);
    } finally {lock(false);confirm(null);}
  }

  return <div className={s.grid}>
    <section className={s.panel}>
      <nav aria-label="Diary views">
        {(Object.keys(tabs) as Tab[]).map(key=><button key={key} aria-pressed={tab===key} onClick={()=>{setTab(key);search("");}}>{tabs[key]}</button>)}
        <button aria-label="Refresh current view" onClick={()=>refresh(revision+1)}><RefreshCw/></button>
      </nav>
      {tab==="memories" && <form className={s.search} onSubmit={e=>{
        e.preventDefault(); search(String(new FormData(e.currentTarget).get("query")).trim());refresh(revision+1);
      }}>
        <input name="query" aria-label="Search Geniffy" maxLength={200} placeholder="Search this diary…" onChange={e=>{if(!e.target.value) search("");}}/>
        <button aria-label="Search" className={s.primary}><Search/></button>
      </form>}
      {pending ? <p>Deletion pending. Retry reset to finish erasing this diary.</p> :
        <Records key={JSON.stringify([tab,query,revision])} id={id} tab={tab} query={query}/>}
    </section>
    <aside>
      <div className={s.identity}><Fingerprint/><h2>{synthetic?"Seeded diary":"Telegram diary"}</h2>
        <code>user_{id}</code>
        <p>{synthetic?"Fictional history stored in Geniffy. No Telegram recipient.":"Disposable test account. Timing changes can send a Telegram message."}</p>
      </div>
      <div className={s.panel}>
        <h2>Demo controls</h2>
        <p>Only for {id.slice(0,8)}. Quiet hours still apply.</p>
        {(Object.keys(controls) as Action[]).map(key=><button key={key} className={key==="reset"?s.danger:s.control}
          disabled={working || (key!=="reset" && (synthetic || pending))}
          onClick={()=>{notify("");confirm(key);}}>
          {key==="reset"?<Trash2/>:key==="alert"?<CloudLightning/>:<Clock3/>}{controls[key]}
        </button>)}
        {action && <div className={s.confirm}>
          <strong>{controls[action]} · {id.slice(0,8)}?</strong>
          <p>{action==="reset"?"Permanently erase this diary, simulations, reminders and traces.":action==="alert"?"Queue a SIMULATED alert for an enrolled Gosaba test chat.":"Compress time for the earliest pending reminder."}</p>
          <button disabled={working} className={s.primary} onClick={run}>{working?"Working…":"Confirm"}</button>
          <button disabled={working} onClick={()=>confirm(null)}>Cancel</button>
        </div>}
        <p role="status">{notice}</p>
      </div>
    </aside>
  </div>;
}

function Records({id,tab,query}:{id:string;tab:Tab;query:string}) {
  const [data,setData] = useState<Data|null>(null);
  const [error,setError] = useState("");
  useEffect(()=>{
    const request = new AbortController();
    api(query?"search":tab,{id,query},request.signal).then(result=>{
      if (!query) return setData(result);
      setData({memories:result.map((hit:Hit)=>({
        title:"Memory " + hit.memory_id, kind:"Match",content:hit.content,
        day:hit.created_at?.slice(0,10), source:hit.metadata?.source_id || hit.memory_id,
      }))});
    }).catch(e=>{if(!request.signal.aborted)setError(e.message);});
    return ()=>request.abort();
  },[id,tab,query]);
  if(error) return <p role="alert">{error}</p>;
  if(!data) return <p role="status">Reading {tabs[tab].toLowerCase()}…</p>;
  if(tab==="briefing") return <article><h2><BookOpen/> Geniffy briefing</h2><p className={s.brief}>{data.briefing || "No briefing yet."}</p></article>;
  if(data.traces) return data.traces.length ? data.traces.map(t=><details key={t.id}>
    <summary>{t.kind} · {stamp(t.at)} <b>{t.ms} ms</b></summary>
    {t.stages.map((stage,i)=><p className={s.stage} key={i}>{stage.name}<span>{stage.ms} ms</span></p>)}
    <p>Safety flags · {t.flags.join(", ") || "None"}</p>
    {t.sources.map(src=>src.startsWith("https://")?<a key={src} href={src} target="_blank" rel="noreferrer">{src}</a>:<code key={src}>{src}</code>)}
  </details>) : <p>No recorded turns yet.</p>;
  return data.memories?.length ? <ol className={s.timeline}>
    {data.memories.map((item,i)=><li key={i}>
      <span>{item.day || "Undated"} · {item.kind}</span>
      <h2>{item.title}</h2><p>{item.content}</p><code>{item.source}</code>
    </li>)}
  </ol> : <p>{query?"No matching memories.":"No confirmed records yet."}</p>;
}
