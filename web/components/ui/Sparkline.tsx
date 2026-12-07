"use client";

import { scaleLinear } from "d3-scale";
import { curveMonotoneX, line } from "d3-shape";
import { motion } from "motion/react";
import { cn } from "@/lib/cn";

export function Sparkline({
  values,
  width = 160,
  height = 36,
  stroke = "#403926",
  className,
}: {
  values: number[];
  width?: number;
  height?: number;
  stroke?: string;
  className?: string;
}) {
  if (values.length === 0) return null;
  const pad = 3;
  const x = scaleLinear()
    .domain([0, Math.max(1, values.length - 1)])
    .range([pad, width - pad]);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const y = scaleLinear()
    .domain([low, high === low ? low + 1 : high])
    .range([height - pad, pad]);
  const d =
    line<number>()
      .x((_, i) => x(i))
      .y((v) => y(v))
      .curve(curveMonotoneX)(values) ?? "";
  const last = values.length - 1;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={cn("h-auto w-full", className)}
      aria-hidden
    >
      <motion.path
        d={d}
        fill="none"
        stroke={stroke}
        strokeWidth={1.6}
        strokeLinecap="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{
          pathLength: { duration: 1.6, ease: [0.22, 1, 0.36, 1], delay: 0.6 },
          default: { duration: 0.7, ease: [0.22, 1, 0.36, 1] },
        }}
      />
      <motion.circle
        cx={x(last)}
        cy={y(values[last])}
        r={3}
        fill="#BC7767"
        initial={{ scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ delay: 2, type: "spring", stiffness: 300, damping: 14 }}
      />
    </svg>
  );
}
