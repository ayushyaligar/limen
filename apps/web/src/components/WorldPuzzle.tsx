"use client";
// The World Puzzle map: real country outlines with jigsaw knobs cut into their
// borders, so the world reads as an assembled puzzle. Countries with tech
// openings are coloured by how many they have; home (India) is cream; the rest
// are camo greens. Hover lifts a country off the board, click opens its card
// and puts the Limen doorway on it.
//
// All geometry (outlines + knobs) is precomputed by
// scripts/build-world-map.mjs. No map library ships to the browser.
//
// Map styles live inline in this file, not in globals.css, so the map never
// depends on a stylesheet reload.

import Link from "next/link";
import { memo, useEffect, useMemo, useState } from "react";

import { BeforeYouChoose, NOTES_ID } from "@/components/BeforeYouChoose";
import { SalaryPanel } from "@/components/SalaryPanel";
import { getJSON } from "@/lib/api";
import { type CountryStats, type CountrySummary, classOf, quantileBreaks } from "@/lib/countries";
import { inSentence } from "@/lib/notes";
import type { Level } from "@/lib/salaries";
import world from "@/data/world-map.json";

type Shape = { code: string | null; name: string; d: string; cx: number; cy: number; area: number };
const SHAPES = world.countries as Shape[];

const HOME = "IN";
// World Puzzle tokens.
const RAMP = ["#5e4630", "#8a5c34", "#b56e38", "#e58c46"]; // openings, low to high
const GREENS = ["#1f2b18", "#2e3b20", "#46542c", "#5f6a38"]; // the rest of the world
const PAPER = "#e8e2d0";
const INK = "#1e2419";
const SPRING = "cubic-bezier(0.2, 1.5, 0.4, 1)";
const SMALL_AREA = 30; // px²: below this a country also gets a dot you can hover
const fmt = new Intl.NumberFormat("en");

/** Stable pick from a list, so each country keeps its green across renders. */
function pick<T>(list: T[], key: string): T {
  let h = 2166136261;
  for (let k = 0; k < key.length; k++) h = Math.imul(h ^ key.charCodeAt(k), 16777619);
  return list[(h >>> 0) % list.length];
}

const LABEL_STYLE: React.CSSProperties = {
  fontFamily: "var(--font-archivo), sans-serif",
  fontStretch: "125%",
  fontSize: 10,
  fontWeight: 700,
  letterSpacing: "0.16em",
  fill: PAPER,
  stroke: INK,
  strokeWidth: 3,
  strokeLinejoin: "round",
  paintOrder: "stroke",
};

type Load = { state: "loading" } | { state: "error" } | { state: "ok"; data: CountrySummary };

