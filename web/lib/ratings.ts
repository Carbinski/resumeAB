import type { CategoryId } from "./categories";
import type { FieldId } from "./fields";
import type { ResumeVersion } from "./types";

/** Score for a discipline that has actually been placed. */
export function placedFieldScore(version: ResumeVersion, field: FieldId): number | null {
  const entry = version.fields[field];
  if (entry?.elo == null) return null;
  if (entry.status !== "provisional" && entry.status !== "rated") return null;
  return entry.elo;
}

/** The six quality scores. They are not separate ladders. */
export function categoryElo(version: ResumeVersion, category: CategoryId): number | null {
  const base = version.categories[category];
  return base == null ? null : base;
}

export function latest(history: ResumeVersion[]): ResumeVersion {
  return history[history.length - 1];
}

export function previous(history: ResumeVersion[]): ResumeVersion | undefined {
  return history.length > 1 ? history[history.length - 2] : undefined;
}

export function formatDate(iso: string, style: "short" | "long" = "short"): string {
  const date = new Date(iso);
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(style === "long" ? { year: "numeric" } : {}),
    timeZone: "UTC",
  });
}
