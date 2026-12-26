import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { SkillGap } from "@/components/SkillGap";
import { COUNTRIES } from "@/lib/skills";

export const metadata: Metadata = { title: "What to learn next · Limen" };

export default function SkillsPage({ searchParams }: PageProps<"/skills">) {
  return (
    <main className="flex flex-1 flex-col items-center gap-8 bg-ground px-4 py-10 text-ink sm:px-8">
      <div className="flex w-full max-w-6xl flex-wrap items-end justify-between gap-4">
        <h1 className="heading text-4xl text-balance sm:text-5xl">Find your missing piece</h1>
        <Link href="/map" className="py-2 font-semibold underline underline-offset-4">
          World map
        </Link>
      </div>
      {/* The URL is only known per request; the heading above doesn't wait for it. */}
      <Suspense fallback={<p>Laying out the pieces…</p>}>
        <FromUrl searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

/** Opened from a country's card on the map as /skills?country=DE. */
async function FromUrl({ searchParams }: Pick<PageProps<"/skills">, "searchParams">) {
  const { country } = await searchParams;
  const code = typeof country === "string" ? country.toUpperCase() : "";
  return <SkillGap initialCountry={code in COUNTRIES ? code : null} />;
}
