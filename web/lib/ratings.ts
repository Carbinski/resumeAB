import type { CategoryId } from "./categories";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { ResumeVersion, Standing } from "./types";

/** Overall, or the major stored on the account. */
export type ScoreView = "overall" | "major";

/** A lab or placement role: the shared ladder, or one major. */
export type JudgeRole = FieldId | "overall";

export const STATUS_LABELS = {
  placing: "Placing…",
  provisional: "Provisional",
  rated: "Rated",
  error: "Rating failed",
  unrated: "Not rated",
};

export function publicationRoles(version: ResumeVersion): JudgeRole[] {
  return version.discipline ? ["overall", version.discipline] : ["overall"];
}

export function needsPoll(version: ResumeVersion): boolean {
  const runs = [version.overallStanding, ...Object.values(version.fields)];
  if (version.discipline) runs.push(version.standing);
  return runs.some((run) => run.status === "placing" || run.status === "provisional");
}

export function roleStatus(version: ResumeVersion, role: JudgeRole): Standing["status"] {
  if (role === "overall") return version.overallStanding.status;
  return version.fields[role]?.status ?? (version.discipline === role ? version.standing.status : "unrated");
}

/** A provisional number is useful, but neither side of a change may still move. */
export function ratedDelta(
  version: ResumeVersion,
  before: ResumeVersion | undefined,
  role: JudgeRole,
): number | null {
  if (!before || before.id === version.id) return null;
  if (roleStatus(version, role) !== "rated" || roleStatus(before, role) !== "rated") return null;
  const now = placedRoleScore(version, role);
  const prior = placedRoleScore(before, role);
  return now == null || prior == null ? null : now - prior;
}

/** Two retry responses may arrive in either order. Only take the requested ladder. */
export function applyRetry(
  version: ResumeVersion,
  response: ResumeVersion,
  role: JudgeRole,
): ResumeVersion {
  if (version.id !== response.id) return version;
  // A fast retry may finish before its POST returns, so there may be no
  // subsequent poll to pick up the new quality scores. Don't let a stale
  // major response overwrite categories centered on a newer overall rating.
  const categories =
    role !== "overall" && version.overallStanding.status === "rated" && response.overallStanding.status !== "rated"
      ? version.categories
      : response.categories;
  if (role === "overall") {
    return {
      ...version,
      ratings: response.ratings,
      overallStanding: response.overallStanding,
      categories,
    };
  }
  return {
    ...version,
    categories,
    fields: { ...version.fields, [role]: response.fields[role] },
    standing: version.discipline === role ? response.standing : version.standing,
  };
}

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
export function viewScore(version: ResumeVersion, view: ScoreView, major: FieldId | ""): number | null {
  return placedRoleScore(version, view === "major" && major ? major : "overall");
}

/** Standing for the ladder whose score is on screen. */
export function viewStanding(
  version: ResumeVersion,
  view: ScoreView,
  major: FieldId | "",
): Standing {
  if (view === "overall" || !major) return version.overallStanding;
  const fieldStanding = version.fields[major]?.standing;
  if (fieldStanding) return fieldStanding;
  if (version.discipline === major) return version.standing;
  const field = version.fields[major];
  return {
    status: roleStatus(version, major),
    message: field?.message ?? null,
    band: "Not placed",
    percentile: null,
    histogram: [],
    neighbors: [],
    matchesPlayed: 0,
    matchBudget: version.standing.matchBudget,
  };
}

export function viewTitle(view: ScoreView, major: FieldId | ""): string {
  return view === "overall" || !major ? "Overall" : fieldLabel(major);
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
