"use client";

import { scaleLinear } from "d3-scale";
import { area, curveCatmullRom, line } from "d3-shape";
import { motion, useInView } from "motion/react";
import { useId, useMemo, useRef, useState } from "react";
import { ELO_CENTER, formatDelta } from "@/lib/elo";
import { formatDate, ratedDelta, roleStatus, type JudgeRole } from "@/lib/ratings";
import type { ResumeVersion } from "@/lib/types";
import { useElementWidth } from "@/lib/useElementWidth";
import { EASE } from "./ui/Reveal";

const SPRING = { type: "spring", stiffness: 140, damping: 22 } as const;
const SMOOTH = curveCatmullRom.alpha(0.6);

interface Props {
  versions: ResumeVersion[];
  history: ResumeVersion[];
  scoreOf: (version: ResumeVersion) => number | null;
  role: JudgeRole;
  seriesLabel: string;
  activeId: string;
  onActive: (id: string | null) => void;
}

/** Space uploads by order, with a compressed share of the time between them. */
function spacedXs(times: readonly number[], left: number, right: number): number[] {
  const count = times.length;
  if (count === 0) return [];
  if (count === 1) return [(left + right) / 2];
  const gaps: number[] = [];
  for (let index = 1; index < count; index += 1) {
    const days = Math.max(0, (times[index] - times[index - 1]) / 86_400_000);
    gaps.push(1.15 + Math.log1p(days) * 0.55);
  }
  const total = gaps.reduce((sum, gap) => sum + gap, 0) || 1;
  const xs = [left];
  let walked = 0;
  for (const gap of gaps) {
    walked += gap;
    xs.push(left + (walked / total) * (right - left));
  }
  const minGap = Math.min(28, (right - left) / Math.max(1, count - 1));
  for (let index = 1; index < count; index += 1) {
    if (xs[index] < xs[index - 1] + minGap) xs[index] = xs[index - 1] + minGap;
  }
  if (xs[count - 1] > right) {
    const start = xs[0];
    const span = Math.max(1, xs[count - 1] - start);
    for (let index = 0; index < count; index += 1) {
      xs[index] = left + ((xs[index] - start) / span) * (right - left);
    }
  }
  return xs;
}

