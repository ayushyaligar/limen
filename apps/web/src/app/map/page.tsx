import type { Metadata } from "next";
import Link from "next/link";

import { WorldPuzzle } from "@/components/WorldPuzzle";

export const metadata: Metadata = { title: "Map · Limen" };

// Server Component shell; only the map itself runs in the browser.
export default function MapPage() {
  return (
    <main className="flex flex-1 flex-col items-center gap-8 bg-ground px-4 py-10 text-ink sm:px-8">
      <div className="flex w-full max-w-6xl flex-wrap items-end justify-between gap-4">
        <div>
          <p className="label text-seam">Limen</p>
          <h1 className="heading text-4xl sm:text-5xl">The world puzzle</h1>
        </div>
        <Link href="/skills" className="py-2 font-semibold underline underline-offset-4">
          What to learn next
        </Link>
      </div>
      <WorldPuzzle />
    </main>
  );
}
