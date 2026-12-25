"use client";
// Pay for one country, inside its card. Rules from the product decisions:
//   - Always say whose pay it is. The US and Canada come from top tech
//     companies, the UK from all employers, so they can't be ranked.
//   - Show a range, never one magic number, and say when it is a rough guess.
//   - Too few salaries: say so, don't estimate.

import { useEffect, useState } from "react";

import { getJSON } from "@/lib/api";
import {
  type CountrySalaries,
  LEVELS,
  type Level,
  type SalaryEstimate,
  type SalaryScope,
  shortMoney,
} from "@/lib/salaries";

const WHOSE: Record<SalaryScope, string> = {
  tracked: "At top tech companies",
  market: "Across all employers",
};

type Load =
  | { state: "loading" }
  | { state: "error" }
  | { state: "ok"; data: CountrySalaries };

/** Mount with key={code}, so switching country starts from a clean slate. */
export function SalaryPanel({
  code,
  level,
  onLevel,
}: {
  code: string;
  level: Level;
  onLevel: (level: Level) => void;
}) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  useEffect(() => {
    let alive = true;
    getJSON<CountrySalaries>(`/salaries/${code}`)
      .then((data) => alive && setLoad({ state: "ok", data }))
      .catch(() => alive && setLoad({ state: "error" }));
    return () => {
      alive = false;
    };
  }, [code]);

  return (
    <section className="mt-5 border-t border-paper/15 pt-4" aria-label="Pay">
      <h4 className="text-sm text-paper/70">Software engineer pay, per year</h4>
      {load.state === "loading" && <p className="mt-2 text-sm text-paper/60">Loading pay…</p>}
      {load.state === "error" && (
        <p className="mt-2 text-sm text-paper/60">Pay didn&apos;t load. Close the card and try again.</p>
      )}
      {load.state === "ok" &&
        (load.data.status === "ok" && load.data.currency ? (
          <Pay data={load.data} currency={load.data.currency} level={level} onLevel={onLevel} />
        ) : (
          <NotEnough known={load.data.known_salaries} />
        ))}
    </section>
  );
}

function NotEnough({ known }: { known: number }) {
  return (
    <>
      <p className="mt-2 text-lg font-semibold">Not enough data yet</p>
      <p className="mt-1 text-sm text-paper/70">
        {known === 0
          ? "None of the job ads we track here say what they pay."
          : `Only ${known} job ${known === 1 ? "ad" : "ads"} here ${known === 1 ? "says" : "say"} what ${
              known === 1 ? "it pays" : "they pay"
            }. We need at least 100 to give a fair range.`}
      </p>
    </>
  );
}

function Pay({
  data,
  currency,
  level,
  onLevel,
}: {
  data: CountrySalaries;
  currency: string;
  level: Level;
  onLevel: (level: Level) => void;
}) {
  // If a country ever has both kinds, show the one that compares with the others.
  const group = data.based_on.find((g) => g.scope === "tracked") ?? data.based_on[0];
  const shown = data.estimates.filter(
    (e) => e.scope === group.scope && e.role === "software" && LEVELS.some((l) => l.id === e.level),
  );
  const estimate = shown.find((e) => e.level === level);

  return (
    <>
      <div className="mt-2 grid grid-cols-4 rounded-full bg-paper/10 p-0.5" role="group" aria-label="Experience level">
        {LEVELS.map((l) => (
          <button
            key={l.id}
            type="button"
            aria-pressed={level === l.id}
            onClick={() => onLevel(l.id)}
            className={`rounded-full py-1.5 text-xs font-medium transition-colors ${
              level === l.id ? "bg-accent text-ink" : "text-paper/75 hover:text-paper"
            }`}
          >
            {l.label}
          </button>
        ))}
      </div>

      {estimate ? (
        <Estimate estimate={estimate} all={shown} currency={currency} country={data.name} />
      ) : (
        <p className="mt-3 text-sm text-paper/70">Too few ads at this level to give a range yet.</p>
      )}

      <p className="mt-3 text-xs text-paper/60">
        <strong className="font-semibold text-found">{WHOSE[group.scope]}.</strong> Learned from{" "}
        {group.jobs.toLocaleString("en")} salaries at {group.companies} employers.
      </p>
    </>
  );
}

function Estimate({
  estimate,
  all,
  currency,
  country,
}: {
  estimate: SalaryEstimate;
  all: SalaryEstimate[];
  currency: string;
  country: string;
}) {
  const { p25, p50, p75 } = estimate.local;
  // One scale for all levels, so the bar slides as you change level.
  const low = Math.min(...all.map((e) => e.local.p25)) * 0.85;
  const high = Math.max(...all.map((e) => e.local.p75)) * 1.05;
  const at = (value: number) => (100 * (value - low)) / (high - low);

  return (
    <div aria-live="polite">
      <p className="mt-3 font-mono text-2xl text-accent">
        {shortMoney(p25, currency)} – {shortMoney(p75, currency)}
      </p>
      <p className="text-sm text-paper/70">
        Half of jobs pay this. Typical: {shortMoney(p50, currency)}
      </p>

      <div className="relative mt-3 h-2 overflow-hidden rounded-full bg-paper/10" aria-hidden>
        <div
          className="absolute inset-0 origin-left bg-accent transition-transform duration-500 ease-out motion-reduce:transition-none"
          style={{ transform: `translateX(${at(p25)}%) scaleX(${(at(p75) - at(p25)) / 100})` }}
        />
        <div
          className="absolute inset-0 transition-transform duration-500 ease-out motion-reduce:transition-none"
          style={{ transform: `translateX(${at(p50)}%)` }}
        >
          <span className="block h-full w-0.5 bg-paper" />
        </div>
      </div>

      {currency !== "USD" && (
        <p className="mt-3 text-sm text-paper/70">
          Buys about what {shortMoney(estimate.ppp_usd.p50, "USD")} buys in the US.
        </p>
      )}
      {estimate.thin && (
        <p className="mt-3 rounded-lg bg-paper/10 px-3 py-2 text-xs text-paper/85">
          <strong className="font-semibold">Rough guess.</strong>{" "}
          {estimate.similar_jobs === 0
            ? `No ads for this level in ${country} yet, so it leans on other levels and countries.`
            : `Only ${estimate.similar_jobs} matching ${
                estimate.similar_jobs === 1 ? "ad" : "ads"
              } so far, so it leans on other roles and levels.`}
        </p>
      )}
    </div>
  );
}
