"use client";

import { useCallback, useMemo, useState } from "react";
import type { ResumeVersion } from "@/lib/types";
import { viewScore, viewStanding, viewTitle, type ScoreView } from "@/lib/ratings";
import { Anatomy } from "../Anatomy";
import { EloChart } from "../EloChart";
import { ResumeLibrary } from "../ResumeLibrary";
import { useLadder } from "../LadderProvider";
import { Standing } from "./Standing";
import { Button } from "../ui/Button";
import { DeltaChip } from "../ui/DeltaChip";
import { Odometer } from "../ui/Odometer";
import { Reveal } from "../ui/Reveal";
import { Segmented } from "../ui/Segmented";
import { SectionHeader } from "../ui/SectionHeader";

type Range = "2M" | "4M" | "all";
const RANGE_MONTHS: Record<Exclude<Range, "all">, number> = { "2M": 2, "4M": 4 };
const RANGES = [
  { id: "2M", label: "2M" },
  { id: "4M", label: "4M" },
  { id: "all", label: "All" },
] as const;

function scoreOptions(majorLabel: string) {
  return [
    { id: "overall" as const, label: "Overall" },
    { id: "major" as const, label: majorLabel },
  ];
}

export function Rating() {
  const { history, scoreView, setScoreView, major, retryScore, scoreRun, removeVersion, demo, exitDemo } =
    useLadder();
  const title = viewTitle(scoreView, major);
  const scoreOf = useCallback(
    (version: ResumeVersion) => viewScore(version, scoreView, major),
    [scoreView, major],
  );
  const [range, setRange] = useState<Range>("all");
  const [activeId, setActiveId] = useState<string | null>(null);

  const versions = useMemo(() => {
    if (history.length === 0) return [];
    if (range === "all") return history;
    const last = new Date(history[history.length - 1].uploadedAt);
    const cutoff = new Date(last);
    cutoff.setMonth(cutoff.getMonth() - RANGE_MONTHS[range]);
    const inRange = history.filter((v) => new Date(v.uploadedAt) >= cutoff);
    return inRange.length >= 2 ? inRange : history.slice(-2);
  }, [history, range]);

  const chartVersions = versions.filter((version) => scoreOf(version) != null);
  const ladderCopy =
    scoreView === "overall"
      ? "This score is the shared ladder. The comparison names no major. Slide across the line to see what changed."
      : `This score is the ${title.toLowerCase()} ladder, shared by everyone in that major. Slide across the line to see what changed.`;

  if (history.length === 0) {
    return (
      <section id="rating" className="mx-auto max-w-[1180px] scroll-mt-28 px-5 py-20 sm:px-8 md:py-28">
        <SectionHeader
          index="02"
          label="Your rating"
          title={
            <>
              Your ELO, <em className="text-clay">over time.</em>
            </>
          }
        >
          Upload a resume and it is rated overall and on your major, eight matchups each.
        </SectionHeader>
        <div className="mt-8">
          <Segmented
            label="Score"
            options={scoreOptions(viewTitle("major", major))}
            value={scoreView}
            onChange={setScoreView}
          />
        </div>
      </section>
    );
  }

  const active = versions.find((v) => v.id === activeId) ?? versions[versions.length - 1];
  const index = history.findIndex((v) => v.id === active.id);
  const before = index > 0 ? history[index - 1] : undefined;
  const activeScore = scoreOf(active);
  const beforeScore = before ? scoreOf(before) : null;
  const firstScore = scoreOf(history[0]);
  const fieldDelta = activeScore != null && beforeScore != null ? activeScore - beforeScore : null;
  const totalGain = activeScore != null && firstScore != null ? activeScore - firstScore : null;
  const latest = history[history.length - 1];
  const latestRun = viewStanding(latest, scoreView);
  const running = scoreRun || latestRun.status === "placing";

  return (
    <section id="rating" className="mx-auto max-w-[1180px] scroll-mt-28 px-5 py-20 sm:px-8 md:py-28">
      <SectionHeader
        index="02"
        label="Your rating"
        title={<em className="text-clay">{title}</em>}
      >
        {ladderCopy}
      </SectionHeader>

      {demo ? (
        <div className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-2">
          <p role="status" className="text-[0.85rem] text-olive">
            Sample history
          </p>
          <button
            type="button"
            onClick={exitDemo}
            className="text-[0.85rem] text-ink underline decoration-bark/25 underline-offset-4"
          >
            Leave sample history
          </button>
        </div>
      ) : null}

      <div className="mt-12 grid min-w-0 gap-5 md:mt-16 lg:grid-cols-12">
        <Reveal className="glass min-w-0 rounded-[32px] p-5 sm:p-8 lg:col-span-8">
          <div className="flex min-w-0 flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
                {title} · {active.label}
                {demo ? (
                  <span className="ml-2 font-normal normal-case tracking-normal text-taupe">Sample</span>
                ) : null}
              </p>
              <div className="mt-1 flex max-w-full flex-wrap items-end gap-x-4 gap-y-2">
                {activeScore == null ? (
                  <p className="font-display text-[clamp(4rem,9vw,6.4rem)] leading-none text-ink">—</p>
                ) : (
                  <Odometer
                    value={activeScore}
                    className="font-display text-[clamp(4rem,9vw,6.4rem)] leading-none text-ink"
                  />
                )}
                <div className="mb-2 flex items-center gap-2">
                  {fieldDelta != null ? (
                    <DeltaChip delta={fieldDelta} suffix={before ? `vs ${before.label}` : undefined} />
                  ) : null}
                </div>
              </div>
              <p className="mt-2 text-[0.9rem] text-olive">
                {totalGain == null ? (
                  "Not rated on this ladder yet."
                ) : (
                  <>
                    {totalGain >= 0 ? "Up" : "Down"}{" "}
                    <span className="font-mono text-ink">{Math.abs(totalGain)}</span> since your first rated upload.
                  </>
                )}{" "}
                The ladder includes the calibration résumés.
              </p>
            </div>

            <div className="max-w-full overflow-x-auto">
              <Segmented
                label="Time range"
                size="sm"
                options={RANGES}
                value={range}
                onChange={(r) => {
                  setRange(r);
                  setActiveId(null);
                }}
              />
            </div>
          </div>

          <div className="mt-6 min-w-0 max-w-full">
            <Segmented
              className="w-full"
              label="Score"
              options={scoreOptions(viewTitle("major", major))}
              value={scoreView}
              onChange={(next: ScoreView) => {
                setScoreView(next);
                setActiveId(null);
              }}
            />
          </div>

          <div className="mt-6 -mx-1">
            {chartVersions.length > 0 ? (
              <EloChart
                key={`${range}-${scoreView}-${major}`}
                versions={chartVersions}
                history={history}
                scoreOf={scoreOf}
                seriesLabel={title}
                activeId={chartVersions.some((version) => version.id === active.id) ? active.id : chartVersions[chartVersions.length - 1].id}
                onActive={setActiveId}
              />
            ) : (
              <div className="rounded-3xl border border-dashed border-bark/20 px-5 py-8">
                <p className="text-[0.95rem] text-olive">
                  {title} has not been rated yet.
                  {demo ? " Sample history leaves it that way." : " Publishing starts this ladder."}
                </p>
                {demo ? null : (
                  <Button className="mt-4" disabled={running} onClick={() => void retryScore()}>
                    {running ? "Rating…" : `Rate latest for ${title}`}
                  </Button>
                )}
              </div>
            )}
          </div>
        </Reveal>

        <Reveal delay={0.1} className="min-w-0 rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-8 lg:col-span-4">
          <Anatomy version={active} before={before} />
        </Reveal>
      </div>
      {demo ? null : (
        <ResumeLibrary
          versions={history}
          onRemove={async (id) => {
            await removeVersion(id);
            setActiveId((current) => (current === id ? null : current));
          }}
        />
      )}
      <Standing version={active} />
    </section>
  );
}
