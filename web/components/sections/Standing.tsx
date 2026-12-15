"use client";

import { useEffect, useRef } from "react";
import { fieldLabel } from "@/lib/fields";
import { viewStanding } from "@/lib/ratings";
import type { NeighborCard, ResumeVersion } from "@/lib/types";
import { useLadder } from "../LadderProvider";

const RELATION = {
  same: "Same band",
  above: "One band above",
  below: "One band below",
} as const;

function ordinal(n: number): string {
  const tens = n % 100;
  if (tens >= 11 && tens <= 13) return `${n}th`;
  switch (n % 10) {
    case 1:
      return `${n}st`;
    case 2:
      return `${n}nd`;
    case 3:
      return `${n}rd`;
    default:
      return `${n}th`;
  }
}

function companyKey(company: string | null): string {
  if (!company || !company.trim()) return "";
  const words = company
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  const suffixes = new Set(["inc", "llc", "ltd", "corp", "corporation", "co", "company", "pvt", "limited", "plc"]);
  while (words.length > 1 && suffixes.has(words[words.length - 1] ?? "")) words.pop();
  return words.join(" ");
}

function uniqueNeighbors(cards: readonly NeighborCard[]): NeighborCard[] {
  const seen = new Set<string>();
  const unique: NeighborCard[] = [];
  for (const card of cards) {
    const key = companyKey(card.company) || "__blank__";
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(card);
  }
  return unique;
}

export function Standing({ version }: { version: ResumeVersion }) {
  const { scoreView, major } = useLadder();
  const standing = viewStanding(version, scoreView, major);
  const peak = Math.max(1, ...standing.histogram.map((band) => band.count));
  const percentile =
    standing.percentile == null ? null : Math.round(standing.percentile * 100);
  const place =
    scoreView === "overall"
      ? "resumes"
      : `${fieldLabel(major).toLowerCase()} resumes`;
  const lead =
    standing.status === "placing"
      ? `Placing this resume · ${standing.matchesPlayed} of ${standing.matchBudget} matchups.`
      : standing.status === "unrated"
        ? "Not rated on this ladder yet."
        : percentile == null
          ? "You're the first placed resume on this ladder."
          : `About the ${ordinal(percentile)} percentile of ${place}.`;
  const neighbors = uniqueNeighbors(standing.neighbors);
  const scrollerRef = useRef<HTMLDivElement>(null);
  const activeBandRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const band = activeBandRef.current;
    const scroller = scrollerRef.current;
    if (!band || !scroller) return;
    const left = band.offsetLeft - (scroller.clientWidth - band.offsetWidth) / 2;
    scroller.scrollTo({ left: Math.max(0, left), behavior: "smooth" });
  }, [standing.band]);

  return (
    <div className="mt-5 rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
            Around you
          </p>
          <h3 className="font-display mt-2 text-[1.8rem] leading-none text-ink">{standing.band}</h3>
        </div>
        <p className="max-w-sm text-[0.88rem] leading-snug text-olive">
          {lead}
          {standing.status === "provisional"
            ? " Provisional — a few matchups are still running."
            : ""}
        </p>
      </div>

      {standing.status === "unrated" ? null : (
        <>
          <div ref={scrollerRef} className="mt-6 flex gap-1.5 overflow-x-auto pb-1">
            {standing.histogram.map((band) => {
              const active = band.label === standing.band;
              return (
                <div
                  key={band.id || band.label}
                  ref={active ? activeBandRef : undefined}
                  className="min-w-[4.4rem] flex-1 text-center"
                >
                  <div className="flex h-20 items-end">
                    <div
                      className={`w-full rounded-t-lg ${active ? "bg-clay" : "bg-bark/15"}`}
                      style={{ height: `${Math.max(8, (band.count / peak) * 100)}%` }}
                    />
                  </div>
                  <p className={`mt-2 font-mono text-[0.62rem] ${active ? "text-ink" : "text-taupe"}`}>
                    {band.count}
                  </p>
                  <p className="mt-1 text-[0.58rem] leading-tight text-olive">{band.label}</p>
                </div>
              );
            })}
          </div>
          <p className="mt-3 text-[0.78rem] leading-snug text-olive">
            The bars include example resumes from the public set, so the shape stays filled in.
          </p>

          <p className="mt-5 text-[0.86rem] text-olive">
            {version.company ? `Your card shows ${version.company}` : "Your card has no company."}
          </p>

          {neighbors.length > 0 ? (
            <ul className="mt-4 grid gap-3 sm:grid-cols-2">
              {neighbors.map((card, index) => (
                <li key={`${card.company ?? "anon"}-${card.relation}-${index}`} className="rounded-2xl bg-cream/70 px-4 py-3">
                  <p className="text-[0.95rem] text-ink">{card.company ?? "Company not listed"}</p>
                  <p className="mt-1 font-mono text-[0.72rem] text-taupe">{RELATION[card.relation]}</p>
                </li>
              ))}
            </ul>
          ) : standing.status !== "placing" ? (
            <p className="mt-5 text-[0.86rem] text-olive">No other resumes in the neighboring bands yet.</p>
          ) : null}
        </>
      )}

      {standing.status === "error" && standing.message ? (
        <p role="alert" className="mt-4 text-[0.86rem] text-clay">
          {standing.message}
        </p>
      ) : null}
    </div>
  );
}
