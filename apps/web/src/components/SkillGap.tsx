"use client";
// The skill gap page. Decided by Ayush:
//   - Students tap puzzle pieces (tools) they know. Broad topics can be tapped too,
//     but are kept apart and never suggested as the next step.
//   - It leads with one clear next step, with the full list below.
//   - It opens on entry-level jobs. The wider market is the smaller "for later" line.

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";

import { PuzzlePiece } from "@/components/PuzzlePiece";
import { getJSON } from "@/lib/api";
import { inSentence } from "@/lib/notes";
import {
  COUNTRIES,
  type Gap,
  gapPath,
  JOB_LEVELS,
  type JobLevel,
  jobs,
  type NextStep,
  type Pieces,
  savedSkills,
} from "@/lib/skills";

const TRAY_SIZE = 36;
const ENOUGH_JOBS = 20; // the same as FEW_JOBS in the API
const fmt = new Intl.NumberFormat("en");

type Answer = { now: Gap; later: Gap | null };

export function SkillGap({ initialCountry }: { initialCountry: string | null }) {
  const have = useSyncExternalStore(savedSkills.subscribe, savedSkills.get, savedSkills.getOnServer);
  const [country, setCountry] = useState(initialCountry);
  const [level, setLevel] = useState<JobLevel>("entry");
  const [pieces, setPieces] = useState<Pieces | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [failed, setFailed] = useState(false);

  // The tray is the same whatever the filters, so pieces don't move under your finger.
  useEffect(() => {
    let alive = true;
    getJSON<Pieces>("/skills?level=all")
      .then((data) => alive && setPieces(data))
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    let alive = true; // a slow old answer must not replace a newer one
    Promise.all([
      getJSON<Gap>(gapPath(have, country, level)),
      level === "all" ? null : getJSON<Gap>(gapPath(have, country, "all")),
    ])
      .then(([now, later]) => {
        if (!alive) return;
        setAnswer({ now, later });
        setFailed(false);
      })
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
    };
  }, [have, country, level]);

  const toggle = (name: string) =>
    savedSkills.set(have.includes(name) ? have.filter((h) => h !== name) : [...have, name]);

  const topicNames = new Set(pieces?.topics.map((t) => t.name));
  const place = country ? ` in ${inSentence(country, COUNTRIES[country])}` : "";

  return (
    <div className="flex w-full max-w-6xl flex-col gap-10">
      <Filters
        level={level}
        onLevel={setLevel}
        country={country}
        onCountry={setCountry}
        counts={answer?.now.levels}
      />

      {failed && (
        <p role="alert" className="rounded-xl bg-ink px-5 py-3 text-sm text-paper">
          The job data didn&apos;t load. Start the API on port 8000, then reload this page.
        </p>
      )}

      <div className="grid items-start gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)]">
        <Board
          tools={have.filter((name) => !topicNames.has(name))}
          answer={answer}
          level={level}
          place={place}
          onRemove={toggle}
          onClear={() => savedSkills.set([])}
          onLevel={setLevel}
        />
        <div className="flex min-w-0 flex-col gap-10 lg:order-first">
          <Tray pieces={pieces} have={have} onToggle={toggle} />
          {pieces && <Topics pieces={pieces} answer={answer} have={have} onToggle={toggle} />}
        </div>
      </div>

      {answer && <Ranking gap={answer.now} level={level} place={place} />}
      {answer && <HowWeCount gap={answer.now} />}
      {answer?.now.next && have.length > 0 && <PhoneBar next={answer.now.next} />}
    </div>
  );
}

