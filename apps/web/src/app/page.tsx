import Link from "next/link";

import { SystemStatus } from "@/components/SystemStatus";

// Server Component (no "use client"): static shell, rendered on the server.
// Only the status panel inside it ships JavaScript to the browser.
export default function Home() {
  return (
    <main className="relative flex flex-1 flex-col items-center justify-center gap-10 overflow-hidden bg-[#0b0a1a] px-6 py-24 text-white">
      {/* The "threshold" glow: a doorway of light. Placeholder until theme mock-ups. */}
      <div
        aria-hidden
        className="pointer-events-none absolute top-1/2 left-1/2 h-[70vh] w-[34vh] -translate-x-1/2 -translate-y-1/2 rounded-t-full bg-gradient-to-b from-amber-300/40 via-fuchsia-500/20 to-transparent blur-3xl"
      />
      <div className="relative flex flex-col items-center gap-3 text-center">
        <h1 className="text-6xl font-semibold tracking-tight sm:text-7xl">Limen</h1>
        <p className="max-w-md text-lg text-white/70">
          Where the jobs are, what they pay, and what it takes to get there.
        </p>
      </div>
      <SystemStatus />
      <Link
        href="/map"
        className="relative rounded-full bg-amber-300/90 px-6 py-2.5 font-medium text-[#0b0a1a] transition-transform hover:-translate-y-0.5"
      >
        Open the world map →
      </Link>
      <p className="relative font-mono text-xs text-white/40">Phase 0 · app shell</p>
    </main>
  );
}
