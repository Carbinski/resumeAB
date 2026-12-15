import { CATEGORIES, type CategoryId } from "./categories";
import { winProbability } from "./elo";
import { FIELD_IDS, type FieldId } from "./fields";
import { categoryElo, placedRoleScore, type JudgeRole } from "./ratings";
import { EXAMPLE_ELOS } from "./sampleFriends";
import type {
  CategoryDuel,
  CompareResult,
  FieldScore,
  NeighborCard,
  OrderResult,
  ResumeVersion,
  Standing,
} from "./types";

/** Client-only scores for Jordan Hale. Nothing here is uploaded or judged. */
const BANDS = [
  { id: "under-850", label: "Under 850", upper: 850 },
  { id: "850–900", label: "850–900", upper: 900 },
  { id: "900–950", label: "900–950", upper: 950 },
  { id: "950–1000", label: "950–1000", upper: 1000 },
  { id: "1000–1050", label: "1000–1050", upper: 1050 },
  { id: "1050–1100", label: "1050–1100", upper: 1100 },
  { id: "1100–1150", label: "1100–1150", upper: 1150 },
  { id: "1150–1200", label: "1150–1200", upper: 1200 },
  { id: "1200–1250", label: "1200–1250", upper: 1250 },
  { id: "1250–1300", label: "1250–1300", upper: 1300 },
  { id: "1300–1350", label: "1300–1350", upper: 1350 },
  { id: "1350+", label: "1350+", upper: Number.POSITIVE_INFINITY },
] as const;

type BandLabel = (typeof BANDS)[number]["label"];
type CategoryScores = Record<CategoryId, number>;
type NeighborSpec = readonly [company: string | null, relation: NeighborCard["relation"]];

function bandIndex(elo: number): number {
  const index = BANDS.findIndex((band) => elo < band.upper);
  return index < 0 ? BANDS.length - 1 : index;
}

function bandLabel(elo: number): BandLabel {
  return BANDS[bandIndex(elo)].label;
}

function histogram(elo: number) {
  const counts = BANDS.map(() => 0);
  for (const score of EXAMPLE_ELOS) counts[bandIndex(score)] += 1;
  counts[bandIndex(elo)] += 1;
  return BANDS.map((band, index) => ({ id: band.id, label: band.label, count: counts[index] }));
}

function card(company: string | null, relation: NeighborCard["relation"]): NeighborCard {
  return { company, relation };
}

function fieldScores(scores: Partial<Record<FieldId, number>>): Record<FieldId, FieldScore> {
  return Object.fromEntries(
    FIELD_IDS.map((id) => {
      const elo = scores[id];
      return [
        id,
        elo == null
          ? { elo: null, status: null, message: null }
          : { elo, status: "rated" as const, message: null },
      ];
    }),
  ) as Record<FieldId, FieldScore>;
}

function standing(
  elo: number,
  percentile: number,
  neighbors: readonly NeighborSpec[],
): Standing {
  return {
    status: "rated",
    message: null,
    band: bandLabel(elo),
    percentile,
    histogram: histogram(elo),
    neighbors: neighbors.map(([company, relation]) => card(company, relation)),
    matchesPlayed: 8,
    matchBudget: 8,
  };
}

function sample(row: {
  id: string;
  label: string;
  fileName: string;
  uploadedAt: string;
  note: string;
  overall: number;
  fields: Record<FieldId, number>;
  categories: CategoryScores;
  percentile: number;
  neighbors: readonly NeighborSpec[];
}): ResumeVersion {
  return {
    discipline: "software",
    company: null,
    id: row.id,
    label: row.label,
    fileName: row.fileName,
    uploadedAt: row.uploadedAt,
    note: row.note,
    ratings: { overall: row.overall },
    fields: fieldScores(row.fields),
    categories: row.categories,
    standing: standing(row.fields.software, row.percentile, row.neighbors),
    overallStanding: standing(row.overall, row.percentile, row.neighbors),
  };
}

