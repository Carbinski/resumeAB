"use client";

import { useLadder } from "../LadderProvider";

const ORDER = ["how", "rating", "people", "lab"] as const;

export type SectionId = (typeof ORDER)[number];

/** 01, 02, … counting only the sections actually on the page. */
export function useSectionIndex(id: SectionId): string {
  const { user, hasLiveVersion, history } = useLadder();
  const hasResume = history.length > 0;
  const visible = ORDER.filter((section) => {
    if (section === "how") return !(user && hasLiveVersion);
    if (section === "rating" || section === "lab") return hasResume;
    return true;
  });
  const place = Math.max(1, visible.indexOf(id) + 1);
  return String(place).padStart(2, "0");
}
