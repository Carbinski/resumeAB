"use client";

import { scaleLinear } from "d3-scale";
import { useId, useMemo, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { cn } from "@/lib/cn";
import { COLLEGE_AXIS_TICKS, collegeAxisScore, collegeRanking } from "@/lib/colleges";
import { jobPrestige, prestigeDomain } from "@/lib/employers";
import { FIELD_BY_ID, FIELD_IDS, type FieldId } from "@/lib/fields";
import { useElementWidth } from "@/lib/useElementWidth";
import { Segmented } from "../ui/Segmented";

export type PlotAxis = "prestige" | "college";

export interface PlotPoint {
  id: string;
  name: string;
  company: string | null;
  school: string | null;
  elo: number;
  provisional: boolean;
  scoreLabel: string;
  /** Major whose Elo and job prestige this point uses. Also the point color. */
  major: FieldId;
  self?: boolean;
  /** Pre-populated example résumé. Drawn differently from a real person. */
  example?: boolean;
}

const ELO_LO = 800;
const ELO_HI = 1500;

function eloDomain(values: readonly number[]): [number, number] {
  if (values.length === 0) return [ELO_LO, ELO_HI];
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  return [
    Math.min(ELO_LO, Math.floor((lo - 50) / 50) * 50),
    Math.max(ELO_HI, Math.ceil((hi + 50) / 50) * 50),
  ];
}

function shownCompany(company: string | null): string | null {
  const trimmed = company?.trim() ?? "";
  return trimmed ? trimmed : null;
}

function shownSchool(school: string | null): string | null {
  const trimmed = school?.trim() ?? "";
  return trimmed ? trimmed : null;
}

interface Placed extends PlotPoint {
  score: number;
  band: string | null;
  rank: number | null;
  x: number;
  y: number;
}

export function FriendsPlot({
  points,
  empty,
  eloCaption,
  extraPrestige = {},
  examplePrestige = {},
  sample = false,
}: {
  points: readonly PlotPoint[];
  empty: string;
  eloCaption: string;
  /** Scores fetched for real people. Example numbers are not in this map. */
  extraPrestige?: Readonly<Record<string, number>>;
  /** Example-only prestige. Real friends do not read this map. */
  examplePrestige?: Readonly<Record<string, number>>;
  /** Stand-in points. Real friends are not on this chart. */
  sample?: boolean;
}) {
  const [wrapRef, width] = useElementWidth<HTMLDivElement>(720);
  const [axis, setAxis] = useState<PlotAxis>("prestige");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [pinned, setPinned] = useState(false);
  const baseId = useId();
  const compact = width > 0 && width < 640;
  const height = compact ? 500 : 540;
  const margin = {
    top: 20,
    right: compact ? 14 : 22,
    bottom: 52,
    left: compact ? 44 : 52,
  };

  const geometry = useMemo(() => {
    if (width < 40) return null;
    const scored: { point: PlotPoint; score: number; band: string | null; rank: number | null }[] = [];
    let blank = 0;
    let waiting = 0;
    for (const point of points) {
      if (axis === "college") {
        const school = shownSchool(point.school);
        if (!school) {
          blank += 1;
          continue;
        }
        const place = collegeRanking(school);
        if (!place) {
          blank += 1;
          continue;
        }
        scored.push({ point, score: place.score, band: place.band, rank: place.rank });
        continue;
      }
      if (!shownCompany(point.company)) {
        blank += 1;
        continue;
      }
      const prestige = jobPrestige(
        point.company,
        point.major,
        point.example ? { ...examplePrestige, ...extraPrestige } : extraPrestige,
      );
      if (prestige == null) {
        waiting += 1;
        continue;
      }
      scored.push({ point, score: prestige, band: null, rank: null });
    }
    const [lo, hi] = eloDomain(scored.map((item) => item.point.elo));
    const [scoreLo, scoreHi] = prestigeDomain(scored.map((item) => item.score));
    const x = scaleLinear()
      .domain([lo, hi])
      .range([margin.left, width - margin.right]);
    const y = scaleLinear()
      .domain([scoreLo, scoreHi])
      .range([height - margin.bottom, margin.top]);
    const innerLeft = margin.left;
    const innerRight = width - margin.right;
    const placed: Placed[] = scored.map(({ point, score, band, rank }) => ({
      ...point,
      score,
      band,
      rank,
      x: x(point.elo),
      y: y(score),
    }));
    const groups = new Map<string, Placed[]>();
    for (const point of placed) {
      const key = `${point.score}:${Math.round(point.x)}`;
      const group = groups.get(key);
      if (group) group.push(point);
      else groups.set(key, [point]);
    }
    for (const group of groups.values()) {
      group.sort((a, b) => a.id.localeCompare(b.id));
      const mid = (group.length - 1) / 2;
      for (const [index, point] of group.entries()) {
        point.x = Math.min(innerRight, Math.max(innerLeft, point.x + (index - mid) * 18));
      }
    }
    placed.sort((a, b) => a.elo - b.elo || a.name.localeCompare(b.name));
    return {
      placed,
      x,
      y,
      ticks: x.ticks(compact ? 4 : 5),
      scoreTicks:
        axis === "college"
          ? COLLEGE_AXIS_TICKS.filter((tick) => {
              const [scoreLo, scoreHi] = y.domain();
              return tick.score >= scoreLo && tick.score <= scoreHi;
            })
          : y.ticks(compact ? 4 : 5).map((tick) => {
              const value = Math.round(tick);
              return { score: value, label: String(value) };
            }),
      blank,
      waiting,
    };
  }, [
    points,
    extraPrestige,
    examplePrestige,
    width,
    height,
    margin.left,
    margin.right,
    margin.top,
    margin.bottom,
    compact,
    axis,
  ]);

  const placed = geometry?.placed ?? [];
  if (geometry && activeId && !placed.some((point) => point.id === activeId)) {
    setActiveId(null);
    setPinned(false);
  }
  const active = placed.find((point) => point.id === activeId) ?? null;
  const nearby =
    active == null
      ? []
      : placed.filter(
          (point) =>
            point.id !== active.id && Math.hypot(point.x - active.x, point.y - active.y) < 30,
        );

  const pin = (id: string) => {
    if (pinned && activeId === id) {
      setPinned(false);
      setActiveId(null);
      return;
    }
    setPinned(true);
    setActiveId(id);
  };

  const focusPoint = (id: string) => {
    document.getElementById(`${baseId}-${id}`)?.focus();
  };

  const move = (from: Placed, dx: number, dy: number) => {
    const ordered =
      dx !== 0
        ? placed
        : [...placed].sort((a, b) => b.score - a.score || b.elo - a.elo);
    const index = ordered.findIndex((point) => point.id === from.id);
    const step = dx !== 0 ? dx : -dy;
    const next = ordered[Math.min(ordered.length - 1, Math.max(0, index + step))];
    if (!next || next.id === from.id) return;
    setPinned(true);
    setActiveId(next.id);
    focusPoint(next.id);
  };

  const showCenter =
    geometry != null && geometry.x.domain()[0] < 1000 && geometry.x.domain()[1] > 1000;

  const onKey = (event: ReactKeyboardEvent<HTMLButtonElement>, point: Placed) => {
    const dx = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    const dy = event.key === "ArrowUp" ? 1 : event.key === "ArrowDown" ? -1 : 0;
    if (event.key === "Escape") {
      event.preventDefault();
      setPinned(false);
      setActiveId(null);
      return;
    }
    if (!dx && !dy) return;
    event.preventDefault();
    move(point, dx, dy);
  };

  const title = sample
    ? points.some((point) => point.self)
      ? "You and example profiles"
      : "Example profiles"
    : points.some((point) => point.self)
      ? "You and friends"
      : "Friends";
  const majors = FIELD_IDS.filter((id) => placed.some((point) => point.major === id));

  return (
    <figure className="rounded-[32px] border border-bark/10 bg-white/40 p-4 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <figcaption className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
          {title}
        </figcaption>
        <p className="text-[0.78rem] text-olive">{eloCaption}</p>
      </div>
      <div className="mt-3">
        <Segmented
          size="sm"
          label="Y-axis"
          value={axis}
          onChange={(next) => {
            setAxis(next);
            setActiveId(null);
            setPinned(false);
          }}
          options={[
            { id: "prestige", label: "Job prestige" },
            { id: "college", label: "College ranking" },
          ]}
        />
      </div>

      <div
        ref={wrapRef}
        className="relative mt-2"
        style={{ height }}
        onMouseLeave={(event) => {
          if (pinned) return;
          const next = event.relatedTarget;
          if (next instanceof Node && event.currentTarget.contains(next)) return;
          if (event.currentTarget.contains(document.activeElement)) return;
          setActiveId(null);
        }}
        onClick={(event) => {
          if ((event.target as HTMLElement).closest("button")) return;
          setPinned(false);
          setActiveId(null);
        }}
      >
        {geometry ? (
          <svg
            width={width}
            height={height}
            viewBox={`0 0 ${width} ${height}`}
            aria-hidden="true"
            className="absolute inset-0"
          >
            {geometry.scoreTicks.map((tick) => {
              const row = geometry.y(tick.score);
              return (
                <g key={`${tick.label}-${tick.score}`}>
                  <line
                    x1={margin.left}
                    x2={width - margin.right}
                    y1={row}
                    y2={row}
                    stroke="#403926"
                    strokeOpacity={0.08}
                  />
                  <text
                    x={margin.left - 10}
                    y={row}
                    dy="0.32em"
                    textAnchor="end"
                    className="fill-olive font-mono text-[10px]"
                  >
                    {tick.label}
                  </text>
                </g>
              );
            })}
            {axis === "college"
              ? (
                  [
                    { score: collegeAxisScore(5), label: "T5" },
                    { score: collegeAxisScore(20), label: "T20" },
                    { score: collegeAxisScore(50), label: "T50" },
                  ] as const
                )
                  .filter((band) => {
                    const [lo, hi] = geometry.y.domain();
                    return band.score >= lo && band.score <= hi;
                  })
                  .map((band) => {
                    const row = geometry.y(band.score);
                    return (
                      <g key={band.label}>
                        <line
                          x1={margin.left}
                          x2={width - margin.right}
                          y1={row}
                          y2={row}
                          stroke="#403926"
                          strokeOpacity={0.28}
                          strokeDasharray="2 5"
                        />
                        <text
                          x={width - margin.right}
                          y={row - 4}
                          textAnchor="end"
                          className="fill-taupe font-mono text-[10px]"
                        >
                          {band.label}
                        </text>
                      </g>
                    );
                  })
              : null}
            {showCenter ? (
              <line
                x1={geometry.x(1000)}
                x2={geometry.x(1000)}
                y1={margin.top}
                y2={height - margin.bottom}
                stroke="#403926"
                strokeOpacity={0.35}
                strokeDasharray="2 5"
                strokeLinecap="round"
              />
            ) : null}
            {geometry.ticks.map((tick) => (
              <g key={tick}>
                {tick === 1000 ? null : (
                  <line
                    x1={geometry.x(tick)}
                    x2={geometry.x(tick)}
                    y1={margin.top}
                    y2={height - margin.bottom}
                    stroke="#403926"
                    strokeOpacity={0.08}
                  />
                )}
                <text
                  x={geometry.x(tick)}
                  y={height - margin.bottom + 20}
                  textAnchor="middle"
                  className="fill-olive font-mono text-[10px]"
                >
                  {tick}
                </text>
              </g>
            ))}
            <text
              x={width - margin.right}
              y={height - 8}
              textAnchor="end"
              className="fill-taupe font-mono text-[10px]"
            >
              Elo
            </text>
            <text
              x={4}
              y={12}
              textAnchor="start"
              className="fill-taupe font-mono text-[10px]"
            >
              {axis === "college" ? "College ranking" : "Job prestige"}
            </text>
          </svg>
        ) : null}

        <div role="group" aria-label={`${title}. ${eloCaption}. ${placed.length} plotted.`}>
          {placed.map((point) => {
            const company = shownCompany(point.company);
            const school = shownSchool(point.school);
            const selected = active?.id === point.id;
            const color = FIELD_BY_ID[point.major].color;
            const axisLabel =
              axis === "college"
                ? `${school ?? "no school listed"}, ${point.band ?? "Other"}${
                    point.rank != null ? `, rank ${point.rank}` : ""
                  }`
                : `${company ?? "no company listed"}, prestige ${point.score}`;
            return (
              <button
                key={point.id}
                id={`${baseId}-${point.id}`}
                type="button"
                className="absolute flex size-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full"
                style={{ left: point.x, top: point.y, zIndex: selected || point.self ? 2 : 1 }}
                aria-pressed={pinned && selected}
                aria-label={`${point.self ? "You, " : ""}${point.example ? "Example, " : ""}${point.name}, ${point.scoreLabel} ${point.elo}${
                  point.provisional ? ", provisional" : ""
                }, ${axisLabel}`}
                onMouseEnter={() => {
                  if (!pinned) setActiveId(point.id);
                }}
                onFocus={() => {
                  if (!pinned) setActiveId(point.id);
                }}
                onClick={() => pin(point.id)}
                onKeyDown={(event) => onKey(event, point)}
              >
                <span
                  className={cn(
                    "border-2",
                    point.example
                      ? "size-2.5 rotate-45 rounded-[1px]"
                      : point.self
                        ? "size-3.5 rounded-full"
                        : "size-2.5 rounded-full",
                    (point.example || (point.provisional && !selected)) && "border-dashed",
                  )}
                  style={{
                    backgroundColor:
                      point.example || (point.self && !selected) ? "transparent" : color,
                    borderColor:
                      point.example
                        ? color
                        : point.provisional && !selected
                          ? "#2A221C"
                          : color,
                    opacity: point.example && !selected ? 0.78 : 1,
                    boxShadow: selected ? "0 0 0 2px #F7F6F5, 0 0 0 4px #2A221C" : undefined,
                  }}
                />
                {point.self ? (
                  <span
                    className="pointer-events-none absolute left-full top-1/2 ml-1.5 -translate-y-1/2 font-mono text-[9px] uppercase tracking-[0.14em]"
                    style={{ color }}
                  >
                    You
                  </span>
                ) : null}
              </button>
            );
          })}
        </div>
      </div>

      {majors.length > 0 || placed.some((point) => point.example) ? (
        <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-2" aria-label="Majors">
          {majors.map((id) => (
            <li key={id} className="flex items-center gap-2 text-[0.78rem] text-olive">
              <span
                className="size-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: FIELD_BY_ID[id].color }}
                aria-hidden="true"
              />
              {FIELD_BY_ID[id].label}
            </li>
          ))}
          {placed.some((point) => point.example) ? (
            <li className="flex items-center gap-2 text-[0.78rem] text-olive">
              <span
                className="size-2.5 shrink-0 rotate-45 rounded-[1px] border-2 border-dashed border-olive bg-transparent"
                aria-hidden="true"
              />
              Example resume
            </li>
          ) : null}
        </ul>
      ) : null}

      <div aria-live="polite" className="mt-3 min-h-28">
        {active ? (
          <PlotDetail point={active} nearby={nearby} onPick={pin} axis={axis} />
        ) : (
          <p className="text-[0.9rem] text-olive">
            {points.length === 0
              ? empty
              : placed.length === 0
                ? axis === "college"
                  ? "Nothing here has a school to place on the ranking."
                  : "Nothing here has a company with a cached prestige score."
                : axis === "college"
                  ? "Select a point to see the Elo, the school, and the college ranking."
                  : "Select a point to see the Elo, the company they listed, and the prestige number."}
          </p>
        )}
      </div>

      {axis === "prestige" && geometry?.waiting ? (
        <p className="mt-2 text-[0.82rem] text-olive">
          A company with no cached score stays off the axis until it is scored.
        </p>
      ) : null}

      <p className="mt-3 max-w-2xl text-[0.82rem] leading-relaxed text-olive">
        {axis === "college"
          ? sample
            ? "Example profiles stand in until you add a friend. Elo runs left to right. College ranking is a hardcoded table: T5, T20, T50, then the rest. Hollow diamonds are the pre-populated example resumes."
            : "Elo runs left to right. College ranking uses a hardcoded table, with T5 toward the top. A school that is not in the table still plots, in Other. The axis is fitted to the schools on this chart. Color is the major. Hollow diamonds are pre-populated example resumes."
          : sample
            ? "Example profiles stand in until you add a friend. Elo runs left to right. The prestige numbers are examples, not scored jobs. Hollow diamonds are the pre-populated example resumes."
            : "Elo runs left to right. Job prestige runs from 1 to 100, higher toward the top. The axis is fitted to the scores on this chart. Color is the major. Hollow diamonds are pre-populated example resumes. A company with no cached score stays off the axis until it is scored. The card shows the company they typed and the prestige number."}
      </p>
    </figure>
  );
}

function PlotDetail({
  point,
  nearby,
  onPick,
  axis,
}: {
  point: Placed;
  nearby: readonly Placed[];
  onPick: (id: string) => void;
  axis: PlotAxis;
}) {
  const company = shownCompany(point.company);
  const school = shownSchool(point.school);
  return (
    <div className="rounded-2xl bg-cream/70 px-4 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <p className="text-[0.98rem] text-ink">
          {point.self ? "You" : point.name}
          {point.example ? (
            <span className="ml-2 font-mono text-[0.68rem] uppercase tracking-[0.14em] text-taupe">
              Example
            </span>
          ) : null}
        </p>
        <p className="flex items-center gap-2 font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
          <span
            className="size-2 shrink-0 rounded-full"
            style={{ backgroundColor: FIELD_BY_ID[point.major].color }}
            aria-hidden="true"
          />
          {point.scoreLabel}
        </p>
      </div>
      {point.self && point.name !== "You" ? (
        <p className="mt-1 text-[0.86rem] text-olive">{point.name}</p>
      ) : null}
      <p className="font-display mt-1 text-[2.4rem] leading-none text-ink">
        {point.elo}
        {point.provisional ? (
          <span className="ml-3 font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
            Provisional
          </span>
        ) : null}
      </p>
      {axis === "college" ? (
        <>
          <p className="mt-2 text-[0.9rem] text-olive">{school ?? "No school listed"}</p>
          <p className="mt-1 font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
            {point.band ?? "Other"}
            {point.rank != null ? ` · #${point.rank}` : ""}
          </p>
        </>
      ) : (
        <>
          <p className="mt-2 text-[0.9rem] text-olive">{company ?? "No company listed"}</p>
          <p className="mt-1 font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
            Prestige {point.score}
          </p>
        </>
      )}
      {nearby.length > 0 ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <p className="text-[0.78rem] text-olive">Also here</p>
          {nearby.map((other) => (
            <button
              key={other.id}
              type="button"
              className="rounded-full border border-bark/15 px-3 py-1 text-[0.82rem] text-ink hover:border-clay"
              onClick={() => onPick(other.id)}
            >
              {other.self ? "You" : other.name}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}