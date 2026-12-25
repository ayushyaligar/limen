// Shapes returned by GET /countries/{code}/notes (mirrors the Pydantic models).
export type CountryNote = { kind: string; title: string; detail: string };
export type CountryNotes = { code: string; name: string; notes: CountryNote[] };

/** "Germany", but "the United Kingdom" in the middle of a sentence. */
export function inSentence(code: string, name: string): string {
  return ["US", "GB", "NL"].includes(code) ? `the ${name}` : name;
}
