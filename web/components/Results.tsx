"use client";

import { motion, useInView } from "motion/react";
import { useRef } from "react";
import { CATEGORY_BY_ID, OVERALL, type CategoryId } from "@/lib/categories";
import { cn } from "@/lib/cn";
import { formatPercent, verdictFor } from "@/lib/elo";
import { FIELD_BY_ID, isFieldId } from "@/lib/fields";
import { placedFieldScore } from "@/lib/ratings";
import type { CompareResult } from "@/lib/types";
import { CategoryGlyph } from "./ui/CategoryGlyph";
import { DeltaChip } from "./ui/DeltaChip";
import { EASE } from "./ui/Reveal";

export function Verdict({ result }: { result: CompareResult }) {
  const verdict = verdictFor(result.pB);
  const forRole =
    result.role === "overall"
      ? " overall"
      : isFieldId(result.role)
        ? ` for ${FIELD_BY_ID[result.role].label}`
        : "";
  const winPct = formatPercent(verdict === "a" ? 1 - result.pB : result.pB);

  const headline =
    verdict === "b" ? (
      <>
        B is <em className="text-clay">stronger.</em>
      </>
    ) : verdict === "a" ? (
      <>
        A is <em className="text-clay">stronger.</em>
      </>
    ) : (
      <>
        <em className="text-clay">Tossup.</em>
      </>
    );

  const sameResume = result.a.id === result.b.id;
  const advice = sameResume
    ? "These are the same résumé, so every matchup is even."
    : verdict === "b"
      ? "This change helped. It is worth keeping."
      : verdict === "a"
        ? "This change cost you points. Consider reverting it."
        : "Not enough signal either way. Try a bolder edit.";

  const detail =
    verdict === "tie"
      ? `Split ${formatPercent(1 - result.pB)} to ${formatPercent(result.pB)}${forRole}.`
      : `${verdict === "b" ? "B" : "A"} comes out ahead in ${winPct} of head-to-head matchups${forRole}.`;
  const leftScore = isFieldId(result.role) ? placedFieldScore(result.a, result.role) : null;
  const rightScore = isFieldId(result.role) ? placedFieldScore(result.b, result.role) : null;
  const eloDelta =
    leftScore != null && rightScore != null
      ? rightScore - leftScore
      : result.eloA != null && result.eloB != null
        ? result.eloB - result.eloA
        : null;

  return (
    <div className="text-center">
      <motion.h3
        className="font-display text-[clamp(3rem,8vw,6rem)] leading-[0.92] text-ink"
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1, ease: EASE }}
      >
        {headline}
      </motion.h3>
      <motion.div
        className="mt-4 flex flex-wrap items-center justify-center gap-x-3 gap-y-1"
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.9, ease: EASE, delay: 0.2 }}
      >
        {eloDelta != null ? <DeltaChip delta={eloDelta} suffix="ELO for B" /> : null}
        <span className="text-[1rem] text-olive">{detail}</span>
      </motion.div>
      <motion.p
        className="mt-1.5 text-[0.92rem] text-taupe"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.45 }}
      >
        {advice}
      </motion.p>
    </div>
  );
}

function DuelRow({
  label,
  glyph,
  color,
  pB,
  featured,
  index,
  hint,
}: {
  label: string;
  glyph?: CategoryId;
  color: string;
  pB: number;
  featured?: boolean;
  index: number;
  hint?: string;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const inView = useInView(ref, { once: true, margin: "0px 0px -8% 0px" });
  const verdict = verdictFor(pB);
  const pA = 1 - pB;
  const bWins = verdict === "b";
  const aWins = verdict === "a";

  const bar = (win: boolean) =>
    win ? color : verdict === "tie" ? "#AF9D8F" : "#D3BCB0";

  return (
    <li
      ref={ref}
      className={cn(
        featured && "rounded-[26px] bg-white/55 p-4 sm:p-6",
      )}
    >
      <div className="flex items-center justify-between gap-3">
        <span
          className={cn(
            "flex items-center gap-2.5 text-ink",
            featured ? "font-display text-[1.7rem] leading-none" : "text-[0.92rem]",
          )}
          title={hint}
        >
          {glyph ? (
            <span
              className="grid h-6 w-6 place-items-center rounded-full text-cream"
              style={{ background: color }}
            >
              <CategoryGlyph id={glyph} className="h-3.5 w-3.5" />
            </span>
          ) : null}
          {label}
        </span>
        <span
          className={cn(
            "rounded-full px-2.5 py-0.5 font-mono text-[0.68rem] uppercase tracking-[0.12em]",
            verdict === "tie" ? "bg-stone text-olive" : "bg-ink text-cream",
          )}
        >
          {verdict === "tie" ? "Tossup" : verdict === "b" ? "B wins" : "A wins"}
        </span>
      </div>

      <div className={cn("relative mt-3 flex items-center", featured ? "h-5" : "h-3")}>
        <div className="flex h-full w-1/2 justify-end overflow-hidden rounded-l-full bg-bark/[0.07]">
          <motion.div
            className="h-full rounded-l-full"
            style={{ background: bar(aWins) }}
            initial={{ width: 0 }}
            animate={{ width: inView ? `${pA * 100}%` : 0 }}
            transition={{ duration: 1.2, ease: EASE, delay: index * 0.08 }}
          />
        </div>
        <span className="z-10 h-[170%] w-[2px] bg-cream" aria-hidden />
        <div className="flex h-full w-1/2 justify-start overflow-hidden rounded-r-full bg-bark/[0.07]">
          <motion.div
            className="h-full rounded-r-full"
            style={{ background: bar(bWins) }}
            initial={{ width: 0 }}
            animate={{ width: inView ? `${pB * 100}%` : 0 }}
            transition={{ duration: 1.2, ease: EASE, delay: index * 0.08 }}
          />
        </div>
      </div>

      <div className="mt-1.5 flex justify-between font-mono text-[0.7rem]">
        <span className={aWins ? "text-ink" : "text-olive"}>A {formatPercent(pA)}</span>
        <span className={bWins ? "text-ink" : "text-olive"}>{formatPercent(pB)} B</span>
      </div>
    </li>
  );
}

export function Duels({ result }: { result: CompareResult }) {
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <h4 className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
          Quality by quality
        </h4>
        <span className="font-mono text-[0.7rem] text-taupe">P(stronger)</span>
      </div>
      <ul className="mt-4 space-y-5">
        <DuelRow
          featured
          index={0}
          label={OVERALL.label}
          color="#2A221C"
          pB={result.pB}
          hint={OVERALL.definition}
        />
        {result.categories.map((duel, i) => {
          const def = CATEGORY_BY_ID[duel.id];
          return (
            <DuelRow
              key={duel.id}
              index={i + 1}
              label={def.label}
              glyph={def.id}
              color={def.color}
              pB={duel.pB}
              hint={def.definition}
            />
          );
        })}
      </ul>
    </div>
  );
}
