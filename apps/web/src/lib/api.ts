// One place that knows where the API lives. Every fetch goes through here,
// so switching to the deployed API later is a one-line env change.
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function getJSON<T>(path: string, timeoutMs = 3000): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(timeoutMs), // don't hang forever if the API is down
  });
  if (!res.ok) throw new Error(`${path} → HTTP ${res.status}`);
  return res.json() as Promise<T>;
}