export function WorldPuzzle() {
  const [scope, setScope] = useState<"v1" | "all">("v1");
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [hovered, setHovered] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  // Kept here, not in the card, so your level stays put as you hop between countries.
  const [level, setLevel] = useState<Level>("new grad");

  useEffect(() => {
    let alive = true;
    getJSON<CountrySummary>(`/countries/summary?scope=${scope}`)
      .then((data) => alive && setLoad({ state: "ok", data }))
      .catch(() => alive && setLoad({ state: "error" }));
    return () => {
      alive = false;
    };
  }, [scope]);

  const stats = useMemo(() => {
    const byCode = new Map<string, CountryStats>();
    if (load.state === "ok") for (const c of load.data.countries) byCode.set(c.code, c);
    return byCode;
  }, [load]);

  const breaks = useMemo(
    () =>
      quantileBreaks(
        // Colour by weighted demand, so a multi-country remote job isn't counted 15 times.
        [...stats.values()].filter((c) => c.code !== HOME).map((c) => c.demand),
        RAMP.length,
      ),
    [stats],
  );

  // Fill per country, recomputed only when the data changes (not on hover).
  const fills = useMemo(() => {
    const out = new Map<string, string>();
    for (const shape of SHAPES) {
      const key = shape.code ?? shape.name;
      if (shape.code === HOME) out.set(key, PAPER);
      else {
        const s = shape.code ? stats.get(shape.code) : undefined;
        out.set(key, s && s.tech_jobs > 0 ? RAMP[classOf(s.demand, breaks)] : pick(GREENS, key));
      }
    }
    return out;
  }, [stats, breaks]);

  const active = useMemo(() => {
    const out = new Set<string>([HOME]);
    for (const c of stats.values()) if (c.tech_jobs > 0) out.add(c.code);
    return out;
  }, [stats]);

  const lifted = hovered ?? selected;
  const liftedShapes = SHAPES.filter((s) => s.code && s.code === lifted);

  const meta = load.state === "ok" ? load.data : undefined;
  const card = selected ? stats.get(selected) : undefined;

  return (
    <section className="flex w-full max-w-6xl flex-col gap-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="label text-seam">View · Demand</p>
          <h2 className="heading text-2xl text-ink">Where the tech jobs are</h2>
        </div>
        <div role="group" aria-label="Countries shown" className="flex rounded-full bg-ink p-1">
          {(["v1", "all"] as const).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setScope(s)}
              aria-pressed={scope === s}
              className={`label rounded-full px-4 py-1.5 transition-colors ${
                scope === s ? "bg-accent text-ink" : "text-paper/70 hover:text-paper"
              }`}
            >
              {s === "v1" ? "8 launch countries" : "Everywhere"}
            </button>
          ))}
        </div>
      </header>

      {/* The card sits over the map on wide screens and under it on small ones. */}
      <div className="relative">
        <div className="relative overflow-hidden rounded-2xl bg-ground shadow-[inset_0_0_90px_rgba(30,36,25,0.35)]">
          {/* Layer 1: the whole puzzle. Memoised and on its own GPU layer, so
              hovering never redraws 240 outlines and the camo texture. */}
          <BaseMap
            fills={fills}
            active={active}
            stats={stats}
            onHover={setHovered}
            onSelect={setSelected}
          />

          {/* Layer 2: only what changes on hover: the lifted piece, its label, the doorway. */}
          <svg
            viewBox={`0 0 ${world.width} ${world.height}`}
            className="pointer-events-none absolute inset-0 h-auto w-full"
            aria-hidden
          >
            {liftedShapes.map((s, i) => {
              const fill = fills.get(s.code ?? s.name);
              return (
                <g key={`lift-${s.code}-${i}`}>
                  <path d={s.d} transform="translate(1.5 2.5)" fill={INK} fillOpacity={0.55} />
                  <g
                    style={{
                      transform: "translate(-2px, -5px)",
                      animation: `piece-lift 420ms ${SPRING} both`,
                    }}
                  >
                    <path d={s.d} fill={fill} stroke={PAPER} strokeWidth={1} strokeLinejoin="round" />
                    {selected === s.code && s.code !== HOME && i === 0 && (
                      <Doorway x={s.cx} y={s.cy} size={Math.sqrt(Math.max(s.area, 200)) * 0.5} />
                    )}
                  </g>
                </g>
              );
            })}
            {liftedShapes[0] && (
              <text
                x={liftedShapes[0].cx}
                y={liftedShapes[0].cy - Math.sqrt(liftedShapes[0].area) / 2 - 8}
                textAnchor="middle"
                style={LABEL_STYLE}
              >
                {lifted === HOME
                  ? "HOME"
                  : (stats.get(lifted!)?.name ?? liftedShapes[0].name).toUpperCase()}
              </text>
            )}
            <style>{`@keyframes piece-lift { from { transform: translate(0, 0); } }
              @media (prefers-reduced-motion: reduce) { g { animation: none !important; } }`}</style>
          </svg>

          {/* Paper grain over everything (static image, no per-frame cost). */}
          <div
            aria-hidden
            className="pointer-events-none absolute inset-0"
            style={{ backgroundImage: "url(/map/grain.png)", mixBlendMode: "overlay", opacity: 0.35 }}
          />

          {load.state === "error" && (
            <p className="absolute inset-x-0 bottom-4 mx-auto w-fit rounded-full bg-ink px-4 py-2 text-sm text-paper">
              Can&apos;t reach the API on :8000. Is uvicorn running?
            </p>
          )}
        </div>

        <CountryCard
          code={selected}
          stats={card}
          tracked={meta?.tracked_companies}
          level={level}
          onLevel={setLevel}
          onClose={() => setSelected(null)}
        />
      </div>

      {card?.in_v1 && <BeforeYouChoose key={card.code} code={card.code} name={inSentence(card.code, card.name)} />}

      <footer className="flex flex-wrap items-center justify-between gap-3 text-sm text-ink/80">
        <Legend breaks={breaks} />
        <p>
          {meta
            ? `Tech openings at ${meta.tracked_companies} tracked companies · snapshot ${
                meta.snapshot_at
                  ? new Date(meta.snapshot_at).toLocaleDateString("en-GB", { dateStyle: "medium" })
                  : "n/a"
              } · not all jobs in each country`
            : load.state === "loading"
              ? "Loading…"
              : ""}
        </p>
      </footer>
    </section>
  );
}

