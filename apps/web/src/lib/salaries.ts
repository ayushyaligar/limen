// Shapes returned by GET /salaries/{code} (mirrors the Pydantic models).
type Range = { p25: number; p50: number; p75: number };

/** tracked = the tech companies we follow; market = everyone advertising on a national job site. */
export type SalaryScope = "tracked" | "market";

export type SalaryEstimate = {
  scope: SalaryScope;
  role: string;
  level: string;
  ppp_usd: Range;
  local: Range;
  similar_jobs: number;
  thin: boolean; // under 10 real salaries for this exact role and level
};

export type CountrySalaries = {
  code: string;
  name: string;
  status: "ok" | "not_enough_data";
  known_salaries: number;
  currency: string | null;
  computed_at: string | null;
  based_on: { scope: SalaryScope; jobs: number; companies: number }[];
  estimates: SalaryEstimate[];
};

export const LEVELS = [
  { id: "intern", label: "Intern" },
  { id: "new grad", label: "New grad" },
  { id: "mid", label: "Mid" },
  { id: "senior", label: "Senior" },
] as const;
export type Level = (typeof LEVELS)[number]["id"];

/** 40357, "GBP" -> "£40K". Canadian dollars read "CA$", never a bare "$". */
export function shortMoney(value: number, currency: string): string {
  return new Intl.NumberFormat("en", {
    style: "currency",
    currency,
    notation: "compact",
    maximumFractionDigits: 0,
  }).format(value);
}
