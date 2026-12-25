"use client";
// The warnings for one country, in plain words, right under the map. They come
// from the API already ordered (most important first) and counted from real ads.

import { useEffect, useState } from "react";

import { getJSON } from "@/lib/api";
import type { CountryNotes } from "@/lib/notes";

type Load = { state: "loading" } | { state: "error" } | { state: "ok"; data: CountryNotes };

export const NOTES_ID = "before-you-choose";

/** Mount with key={code}, so switching country starts from a clean slate. */
export function BeforeYouChoose({ code, name }: { code: string; name: string }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  useEffect(() => {
    let alive = true;
    getJSON<CountryNotes>(`/countries/${code}/notes`)
      .then((data) => alive && setLoad({ state: "ok", data }))
      .catch(() => alive && setLoad({ state: "error" }));
    return () => {
      alive = false;
    };
  }, [code]);

  return (
    <section
      id={NOTES_ID}
      aria-labelledby={`${NOTES_ID}-title`}
      className="card-in scroll-mt-4 rounded-2xl bg-paper p-5 text-ink sm:p-7"
    >
      <h2 id={`${NOTES_ID}-title`} className="heading text-xl text-balance">
        Before you choose {name}
      </h2>
      {load.state === "loading" && <p className="mt-3 text-sm">Checking the job ads…</p>}
      {load.state === "error" && (
        <p className="mt-3 text-sm">
          The warnings for {name} didn&apos;t load. Close the card and open it again.
        </p>
      )}
      {load.state === "ok" && (
        <ul className="mt-5 grid gap-x-10 gap-y-5 md:grid-cols-2">
          {load.data.notes.map((note) => (
            <li key={note.kind}>
              <h3 className="font-semibold text-balance">{note.title}</h3>
              <p className="mt-1 max-w-prose text-sm leading-relaxed text-ink/85">{note.detail}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