type BaseMapProps = {
  fills: Map<string, string>;
  active: Set<string>;
  stats: Map<string, CountryStats>;
  onHover: (code: string | null) => void;
  onSelect: (code: string | null) => void;
};

/**
 * The full puzzle board. React.memo + stable props mean it only re-renders
 * when the data changes; `will-change: transform` asks the browser to keep it
 * as a cached GPU layer, so the overlay can change without repainting it.
 */
const BaseMap = memo(function BaseMap({ fills, active, stats, onHover, onSelect }: BaseMapProps) {
  const labelFor = (code: string) => {
    const s = stats.get(code);
    return code === HOME
      ? `Home${s ? `: ${fmt.format(s.tech_jobs)} tech openings` : ""}`
      : `${s?.name ?? code}: ${fmt.format(s?.tech_jobs ?? 0)} tech openings`;
  };
  return (
    <svg
      viewBox={`0 0 ${world.width} ${world.height}`}
      className="block h-auto w-full"
      style={{ willChange: "transform" }}
      role="img"
      aria-label="World map as a jigsaw; countries with tech openings are coloured pieces"
    >
      <defs>
        <clipPath id="land">
          <path d={world.land} />
        </clipPath>
      </defs>

      {/* The board's shadow: the whole puzzle sits slightly above the table. */}
      <path d={world.land} transform="translate(1.5 2.5)" fill={INK} fillOpacity={0.45} />

      {/* Every country is a piece. */}
      {SHAPES.map((shape, i) => {
        const code = shape.code;
        const isActive = Boolean(code && active.has(code));
        return (
          <path
            key={`${code ?? shape.name}-${i}`}
            d={shape.d}
            fill={fills.get(code ?? shape.name)}
            stroke={PAPER}
            strokeOpacity={0.75}
            strokeWidth={0.45}
            strokeLinejoin="round"
            style={isActive ? { cursor: "pointer", outline: "none" } : undefined}
            {...(isActive && code
              ? {
                  tabIndex: 0,
                  role: "button",
                  "aria-label": labelFor(code),
                  onPointerEnter: () => onHover(code),
                  onPointerLeave: () => onHover(null),
                  onFocus: () => onHover(code),
                  onBlur: () => onHover(null),
                  onClick: () => onSelect(code),
                  onKeyDown: (e: React.KeyboardEvent) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect(code);
                    }
                  },
                }
              : {})}
          />
        );
      })}

      {/* Camo mottling over the land, and the cream coastline on top. */}
      <image
        href="/map/camo.webp"
        width={world.width}
        height={world.height}
        preserveAspectRatio="none"
        clipPath="url(#land)"
        opacity={0.3}
        pointerEvents="none"
      />
      <path d={world.land} fill="none" stroke={PAPER} strokeWidth={1} pointerEvents="none" />

      {/* Dots for countries too small to hover (Singapore, Luxembourg...). */}
      {SHAPES.filter((s) => s.area < SMALL_AREA && s.code && active.has(s.code)).map((s) => (
        <circle
          key={`dot-${s.code}`}
          cx={s.cx}
          cy={s.cy}
          r={3.5}
          fill={fills.get(s.code!)}
          stroke={PAPER}
          strokeWidth={1}
          style={{ cursor: "pointer" }}
          onPointerEnter={() => onHover(s.code)}
          onPointerLeave={() => onHover(null)}
          onClick={() => onSelect(s.code)}
        />
      ))}
    </svg>
  );
});

/** The Limen doorway (an arch) on the destination piece. */
function Doorway({ x, y, size }: { x: number; y: number; size: number }) {
  const s = Math.min(Math.max(size, 12), 30);
  const w = s * 0.34;
  const h = s * 0.56;
  const r = w / 2;
  return (
    <g pointerEvents="none">
      <path
        d={`M${x - r} ${y + h / 2} V${y - h / 2 + r} A${r} ${r} 0 0 1 ${x + r} ${y - h / 2 + r} V${y + h / 2} Z`}
        fill="#1e2419"
      />
      <rect x={x - 1} y={y + h / 2 - 3} width={2} height={3} fill="#c97a3a" />
    </g>
  );
}

