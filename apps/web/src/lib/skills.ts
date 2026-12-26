// Shapes returned by GET /skills and GET /skills/gap (mirrors the Pydantic models).
export type Piece = {
  name: string;
  category: string;
  asked_by: number;
  share: number;
  companies: number;
};
export type Pieces = { ads: number; companies: number; tools: Piece[]; topics: Piece[] };

export type Suggestion = {
  name: string;
  category: string;
  opens: number; // jobs you would match with this one skill, and don't today
  asked_by: number;
  companies: number;
  mostly: string | null; // the company behind more than half of `opens`
};
export type NextStep = Suggestion & {
  examples: { company: string; title: string; url: string | null }[];
  topics: string[];
};
export type JobLevel = "entry" | "early" | "all";
export type Gap = {
  have: string[];
  unknown: string[];
  ads: number;
  ads_with_tools: number;
  matches: number;
  next: NextStep | null;
  suggestions: Suggestion[];
  topics: { name: string; asked_by: number; share: number }[];
  levels: Record<JobLevel, number>;
  few_jobs: boolean;
};

export const JOB_LEVELS: { id: JobLevel; label: string; jobs: string }[] = [
  { id: "entry", label: "Entry level", jobs: "entry-level" },
  { id: "early", label: "Up to 2 years", jobs: "early-career" },
  { id: "all", label: "All levels", jobs: "tech" },
];

export const COUNTRIES: Record<string, string> = {
  US: "United States",
  GB: "United Kingdom",
  CA: "Canada",
  DE: "Germany",
  NL: "Netherlands",
  IE: "Ireland",
  AU: "Australia",
  SG: "Singapore",
};

export function gapPath(have: string[], country: string | null, level: JobLevel): string {
  const query = new URLSearchParams(have.map((name) => ["have", name]));
  if (country) query.append("country", country);
  query.append("level", level);
  return `/skills/gap?${query}`;
}

/** 1 -> "1 job", 5 -> "5 jobs"; with a kind: "5 entry-level jobs". */
export function jobs(count: number, kind = ""): string {
  return `${count.toLocaleString("en")} ${kind ? `${kind} ` : ""}${count === 1 ? "job" : "jobs"}`;
}

// The student's pieces, remembered in this browser only.
const KEY = "limen.skills";
const EMPTY: string[] = [];
let cache: { raw: string | null; have: string[] } = { raw: null, have: EMPTY };
let memory: string | null = null; // used when the browser blocks storage
const listeners = new Set<() => void>();

function read(): string | null {
  try {
    return window.localStorage.getItem(KEY) ?? memory;
  } catch {
    return memory;
  }
}

export const savedSkills = {
  subscribe(listener: () => void) {
    listeners.add(listener);
    window.addEventListener("storage", listener);
    return () => {
      listeners.delete(listener);
      window.removeEventListener("storage", listener);
    };
  },
  get(): string[] {
    const raw = read();
    if (raw !== cache.raw) {
      let have = EMPTY;
      try {
        const value: unknown = JSON.parse(raw ?? "[]");
        if (Array.isArray(value)) have = value.filter((v): v is string => typeof v === "string");
      } catch {
        // Not our data: start empty.
      }
      cache = { raw, have };
    }
    return cache.have;
  },
  getOnServer: () => EMPTY,
  set(have: string[]) {
    memory = JSON.stringify(have);
    try {
      window.localStorage.setItem(KEY, memory);
    } catch {
      // Private mode: `memory` keeps it until the tab closes.
    }
    listeners.forEach((listener) => listener());
  },
};
