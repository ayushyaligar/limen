import type { Metadata } from "next";

import { WorldPuzzle } from "@/components/WorldPuzzle";

export const metadata: Metadata = { title: "Map · Limen" };

// Server Component shell; only the map itself runs in the browser.
export default function MapPage() {
  return (
    <main className="flex flex-1 flex-col items-center gap-8 bg-ground px-4 py-10 text-ink sm:px-8">
      <div className="w-full max-w-6xl">
        <p className="label text-seam">Limen · Phase 1</p>
        <h1 className="heading text-4xl sm:text-5xl">The world puzzle</h1>
      </div>
      <WorldPuzzle />
    </main>
  );
}