/** Tiny jigsaw-piece swatch for the legend. */
function Swatch({ color }: { color: string }) {
  return (
    <svg viewBox="0 0 24 20" className="h-4 w-5" aria-hidden>
      <path
        d="M2 4h6.5c-1.5-3 1-4 3.5-4s5 1 3.5 4H22v12H2z"
        style={{ fill: color }}
        stroke="#1e2419"
        strokeOpacity={0.4}
      />
    </svg>
  );
}

function Legend({ breaks }: { breaks: number[] }) {
  const labels = breaks.length
    ? RAMP.map((_, i) => {
        const r = (n: number) => fmt.format(Math.round(n));
        if (i === 0) return `< ${r(breaks[0])}`;
        if (i === RAMP.length - 1) return `${r(breaks[i - 1])}+`;
        return `${r(breaks[i - 1])}–${r(breaks[i])}`;
      })
    : [];
  return (
    <ul className="flex flex-wrap items-center gap-3" aria-label="Colour key: weighted tech demand">
      {labels.map((label, i) => (
        <li key={label} className="flex items-center gap-1.5">
          <Swatch color={RAMP[i]} />
          <span className="font-mono text-xs">{label}</span>
        </li>
      ))}
      <li className="flex items-center gap-1.5">
        <Swatch color={PAPER} />
        <span className="font-mono text-xs">home</span>
      </li>
    </ul>
  );
}

function CountryCard({
  code,
  stats,
  tracked,
  level,
  onLevel,
  onClose,
}: {
  code: string | null;
  stats?: CountryStats;
  tracked?: number;
  level: Level;
  onLevel: (level: Level) => void;
  onClose: () => void;
}) {
  if (!code) return null;
  const isHome = code === HOME;
  const remoteShare =
    stats && stats.tech_jobs ? Math.round((100 * stats.remote_jobs) / stats.tech_jobs) : 0;
  return (
    <aside
      key={code}
      className="card-in mt-4 w-full rounded-xl bg-ink p-5 text-paper shadow-xl xl:absolute xl:top-4 xl:right-4 xl:mt-0 xl:w-80"
    >
      <div className="flex items-start justify-between gap-2">
        <h3 className="heading text-lg leading-tight">{stats?.name ?? (isHome ? "India" : code)}</h3>
        <button type="button" onClick={onClose} aria-label="Close" className="text-paper/60 hover:text-paper">
          ×
        </button>
      </div>
      {isHome && <p className="label mt-1 text-found">Home · where you start</p>}
      {stats && !stats.in_v1 && !isHome && <p className="label mt-1 text-seam">Outside v1 countries</p>}
      {stats ? (
        <>
          <p className="mt-3 flex items-baseline gap-2 text-sm text-paper/70">
            <span className="font-mono text-4xl text-accent">{fmt.format(stats.tech_jobs)}</span>
            tech openings
          </p>
          <dl className="mt-3 grid grid-cols-2 gap-y-1 text-sm">
            <dt className="text-paper/60" title="A job open in several countries counts as a share in each">
              Weighted demand
            </dt>
            <dd className="text-right font-mono">{fmt.format(Math.round(stats.demand))}</dd>
            <dt className="text-paper/60">Hiring companies</dt>
            <dd className="text-right font-mono">
              {stats.hiring_companies}
              {tracked ? ` / ${tracked}` : ""}
            </dd>
            <dt className="text-paper/60">Remote</dt>
            <dd className="text-right font-mono">{remoteShare}%</dd>
            <dt className="text-paper/60">Posted, last 30 days</dt>
            <dd className="text-right font-mono">{fmt.format(stats.posted_last_30d)}</dd>
          </dl>
          {stats.in_v1 && <SalaryPanel key={code} code={code} level={level} onLevel={onLevel} />}
          {stats.in_v1 && (
            <a
              href={`#${NOTES_ID}`}
              className="mt-3 block text-sm font-medium text-found underline underline-offset-4 hover:text-paper"
            >
              Read the warnings for {inSentence(stats.code, stats.name)}
            </a>
          )}
          {stats.in_v1 && (
            <Link
              href={`/skills?country=${stats.code}`}
              className="mt-3 block text-sm font-medium text-found underline underline-offset-4 hover:text-paper"
            >
              What to learn for {inSentence(stats.code, stats.name)}
            </Link>
          )}
        </>
      ) : (
        <p className="mt-4 text-sm text-paper/70">Switch to &ldquo;Everywhere&rdquo; to compare home with abroad.</p>
      )}
    </aside>
  );
}
