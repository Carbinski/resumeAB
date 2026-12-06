"use client";

import { useMemo, useState } from "react";
import { FIELD_BY_ID, FIELDS, fieldLabel } from "@/lib/fields";
import { placedFieldScore } from "@/lib/ratings";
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

function FieldLadders() {
  const { current, rateForField, fieldRun, user, demo } = useLadder();
  if (!user || demo) return null;
  return (
    <div className="mt-10 rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-7">
      <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
        Your ladders
      </p>
      <ul className="mt-4 grid gap-3">
        {FIELDS.map((item) => {
          const entry = current?.fields[item.id];
          const status = entry?.status;
          const placed = status === "rated" || status === "provisional";
          const running = status === "placing" || fieldRun === item.id;
          const line = !current
            ? "Upload a résumé to rate this ladder."
            : running
              ? "Rating…"
              : placed && entry?.elo != null
                ? `${entry.elo}${status === "provisional" ? " · provisional" : ""}`
                : status === "error"
                  ? entry?.message || "Could not rate this discipline."
                  : "Not rated";
          return (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-[1.05rem] text-ink">{item.label}</p>
                <p className="text-[0.82rem] text-olive">{line}</p>
              </div>
              {current && !placed && !running ? (
                <Button type="button" disabled={fieldRun != null} onClick={() => void rateForField(item.id)}>
                  Rate latest
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function Rating() {
  const { history, field, setField, rateForField, fieldRun, removeVersion, demo, exitDemo } = useLadder();
  const fieldOptions = FIELDS.map((item) => ({ id: item.id, label: item.label }));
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

  const chartVersions = versions.filter((version) => placedFieldScore(version, field) != null);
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
          Upload a resume and it is rated on your discipline, eight matchups at a time.
        </SectionHeader>
        <FieldLadders />
      </section>
    );
  }

  const active = versions.find((v) => v.id === activeId) ?? versions[versions.length - 1];
  const index = history.findIndex((v) => v.id === active.id);
  const before = index > 0 ? history[index - 1] : undefined;
  const activeScore = placedFieldScore(active, field);
  const beforeScore = before ? placedFieldScore(before, field) : null;
  const firstScore = placedFieldScore(history[0], field);
  const fieldDelta = activeScore != null && beforeScore != null ? activeScore - beforeScore : null;
  const totalGain = activeScore != null && firstScore != null ? activeScore - firstScore : null;

  return (
    <section id="rating" className="mx-auto max-w-[1180px] scroll-mt-28 px-5 py-20 sm:px-8 md:py-28">
      <SectionHeader
        index="02"
        label="Your rating"
        title={<em className="text-clay">{fieldLabel(field)}</em>}
      >
        This score is the {fieldLabel(field).toLowerCase()} ladder, shared by
        everyone in that discipline. Slide across the line to see what changed.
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
                {FIELD_BY_ID[field].label} · {active.label}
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
              label="Discipline"
              options={fieldOptions}
              value={field}
              onChange={setField}
            />
          </div>

          <div className="mt-6 -mx-1">
            {chartVersions.length > 0 ? (
              <EloChart
                key={range}
                versions={chartVersions}
                history={history}
                field={field}
                activeId={chartVersions.some((version) => version.id === active.id) ? active.id : chartVersions[chartVersions.length - 1].id}
                onActive={setActiveId}
              />
            ) : (
              <div className="rounded-3xl border border-dashed border-bark/20 px-5 py-8">
                <p className="text-[0.95rem] text-olive">
                  {FIELD_BY_ID[field].label} has not been rated yet.
                  {demo
                    ? " Sample history leaves it that way."
                    : " It uses the same eight-matchup budget, only when you ask for it."}
                </p>
                {demo ? null : (
                  <Button
                    className="mt-4"
                    disabled={fieldRun != null}
                    onClick={() => void rateForField(field)}
                  >
                    {fieldRun === field ? "Rating…" : `Rate latest for ${FIELD_BY_ID[field].label}`}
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
      <FieldLadders />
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