export function EloChart({ versions, history, scoreOf, role, seriesLabel, activeId, onActive }: Props) {
  const [wrapRef, width] = useElementWidth<HTMLDivElement>(720);
  const inView = useInView(wrapRef, { once: true, margin: "0px 0px -15% 0px" });
  const gradId = useId().replace(/:/g, "");
  const svgRef = useRef<SVGSVGElement>(null);
  const [pinnedId, setPinnedId] = useState<string | null>(null);

  const compact = width < 520;
  const height = compact ? 290 : 380;
  const m = { top: 24, right: compact ? 36 : 44, bottom: 52, left: compact ? 44 : 56 };

  const plotted = useMemo(
    () =>
      versions
        .filter((version) => scoreOf(version) != null)
        .slice()
        .sort(
          (a, b) =>
            new Date(a.uploadedAt).getTime() - new Date(b.uploadedAt).getTime() ||
            a.id.localeCompare(b.id),
        ),
    [versions, scoreOf],
  );

  const geometry = useMemo(() => {
    if (plotted.length === 0) return null;
    const times = plotted.map((version) => new Date(version.uploadedAt).getTime());
    const xs = spacedXs(times, m.left + 12, width - m.right - 12);
    const byId = new Map(plotted.map((version, index) => [version.id, xs[index] ?? m.left]));

    const values = plotted.map((version) => scoreOf(version) as number);
    const y = scaleLinear()
      .domain([Math.min(...values) - 36, Math.max(...values) + 36])
      .nice(4)
      .range([height - m.bottom, m.top]);

    const px = (version: ResumeVersion) => byId.get(version.id) ?? m.left;
    const yRole = (version: ResumeVersion) => y(scoreOf(version) as number);
    const roleLine = line<ResumeVersion>().x(px).y(yRole).curve(SMOOTH)(plotted) ?? "";
    const roleArea =
      area<ResumeVersion>()
        .x(px)
        .y0(height - m.bottom)
        .y1(yRole)
        .curve(SMOOTH)(plotted) ?? "";

    return { y, px, roleLine, roleArea };
  }, [plotted, scoreOf, width, height, m.left, m.right, m.top, m.bottom]);

  if (!geometry) {
    return <div ref={wrapRef} className="relative" style={{ height }} />;
  }

  const { y, px, roleLine, roleArea } = geometry;
  const active = plotted.find((version) => version.id === activeId) ?? plotted[plotted.length - 1];
  const activeScore = active ? scoreOf(active) : null;
  if (!active || activeScore == null) {
    return <div ref={wrapRef} className="relative" style={{ height }} />;
  }
  const activeIndex = history.findIndex((version) => version.id === active.id);
  const before = activeIndex > 0 ? history[activeIndex - 1] : undefined;
  const ax = px(active);
  const ay = y(activeScore);
  const delta = ratedDelta(active, before, role);
  const provisional = roleStatus(active, role) === "provisional";
  const ticks = y.ticks(4);
  const showCenter = ELO_CENTER > y.domain()[0] && ELO_CENTER < y.domain()[1];
  const labelGap = compact ? 42 : 78;

  const nearestId = (clientX: number): string | null => {
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect || plotted.length === 0) return null;
    const cursor = clientX - rect.left;
    let best = plotted[0];
    let bestDistance = Infinity;
    for (const version of plotted) {
      const distance = Math.abs(px(version) - cursor);
      if (distance < bestDistance) {
        best = version;
        bestDistance = distance;
      }
    }
    return best?.id ?? null;
  };

  const follow = (clientX: number) => {
    if (pinnedId) return;
    const id = nearestId(clientX);
    if (id) onActive(id);
  };

  const togglePin = (clientX: number) => {
    const id = nearestId(clientX);
    if (!id) return;
    if (pinnedId === id) {
      setPinnedId(null);
      onActive(id);
      return;
    }
    setPinnedId(id);
    onActive(id);
  };

  const step = (dir: 1 | -1) => {
    const i = plotted.findIndex((version) => version.id === active.id);
    const next = plotted[Math.min(plotted.length - 1, Math.max(0, i + dir))];
    if (!next) return;
    if (pinnedId) setPinnedId(next.id);
    onActive(next.id);
  };

  const labeledIds = new Set<string>();
  let lastLabeled = Number.NEGATIVE_INFINITY;
  for (const [index, version] of plotted.entries()) {
    const x = px(version);
    const endpoint = index === 0 || index === plotted.length - 1;
    if (version.id === active.id || endpoint || x - lastLabeled >= labelGap) {
      labeledIds.add(version.id);
      lastLabeled = x;
    }
  }

  const tipW = Math.min(220, Math.max(140, width - 16));
  const tipHalf = tipW / 2;
  const tooltipLeft = Math.min(Math.max(ax, tipHalf + 4), Math.max(tipHalf + 4, width - tipHalf - 4));
  const flip = ay < 150;

  return (
    <div ref={wrapRef} className="relative" style={{ height }}>
      <svg
        ref={svgRef}
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${seriesLabel} ELO across ${plotted.length} resume versions. Currently ${activeScore}${provisional ? " provisional" : ""} at ${active.label}.`}
        tabIndex={0}
        className="touch-pan-y outline-offset-8"
        onPointerMove={(e) => {
          if (e.pointerType === "touch") return;
          follow(e.clientX);
        }}
        onPointerLeave={() => {
          if (!pinnedId) onActive(null);
        }}
        onClick={(e) => togglePin(e.clientX)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") {
            e.preventDefault();
            step(-1);
          } else if (e.key === "ArrowRight") {
            e.preventDefault();
            step(1);
          }
        }}
      >
        <defs>
          <linearGradient id={gradId} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#BC7767" stopOpacity="0.34" />
            <stop offset="100%" stopColor="#F3CDC4" stopOpacity="0" />
          </linearGradient>
        </defs>

        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={m.left}
              x2={width - m.right}
              y1={y(t)}
              y2={y(t)}
              stroke="#403926"
              strokeOpacity={0.09}
            />
            <text
              x={m.left - 12}
              y={y(t)}
              dy="0.32em"
              textAnchor="end"
              className="fill-olive font-mono text-[10px]"
            >
              {t}
            </text>
          </g>
        ))}

        {showCenter && (
          <g>
            <line
              x1={m.left}
              x2={width - m.right}
              y1={y(ELO_CENTER)}
              y2={y(ELO_CENTER)}
              stroke="#403926"
              strokeOpacity={0.35}
              strokeDasharray="2 5"
              strokeLinecap="round"
            />
          </g>
        )}

        <motion.path
          d={roleArea}
          fill={`url(#${gradId})`}
          initial={{ opacity: 0 }}
          animate={{ opacity: inView ? 1 : 0, d: roleArea }}
          transition={{ opacity: { duration: 1.4, delay: 0.8 }, d: SPRING }}
        />

        <motion.path
          d={roleLine}
          fill="none"
          stroke="#2A221C"
          strokeWidth={2.4}
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={{ pathLength: 0, d: roleLine }}
          animate={{ pathLength: inView ? 1 : 0, d: roleLine }}
          transition={{ pathLength: { duration: 1.8, ease: EASE }, d: SPRING }}
        />

        <motion.line
          y1={m.top - 6}
          y2={height - m.bottom}
          stroke="#BC7767"
          strokeWidth={1.2}
          initial={false}
          animate={{ x1: ax, x2: ax }}
          transition={SPRING}
        />

        {plotted.map((version, i) => {
          const isActive = version.id === active.id;
          const score = scoreOf(version) as number;
          const x = px(version);
          const showLabel = labeledIds.has(version.id);
          return (
            <g key={version.id}>
              <motion.circle
                r={isActive ? 7 : 4.5}
                fill={isActive ? "#BC7767" : "#F7F6F5"}
                stroke="#2A221C"
                strokeWidth={isActive ? 0 : 1.8}
                initial={{ opacity: 0, cx: x, cy: y(score) }}
                animate={{
                  opacity: inView ? 1 : 0,
                  cx: x,
                  cy: y(score),
                }}
                transition={{
                  opacity: { duration: 0.5, delay: 0.5 + i * 0.16 },
                  cx: SPRING,
                  cy: SPRING,
                }}
              />
              {showLabel ? (
                <text
                  x={x}
                  y={height - m.bottom + 22}
                  textAnchor="middle"
                  className={`font-mono text-[10px] transition-colors duration-300 ${
                    isActive ? "fill-ink" : "fill-olive"
                  }`}
                >
                  {compact ? formatDate(version.uploadedAt) : version.label}
                </text>
              ) : null}
              {!compact && showLabel ? (
                <text
                  x={x}
                  y={height - m.bottom + 37}
                  textAnchor="middle"
                  className="fill-taupe text-[9.5px]"
                >
                  {formatDate(version.uploadedAt)}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>

      <motion.div
          className="pointer-events-none absolute left-0 top-0 z-10 max-w-full"
          style={{ width: tipW }}
          initial={false}
          animate={{
            x: tooltipLeft - tipHalf,
            y: flip ? ay + 22 : ay - 22,
          }}
          transition={SPRING}
        >
          <div
            className="glass rounded-2xl px-3.5 py-3"
            style={{ transform: flip ? "none" : "translateY(-100%)" }}
          >
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
              <span className="min-w-0 font-mono text-[0.7rem] text-olive">
                {active.label} · {formatDate(active.uploadedAt, "long")}
              </span>
              {delta != null ? (
                <span
                  className={`font-mono text-[0.7rem] ${
                    delta >= 0 ? "text-bark" : "text-clay"
                  }`}
                >
                  {formatDelta(delta)}
                </span>
              ) : null}
            </div>
            <p className="font-display mt-0.5 text-[1.9rem] leading-none text-ink">
              {activeScore}
              {provisional ? <span className="ml-2 text-[0.8rem] text-olive">Provisional</span> : null}
            </p>
            <p className="mt-1.5 text-[0.74rem] leading-snug text-olive [overflow-wrap:anywhere]">{active.note}</p>
          </div>
      </motion.div>
    </div>
  );
}
