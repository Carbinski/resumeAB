import type { CategoryId } from "./categories";
import { fieldLabel, type FieldId } from "./fields";
import type { ResumeVersion, Standing } from "./types";

/** Overall, or the major stored on the account. */
export type ScoreView = "overall" | "major";

/** A lab or placement role: the shared ladder, or one major. */
export type JudgeRole = FieldId | "overall";

/** Score for a major that has actually been placed. */
export function placedFieldScore(version: ResumeVersion, field: FieldId): number | null {
  const entry = version.fields[field];
  if (entry?.elo == null) return null;
  if (entry.status !== "provisional" && entry.status !== "rated") return null;
  return entry.elo;
}

/** Score on the shared ladder, once that pool has placed the résumé. */
export function placedOverall(version: ResumeVersion): number | null {
  const status = version.overallStanding?.status;
  if (status !== "provisional" && status !== "rated") return null;
  return version.ratings.overall;
}

/** The number for one judge role. Missing until that ladder has placed the résumé. */
export function placedRoleScore(version: ResumeVersion, role: JudgeRole): number | null {
  if (role === "overall") return placedOverall(version);
  return placedFieldScore(version, role);
}

/** The number for the timeline control. Major uses the account's major, not each upload's. */
export function viewScore(version: ResumeVersion, view: ScoreView, major: FieldId): number | null {
  return placedRoleScore(version, view === "overall" ? "overall" : major);
}

/** Standing for the ladder whose score is on screen. */
export function viewStanding(
  version: ResumeVersion,
  view: ScoreView,
  major: FieldId,
): Standing {
  if (view === "overall") return version.overallStanding;
  const fieldStanding = version.fields[major]?.standing;
  if (fieldStanding) return fieldStanding;
  if (version.discipline === major) return version.standing;
  const field = version.fields[major];
  const status =
    field?.status === "placing" ||
    field?.status === "provisional" ||
    field?.status === "rated" ||
    field?.status === "error"
      ? field.status
      : "unrated";
  return {
    status,
    message: field?.message ?? null,
    band: "Not placed",
    percentile: null,
    histogram: [],
    neighbors: [],
    matchesPlayed: 0,
    matchBudget: version.standing.matchBudget,
  };
}

export function viewTitle(view: ScoreView, major: FieldId): string {
  return view === "overall" ? "Overall" : fieldLabel(major);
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