/** Jordan Hale is a software résumé. The major sits below the overall headline so the toggle moves the chart. */
const JORDAN_DELTA = {
  software: -40,
  aerospace: -96,
  biomedical: -118,
  mechanical: -74,
  electrical: -48,
  civil: -168,
  chemical: -142,
  computer: -22,
  finance: -88,
  consulting: -104,
} as const satisfies Record<FieldId, number>;

function jordanFields(software: number): Record<FieldId, number> {
  return Object.fromEntries(
    FIELD_IDS.map((id) => [id, software + JORDAN_DELTA[id]]),
  ) as Record<FieldId, number>;
}

export const SAMPLE_HISTORY: ResumeVersion[] = [
  sample({
    id: "sample-first-draft",
    label: "First draft",
    fileName: "jordan-hale-first-draft.pdf",
    uploadedAt: "2026-03-12T15:00:00.000Z",
    note: "First pass. Projects read like a task list, and nothing shows what Jordan owned.",
    overall: 978,
    fields: jordanFields(978),
    categories: { impact: 940, depth: 1012, leadership: 888, fit: 966, trajectory: 952, clarity: 1034 },
    percentile: 0.35,
    neighbors: [["Keel", "same"], ["Brightline", "above"], [null, "below"]],
  }),
  sample({
    id: "sample-projects",
    label: "Projects rewritten",
    fileName: "jordan-hale-projects.pdf",
    uploadedAt: "2026-05-02T15:00:00.000Z",
    note: "Rewrote both projects with numbers: a retrieval demo, and the latency Jordan cut.",
    overall: 1116,
    fields: jordanFields(1116),
    categories: { impact: 1148, depth: 1162, leadership: 1040, fit: 1124, trajectory: 1088, clarity: 1090 },
    percentile: 0.62,
    neighbors: [["Brightline", "same"], ["Fieldnote", "above"], ["Keel", "below"]],
  }),
  sample({
    id: "sample-internship",
    label: "Internship bullets",
    fileName: "jordan-hale-internship.pdf",
    uploadedAt: "2026-06-21T15:00:00.000Z",
    note: "Added the summer internship: a ranking feature, and the offline eval Jordan ran.",
    overall: 1104,
    fields: jordanFields(1104),
    categories: { impact: 1096, depth: 1188, leadership: 1074, fit: 1088, trajectory: 1120, clarity: 1062 },
    percentile: 0.58,
    neighbors: [["Fieldnote", "same"], ["Halcyon", "above"], ["Brightline", "below"]],
  }),
  sample({
    id: "sample-one-page",
    label: "Tightened to one page",
    fileName: "jordan-hale-one-page.pdf",
    uploadedAt: "2026-08-08T15:00:00.000Z",
    note: "Cut to a single page. Dropped the older club role and shortened every bullet.",
    overall: 1122,
    fields: jordanFields(1122),
    categories: { impact: 1110, depth: 1174, leadership: 1060, fit: 1136, trajectory: 1104, clarity: 1198 },
    percentile: 0.64,
    neighbors: [["Fieldnote", "same"], ["Halcyon", "above"], ["Brightline", "below"]],
  }),
  sample({
    id: "sample-final",
    label: "Final",
    fileName: "jordan-hale-final.pdf",
    uploadedAt: "2026-09-18T15:00:00.000Z",
    note: "Final before applications. The internship now says Jordan led the eval, which was the missing piece.",
    overall: 1274,
    fields: jordanFields(1274),
    categories: { impact: 1288, depth: 1304, leadership: 1260, fit: 1292, trajectory: 1244, clarity: 1310 },
    percentile: 0.88,
    neighbors: [["Halcyon", "same"], ["Northwind", "same"], ["Fieldnote", "below"]],
  }),
];

/** Lab pair, separate from Jordan Hale and off the rating chart. Winners differ by discipline. */
const LAB_STANDING = {
  percentile: 0.72,
  neighbors: [
    ["Fieldnote", "same"],
    ["Halcyon", "above"],
    ["Brightline", "below"],
  ] as const satisfies readonly NeighborSpec[],
};

