"use client";
// Client Component: this runs in the browser, so the request really goes
// browser → FastAPI → Postgres. That's what tests our CORS setting.

import { useEffect, useState } from "react";

import { getJSON } from "@/lib/api";

type DbHealth = { status: string; postgres: string; pgvector: string | null };
type State = "checking" | "ok" | "down";

type Check = { label: string; state: State; detail: string };

const INITIAL: Check[] = [
  { label: "API", state: "checking", detail: "…" },
  { label: "Postgres", state: "checking", detail: "…" },
  { label: "pgvector", state: "checking", detail: "…" },
];

async function runChecks(): Promise<Check[]> {
  // 1. Is the API process alive at all?
  try {
    await getJSON<{ status: string }>("/health");
  } catch {
    return [
      { label: "API", state: "down", detail: "not reachable on :8000" },
      { label: "Postgres", state: "down", detail: "unknown (API down)" },
      { label: "pgvector", state: "down", detail: "unknown (API down)" },
    ];
  }
  // 2. Can the API reach the database?
  try {
    const db = await getJSON<DbHealth>("/health/db");
    return [
      { label: "API", state: "ok", detail: "FastAPI :8000" },
      { label: "Postgres", state: "ok", detail: `v${db.postgres}` },
      db.pgvector
        ? { label: "pgvector", state: "ok", detail: `v${db.pgvector}` }
        : { label: "pgvector", state: "down", detail: "extension missing" },
    ];
  } catch {
    return [
      { label: "API", state: "ok", detail: "FastAPI :8000" },
      { label: "Postgres", state: "down", detail: "API can't reach DB" },
      { label: "pgvector", state: "down", detail: "unknown (DB down)" },
    ];
  }
}

const DOT: Record<State, string> = {
  checking: "bg-amber-400 animate-pulse",
  ok: "bg-emerald-400 shadow-[0_0_12px] shadow-emerald-400/70",
  down: "bg-rose-500",
};

export function SystemStatus() {
  const [checks, setChecks] = useState<Check[]>(INITIAL);

  useEffect(() => {
    let alive = true; // ignore results that arrive after unmount
    const tick = async () => {
      const next = await runChecks();
      if (alive) setChecks(next);
    };
    tick();
    const id = setInterval(tick, 5000); // re-check every 5s: stop Docker and watch it go red
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  return (
    <ul className="grid w-full max-w-md gap-2" aria-live="polite">
      {checks.map((c) => (
        <li
          key={c.label}
          className="flex items-center justify-between rounded-xl border border-white/10 bg-white/5 px-4 py-3 backdrop-blur"
        >
          <span className="flex items-center gap-3">
            <span className={`h-2.5 w-2.5 rounded-full ${DOT[c.state]}`} />
            <span className="font-medium">{c.label}</span>
          </span>
          <span className="font-mono text-sm text-white/60">{c.detail}</span>
        </li>
      ))}
    </ul>
  );
}
