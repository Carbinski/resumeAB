import type { CategoryId } from "./categories";
import type { FieldId } from "./fields";

/** One ladder's Elo. Null until that ladder has actually placed the résumé. */
export interface FieldScore {
  elo: number | null;
  status: "placing" | "provisional" | "rated" | "error" | null;
  message: string | null;
  /** Standing on this major's ladder, when that ladder has a membership. */
  standing?: Standing;
}

export interface RatingSnapshot {
  /** Elo on the shared overall ladder. 1000 until that pool has placed the résumé. */
  ratings: { overall: number };
  fields: Record<FieldId, FieldScore>;
  /** Category strength on the same Elo scale. Empty when those scores were not saved. */
  categories: Partial<Record<CategoryId, number>>;
}

export interface NeighborCard {
  company: string | null;
  relation: "same" | "above" | "below";
}

export interface Standing {
  status: "placing" | "provisional" | "rated" | "error" | "unrated";
  message: string | null;
  band: string;
  /** Share of other placed resumes strictly below this one, rounded to 5%. */
  percentile: number | null;
  histogram: { id: string; label: string; count: number }[];
  neighbors: NeighborCard[];
  matchesPlayed: number;
  matchBudget: number;
}

export interface ResumeVersion extends RatingSnapshot {
  id: string;
  /** Copied onto the résumé at upload. A later profile edit does not change it. */
  discipline: FieldId | "";
  company: string | null;
  label: string;
  fileName: string;
  /** ISO date. */
  uploadedAt: string;
  /** What changed in this version, in the user's words. */
  note: string;
  /** Standing on the résumé's major ladder. */
  standing: Standing;
  /** Standing on the shared overall ladder. */
  overallStanding: Standing;
}

export interface Account {
  email: string;
  nameOnResume: string;
  company: string | null;
  /** Profile school, or the school read from the latest published résumé. */
  school: string | null;
  /** Required for new accounts. Empty only on a profile that predates disciplines. */
  discipline: FieldId | "";
  scoresPublic: boolean;
}

export type ConnectionState = "none" | "outgoing" | "incoming" | "connected" | "self";

export interface DisciplineScore {
  id: FieldId | "overall";
  label: string;
  elo: number | null;
  status: "not_rated" | "unavailable" | "provisional" | "rated";
}

export interface PersonCard {
  id: string;
  name: string;
  company: string | null;
  /** Profile school, or the school read from the latest published résumé. */
  school?: string | null;
  /** The major on that account. Empty only for a profile that predates majors. */
  discipline: FieldId | "";
  connection: ConnectionState;
  scoresPublic: boolean;
  /** Present only for an accepted connection, a public profile, or yourself. */
  scores?: DisciplineScore[];
}

export interface ConnectionLists {
  incoming: PersonCard[];
  outgoing: PersonCard[];
  connected: PersonCard[];
}

/** Mirrors `OrderResult` in `resume_ab/compare.py`, one per left/right order. */
export interface OrderResult {
  /** Which version was shown on the left in this order. */
  left: "a" | "b";
  choice: "left" | "right";
  probabilities: { left: number; right: number };
  confidence: number;
  /** Probability the left resume is stronger. */
  noul: number;
  model: string;
}

export interface CategoryDuel {
  id: CategoryId;
  /** Probability B is stronger than A in this category. */
  pB: number;
  eloA: number;
  eloB: number;
}

export interface CompareResult {
  a: ResumeVersion;
  b: ResumeVersion;
  role: FieldId | "overall";
  /** Aggregate probability B is stronger, averaged over both orders. */
  pB: number;
  /** Null when this discipline has not been placed on that résumé. */
  eloA: number | null;
  eloB: number | null;
  orders: [OrderResult, OrderResult];
  categories: CategoryDuel[];
}

export type Verdict = "b" | "a" | "tie";