export const AI_ML_RESUME: ResumeVersion = sample({
  id: "fixture-ai-ml",
  label: "AI & ML resume",
  fileName: "ai-ml-resume.pdf",
  uploadedAt: "2026-10-01T15:00:00.000Z",
  note: "Tailored for AI and ML: model work, evaluation, and a retrieval pipeline.",
  overall: 1210,
  fields: {
    software: 1380,
    aerospace: 990,
    biomedical: 1274,
    mechanical: 1052,
    electrical: 1336,
    civil: 1018,
    chemical: 1128,
    computer: 1362,
    finance: 1104,
    consulting: 1040,
  },
  categories: { impact: 1202, depth: 1224, leadership: 1194, fit: 1210, trajectory: 1206, clarity: 1218 },
  ...LAB_STANDING,
});

export const CLOUD_OPS_RESUME: ResumeVersion = sample({
  id: "fixture-cloud-ops",
  label: "Cloud Ops resume",
  fileName: "cloud-ops-resume.pdf",
  uploadedAt: "2026-10-02T15:00:00.000Z",
  note: "Tailored for Cloud Ops: deploys, reliability, and the cost of running them.",
  overall: 1230,
  fields: {
    software: 1020,
    aerospace: 1400,
    biomedical: 1096,
    mechanical: 1288,
    electrical: 1162,
    civil: 1224,
    chemical: 1310,
    computer: 1074,
    finance: 1180,
    consulting: 1112,
  },
  categories: { impact: 1222, depth: 1208, leadership: 1214, fit: 1230, trajectory: 1214, clarity: 1226 },
  ...LAB_STANDING,
  percentile: 0.74,
});

const SAMPLE_MODEL = "sample-elo";

function agreedOrder(left: "a" | "b", pLeftStronger: number): OrderResult {
  const right = 1 - pLeftStronger;
  return {
    left,
    choice: pLeftStronger >= right ? "left" : "right",
    probabilities: { left: pLeftStronger, right },
    confidence: Math.abs(pLeftStronger - right),
    noul: pLeftStronger,
    model: SAMPLE_MODEL,
  };
}

/** Head-to-head from fixture scores. A missing placed score returns null. Not a judge call. */
export function compareSampleVersions(
  a: ResumeVersion,
  b: ResumeVersion,
  role: JudgeRole,
): CompareResult | null {
  const eloA = placedRoleScore(a, role);
  const eloB = placedRoleScore(b, role);
  if (eloA == null || eloB == null) return null;
  const pB = winProbability(eloB, eloA);
  const categories: CategoryDuel[] = CATEGORIES.flatMap((def) => {
    const catA = categoryElo(a, def.id);
    const catB = categoryElo(b, def.id);
    if (catA == null || catB == null) return [];
    return [{ id: def.id, pB: winProbability(catB, catA), eloA: catA, eloB: catB }];
  });
  return {
    a,
    b,
    role,
    pB,
    eloA,
    eloB,
    orders: [agreedOrder("a", 1 - pB), agreedOrder("b", pB)],
    categories,
  };
}

/** The same résumé on both sides. Every matchup is even, with no judge call. */
export function tiedComparison(a: ResumeVersion, b: ResumeVersion, role: JudgeRole): CompareResult {
  const elo = placedRoleScore(a, role);
  const categories: CategoryDuel[] = CATEGORIES.map((def) => {
    const score = categoryElo(a, def.id) ?? elo ?? 1000;
    return { id: def.id, pB: 0.5, eloA: score, eloB: score };
  });
  return {
    a,
    b,
    role,
    pB: 0.5,
    eloA: elo,
    eloB: elo,
    orders: [agreedOrder("a", 0.5), agreedOrder("b", 0.5)],
    categories,
  };
}

/** Stored Elo only. A missing role score stays missing. Drafts are not in `libraryIds`. */
export function compareStoredScores(
  a: ResumeVersion,
  b: ResumeVersion,
  role: JudgeRole,
  libraryIds: ReadonlySet<string>,
): CompareResult | null {
  if (a.id === b.id) return null;
  if (!libraryIds.has(a.id) || !libraryIds.has(b.id)) return null;
  return compareSampleVersions(a, b, role);
}