function Filters({
  level,
  onLevel,
  country,
  onCountry,
  counts,
}: {
  level: JobLevel;
  onLevel: (level: JobLevel) => void;
  country: string | null;
  onCountry: (country: string | null) => void;
  counts?: Gap["levels"];
}) {
  return (
    <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
      <div
        role="group"
        aria-label="Which jobs"
        className="grid w-full grid-cols-3 rounded-full bg-ink p-1 sm:w-auto"
      >
        {JOB_LEVELS.map((l) => (
          <button
            key={l.id}
            type="button"
            aria-pressed={level === l.id}
            onClick={() => onLevel(l.id)}
            className={`min-h-11 rounded-full px-3 text-sm leading-tight font-medium transition-colors sm:px-5 ${
              level === l.id ? "bg-accent text-ink" : "text-paper/80 hover:text-paper"
            }`}
          >
            {l.label}
            {counts && <span className="block text-xs opacity-80">{jobs(counts[l.id])}</span>}
          </button>
        ))}
      </div>
      <label className="flex min-h-11 items-center gap-3 text-sm font-medium">
        Country
        <select
          value={country ?? ""}
          onChange={(e) => onCountry(e.target.value || null)}
          className="h-11 rounded-lg border border-ink/60 bg-paper px-3 text-base text-ink"
        >
          <option value="">All 8 countries</option>
          {Object.entries(COUNTRIES).map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

/** Your pieces locked together, the missing one at the end, and what it would open. */
function Board({
  tools,
  answer,
  level,
  place,
  onRemove,
  onClear,
  onLevel,
}: {
  tools: string[];
  answer: Answer | null;
  level: JobLevel;
  place: string;
  onRemove: (name: string) => void;
  onClear: () => void;
  onLevel: (level: JobLevel) => void;
}) {
  const next = answer?.now.next;
  return (
    <section
      id="board"
      aria-label="Your board"
      className="scroll-mt-4 rounded-2xl bg-ink p-5 text-paper sm:p-7 lg:sticky lg:top-6"
    >
      <div className="flex min-h-11 items-center justify-between gap-3">
        <h2 className="font-semibold">Your board</h2>
        {tools.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            className="min-h-11 px-2 text-sm text-paper/75 underline underline-offset-4 hover:text-paper"
          >
            Clear the board
          </button>
        )}
      </div>
      <ul className="mt-2 flex flex-wrap gap-y-2 pr-3">
        {tools.map((name, i) => (
          <li key={name} className="piece-snap relative">
            <button
              type="button"
              onClick={() => onRemove(name)}
              aria-label={`Remove ${name}`}
              title="Tap to remove"
              className="block cursor-pointer rounded-sm"
            >
              <PuzzlePiece label={name} look="placed" first={i === 0} />
            </button>
          </li>
        ))}
        {next && (
          <li key={`next-${next.name}`} className="piece-snap" aria-label={`Missing piece: ${next.name}`}>
            <PuzzlePiece label={next.name} look="missing" first={tools.length === 0} />
          </li>
        )}
      </ul>

      <div aria-live="polite" className="mt-6">
        {answer ? (
          <Result
            answer={answer}
            started={tools.length > 0}
            level={level}
            place={place}
            onLevel={onLevel}
          />
        ) : (
          <p className="text-sm text-paper/75">Reading the job ads…</p>
        )}
      </div>
    </section>
  );
}

function Result({
  answer: { now, later },
  started,
  level,
  place,
  onLevel,
}: {
  answer: Answer;
  started: boolean;
  level: JobLevel;
  place: string;
  onLevel: (level: JobLevel) => void;
}) {
  const kind = JOB_LEVELS.find((l) => l.id === level)!.jobs;
  const next = now.next;
  // The next choice with enough jobs to learn from: in Germany, "up to 2 years" adds one.
  const wider = level === "entry" && now.levels.early >= ENOUGH_JOBS ? JOB_LEVELS[1] : JOB_LEVELS[2];
  return (
    <>
      <p className="heading text-3xl text-balance sm:text-4xl">
        {next
          ? started
            ? `Learn ${next.name} next`
            : `Start with ${next.name}`
          : now.ads_with_tools === 0
            ? "Too few jobs to say"
            : "No missing piece"}
      </p>
      {next ? (
        <p className="mt-3 text-lg text-balance">
          It opens {jobs(next.opens, started ? `more ${kind}` : kind)}
          {place}.
        </p>
      ) : (
        <p className="mt-3 text-lg text-balance">
          {now.ads_with_tools === 0
            ? `We found no ${kind} job${place} that names the tools it wants.`
            : now.matches === now.ads_with_tools
              ? `You already match every ${kind} job${place} that names its tools.`
              : `No single tool would open another ${kind} job${place}.`}
        </p>
      )}
      {started && now.ads_with_tools > 0 && (
        <p className="mt-1 text-paper/80">
          You match {fmt.format(now.matches)} of {fmt.format(now.ads_with_tools)} today.
        </p>
      )}

      {next && next.topics.length > 0 && (
        <p className="mt-4 text-sm text-paper/80">
          {next.opens === 1 ? "That job also expects" : "Those jobs also expect"} {list(next.topics)}.
        </p>
      )}
      {next?.mostly && next.opens > 1 && (
        <p className="mt-2 text-sm text-paper/80">Most of them are at one company, {next.mostly}.</p>
      )}

      {now.few_jobs && level !== "all" && (
        <div className="mt-5 rounded-lg bg-paper/10 px-4 py-3 text-sm">
          <p>
            {now.ads === 0 ? "There are no" : `There ${now.ads === 1 ? "is" : "are"} only`}{" "}
            {jobs(now.ads, kind).replace(/^0 /, "")}
            {place} right now{next ? ", so treat this as a hint" : ""}.
          </p>
          <button
            type="button"
            onClick={() => onLevel(wider.id)}
            className="mt-1 min-h-11 font-semibold text-found underline underline-offset-4 hover:text-paper"
          >
            {wider.id === "all" ? "Show all levels" : "Include jobs asking for up to 2 years"}
          </button>
        </div>
      )}

      {next && next.examples.length > 0 && (
        <div className="mt-5">
          <h3 className="text-sm font-semibold">{next.opens === 1 ? "The job" : "Some of the jobs"} it opens</h3>
          <ul className="mt-1 text-sm">
            {next.examples.map((job) => (
              <li key={`${job.company}-${job.title}`} className="border-b border-paper/15 last:border-0">
                {job.url ? (
                  <a
                    href={job.url}
                    target="_blank"
                    rel="noreferrer"
                    className="block py-2.5 hover:text-found"
                  >
                    <span className="underline underline-offset-4">{job.title}</span>
                    <span className="text-paper/70"> at {job.company}</span>
                  </a>
                ) : (
                  <span className="block py-2.5">
                    {job.title} <span className="text-paper/70">at {job.company}</span>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {later?.next && (
        <p className="mt-5 border-t border-paper/20 pt-4 text-sm text-paper/80">
          <strong className="font-semibold text-paper">For later: {later.next.name}.</strong>{" "}
          {later.next.name === next?.name
            ? `It stays the best step as you grow, opening ${jobs(later.next.opens)}${place} across all levels.`
            : `Across all levels it opens ${jobs(later.next.opens, "more")}${place}, most of them for people with experience.`}
        </p>
      )}
    </>
  );
}

function Tray({
  pieces,
  have,
  onToggle,
}: {
  pieces: Pieces | null;
  have: string[];
  onToggle: (name: string) => void;
}) {
  const [search, setSearch] = useState("");
  const [showAll, setShowAll] = useState(false);
  const wanted = search.trim().toLowerCase();
  const loose = pieces?.tools.filter((t) => !have.includes(t.name)) ?? [];
  const found = wanted ? loose.filter((t) => t.name.toLowerCase().includes(wanted)) : loose;
  const shown = wanted || showAll ? found : found.slice(0, TRAY_SIZE);

  return (
    <section aria-labelledby="tray-title">
      <h2 id="tray-title" className="text-xl font-semibold">
        Tap the tools you know
      </h2>
      <label className="mt-3 block max-w-sm">
        <span className="sr-only">Find a tool</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Find a tool, like Docker"
          className="h-11 w-full rounded-lg border border-ink/60 bg-paper px-3 text-base text-ink placeholder:text-ink/60"
        />
      </label>
      {!pieces && <p className="mt-5 text-sm">Laying out the pieces…</p>}
      <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-3">
        {shown.map((tool) => (
          <li key={tool.name}>
            <button
              type="button"
              onClick={() => onToggle(tool.name)}
              aria-label={`I know ${tool.name}`}
              className="piece-loose block cursor-pointer rounded-sm"
            >
              <PuzzlePiece label={tool.name} look="loose" />
            </button>
          </li>
        ))}
      </ul>
      {pieces && wanted && found.length === 0 && (
        <p className="mt-2 text-sm">
          {have.some((h) => h.toLowerCase().includes(wanted))
            ? "That one is already on your board."
            : "None of the job ads we track ask for that by name."}
        </p>
      )}
      {!wanted && found.length > TRAY_SIZE && (
        <button
          type="button"
          onClick={() => setShowAll(!showAll)}
          className="mt-4 min-h-11 font-semibold underline underline-offset-4"
        >
          {showAll ? "Show fewer tools" : `Show all ${found.length} tools`}
        </button>
      )}
    </section>
  );
}

const TOPICS_SHOWN = 10;

function Topics({
  pieces,
  answer,
  have,
  onToggle,
}: {
  pieces: Pieces;
  answer: Answer | null;
  have: string[];
  onToggle: (name: string) => void;
}) {
  const isTopic = new Set(pieces.topics.map((t) => t.name));
  const asked = answer?.now.topics ?? [];
  const top = asked.slice(0, TOPICS_SHOWN);
  // One you ticked stays visible even if these jobs rarely mention it.
  const ticked = have.filter((h) => isTopic.has(h) && !top.some((t) => t.name === h));
  const rows = [
    ...top,
    ...ticked.map((name) => asked.find((t) => t.name === name) ?? { name, asked_by: 0, share: 0 }),
  ];
  if (rows.length === 0) return null;
  return (
    <section aria-labelledby="topics-title">
      <h2 id="topics-title" className="text-xl font-semibold">
        Topics these jobs expect
      </h2>
      <p className="mt-1 max-w-prose text-sm">
        Bigger than one tool, and learned over time. Tick what you&apos;ve already studied. Topics
        don&apos;t change your match count.
      </p>
      <ul className="mt-4 grid gap-x-8 sm:grid-cols-2">
        {rows.map((topic) => {
          const known = have.includes(topic.name);
          return (
            <li key={topic.name}>
              <label className="flex min-h-11 cursor-pointer items-center gap-3 border-b border-ink/25 py-2">
                <input
                  type="checkbox"
                  checked={known}
                  onChange={() => onToggle(topic.name)}
                  className="size-5 shrink-0 accent-ink"
                />
                <span className="flex-1 leading-tight">{topic.name}</span>
                <span className="text-sm tabular-nums">{Math.round(100 * topic.share)}%</span>
              </label>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Ranking({ gap, level, place }: { gap: Gap; level: JobLevel; place: string }) {
  const rows = gap.suggestions.slice(0, 12);
  if (rows.length === 0) return null;
  const most = Math.max(...rows.map((r) => r.opens), 1);
  const kind = JOB_LEVELS.find((l) => l.id === level)!.jobs;
  return (
    <section aria-labelledby="ranking-title">
      <h2 id="ranking-title" className="text-xl font-semibold">
        Every next step, ranked
      </h2>
      <p className="mt-1 text-sm">
        How many more {kind} jobs{place} each tool would open, learned on its own.
      </p>
      <ol className="mt-4 border-t border-ink/40">
        {rows.map((row) => (
          <li
            key={row.name}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 border-b border-ink/25 py-3 sm:grid-cols-[11rem_minmax(0,1fr)_15rem]"
          >
            <span className="font-semibold">{row.name}</span>
            <span className="hidden h-3 sm:block" aria-hidden>
              <span
                className="block h-full origin-left bg-ink transition-transform duration-500 ease-out motion-reduce:transition-none"
                style={{ transform: `scaleX(${row.opens / most})` }}
              />
            </span>
            <span className="text-right text-sm tabular-nums sm:text-left">
              <strong className="font-semibold">opens {fmt.format(row.opens)}</strong>, asked for in{" "}
              {fmt.format(row.asked_by)}
            </span>
            {row.mostly && row.opens > 1 && (
              <span className="col-span-full text-sm sm:col-start-2">Mostly at {row.mostly}</span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

function HowWeCount({ gap }: { gap: Gap }) {
  return (
    <details className="max-w-prose pb-20 text-sm lg:pb-0">
      <summary className="min-h-11 cursor-pointer py-3 font-semibold">How we count</summary>
      <div className="flex flex-col gap-2 pb-2 leading-relaxed">
        <p>
          A job matches when you know at least half of the tools it asks for. &ldquo;Python, Java or
          Go&rdquo; counts as one, and any of them will do. It&apos;s a guide, not a promise of an
          interview.
        </p>
        <p>
          Entry level means internships, graduate and junior jobs, and ads that ask for a year or
          less. When an ad doesn&apos;t say, we only count it under all levels.
        </p>
        <p>
          These are {fmt.format(gap.ads)} job ads from the tech companies we track, not every job.{" "}
          <Link href="/map" className="font-semibold underline underline-offset-4">
            Compare the countries on the map
          </Link>
        </p>
      </div>
    </details>
  );
}

/** On a phone the board scrolls away while you tap pieces, so the answer follows you. */
function PhoneBar({ next }: { next: NextStep }) {
  const [boardInView, setBoardInView] = useState(true);
  useEffect(() => {
    const board = document.getElementById("board");
    if (!board) return;
    const observer = new IntersectionObserver(([entry]) => setBoardInView(entry.isIntersecting));
    observer.observe(board);
    return () => observer.disconnect();
  }, []);
  if (boardInView) return null;
  return (
    <a
      href="#board"
      className="fixed inset-x-0 bottom-0 z-10 flex min-h-14 items-center justify-between gap-3 border-t border-paper/20 bg-ink px-5 pb-[env(safe-area-inset-bottom)] text-paper lg:hidden"
    >
      <span className="truncate font-semibold">Learn {next.name} next</span>
      <span className="shrink-0 text-sm text-found">opens {jobs(next.opens, "more")}</span>
    </a>
  );
}

/** ["a", "b", "c"] -> "a, b and c", in lower case unless it is an abbreviation. */
function list(names: string[]): string {
  const words = names.map((n) => (/^[A-Z][a-z]/.test(n) ? n[0].toLowerCase() + n.slice(1) : n));
  return words.length < 2
    ? words.join("")
    : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}
