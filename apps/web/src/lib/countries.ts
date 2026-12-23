// Shapes returned by GET /countries/summary (mirrors the Pydantic models).
export type CountryStats = {
  code: string;
  name: string;
  in_v1: boolean;
  tech_jobs: number; // openings you could apply to from here (a 15-country job counts in each)
  demand: number; // weighted: a job listed in n countries counts 1/n in each
  hiring_companies: number;
  remote_jobs: number;
  posted_last_30d: number;
};

export type CountrySummary = {
  snapshot_at: string | null;
  tracked_companies: number;
  scope: "v1" | "all";
  countries: CountryStats[];
};

/**
 * Quantile classes: split the countries into `k` equal-sized groups by value.
 * Job counts are very skewed (the US has ~10x the next country), so a linear
 * scale would paint the US bright and everything else the same dull colour.
 * Ranking instead keeps differences between mid-sized countries visible.
 * Returns the upper bound of each class except the last.
 */
export function quantileBreaks(values: number[], k: number): number[] {
  const sorted = values.filter((v) => v > 0).sort((a, b) => a - b);
  if (sorted.length === 0) return [];
  const breaks: number[] = [];
  for (let i = 1; i < k; i++) {
    breaks.push(sorted[Math.min(sorted.length - 1, Math.floor((i * sorted.length) / k))]);
  }
  return breaks;
}

/** Which class (0 = lowest) a value falls in, given breaks from quantileBreaks. */
export function classOf(value: number, breaks: number[]): number {
  let i = 0;
  while (i < breaks.length && value >= breaks[i]) i++;
  return i;
}
