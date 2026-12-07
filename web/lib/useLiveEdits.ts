"use client";

import { useEffect, useState } from "react";
import { useReducedMotion } from "motion/react";
import { CATEGORIES, type CategoryId } from "./categories";

export type TickDirection = -1 | 0 | 1;

/** Points kept on the hero sparkline once edits start replacing saved history. */
export const LIVE_WINDOW = 5;

const DRIFT_MIN = -8;
const DRIFT_MAX = 18;
const CATEGORY_CAP = 24;

const CATEGORY_IDS = CATEGORIES.map((def) => def.id);

type LiveEdit = {
  message: string;
  overall: number;
  categories: Record<CategoryId, number>;
};

/** Short notes for the sample hero, in the order a résumé would pick them up. */
const LIVE_EDITS: LiveEdit[] = [
  {
    message: "cleaned up coursework",
    overall: 4,
    categories: { impact: 1, depth: 2, leadership: 0, fit: 3, trajectory: -1, clarity: 7 },
  },
  {
    message: "added an internship",
    overall: 8,
    categories: { impact: 11, depth: 3, leadership: 12, fit: 6, trajectory: 9, clarity: 1 },
  },
  {
    message: "cut the older club",
    overall: -6,
    categories: { impact: -2, depth: 1, leadership: -9, fit: -4, trajectory: -3, clarity: 5 },
  },
  {
    message: "quantified the latency",
    overall: 5,
    categories: { impact: 9, depth: 7, leadership: 1, fit: 3, trajectory: 2, clarity: 4 },
  },
  {
    message: "shortened the bullets",
    overall: -3,
    categories: { impact: -1, depth: -2, leadership: 0, fit: 1, trajectory: -1, clarity: 6 },
  },
  {
    message: "led the eval",
    overall: 6,
    categories: { impact: 4, depth: 1, leadership: 13, fit: 3, trajectory: 6, clarity: 2 },
  },
  {
    message: "named the ranking work",
    overall: 3,
    categories: { impact: 5, depth: 4, leadership: 2, fit: 3, trajectory: 2, clarity: 1 },
  },
  {
    message: "dropped a filler line",
    overall: -4,
    categories: { impact: 0, depth: -1, leadership: -2, fit: -1, trajectory: 0, clarity: 6 },
  },
];

export type LiveState = {
  base: number | null;
  overall: number | null;
  direction: TickDirection;
  message: string | null;
  categories: Record<CategoryId, number>;
  categoryDirection: Record<CategoryId, TickDirection>;
  trail: number[];
};

function directionOf(delta: number): TickDirection {
  if (delta > 0) return 1;
  if (delta < 0) return -1;
  return 0;
}

function zeroShifts(): Record<CategoryId, number> {
  return Object.fromEntries(CATEGORY_IDS.map((id) => [id, 0])) as Record<CategoryId, number>;
}

function zeroDirections(): Record<CategoryId, TickDirection> {
  const directions = {} as Record<CategoryId, TickDirection>;
  for (const id of CATEGORY_IDS) directions[id] = 0;
  return directions;
}

function idleLive(base: number | null): LiveState {
  return {
    base,
    overall: base,
    direction: 0,
    message: null,
    categories: zeroShifts(),
    categoryDirection: zeroDirections(),
    trail: [],
  };
}

function withinDrift(offset: number, edit: LiveEdit): boolean {
  const next = offset + edit.overall;
  return next <= DRIFT_MAX && next >= DRIFT_MIN;
}

function pickEdit(offset: number, cursor: number): LiveEdit {
  const forward = LIVE_EDITS[cursor % LIVE_EDITS.length];
  if (withinDrift(offset, forward)) return forward;
  const room = LIVE_EDITS.filter((edit) => withinDrift(offset, edit));
  if (room.length > 0) return room[cursor % room.length];
  const pullBack = offset > 0;
  return LIVE_EDITS.reduce((best, edit) =>
    pullBack ? (edit.overall < best.overall ? edit : best) : edit.overall > best.overall ? edit : best,
  );
}

/** Walks the sample score forward through résumé edits, one note at a time. */
export function useLiveEdits(base: number | null, active: boolean): LiveState {
  const reduce = useReducedMotion();
  const ticking = active && reduce === false && base != null;
  const [state, setState] = useState<LiveState>(() => idleLive(base));

  useEffect(() => {
    if (!ticking || base == null) return;
    let offset = 0;
    let categories = zeroShifts();
    let trail: number[] = [];
    let cursor = 0;
    let timer = 0;
    const stepOnce = () => {
      const edit = pickEdit(offset, cursor);
      cursor += 1;
      offset += edit.overall;
      const nextCategories = { ...categories };
      const categoryDirection = zeroDirections();
      for (const id of CATEGORY_IDS) {
        const applied = Math.max(-CATEGORY_CAP, Math.min(CATEGORY_CAP, categories[id] + edit.categories[id]));
        categoryDirection[id] = directionOf(applied - categories[id]);
        nextCategories[id] = applied;
      }
      categories = nextCategories;
      trail = [...trail, base + offset].slice(-LIVE_WINDOW);
      setState({
        base,
        overall: base + offset,
        direction: directionOf(edit.overall),
        message: edit.message,
        categories,
        categoryDirection,
        trail,
      });
      timer = window.setTimeout(stepOnce, 3400 + Math.random() * 1600);
    };
    timer = window.setTimeout(stepOnce, 900);
    return () => window.clearTimeout(timer);
  }, [ticking, base]);

  if (!ticking || state.base !== base) return idleLive(base);
  return state;
}
