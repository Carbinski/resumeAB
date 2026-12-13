import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart when someone has no connections.
 * Companies come from the public résumé corpus in tests/fixtures/reddit_cs.
 * Elo and prestige are examples so the axes have a shape. They are not ladder
 * scores and they are not Jev prestige. The bands follow the examples in the
 * prestige instructions: unknown names near 14, Walmart and McDonald's near 30,
 * Infosys near 50, and well-known software employers in the high band.
 */
export const SAMPLE_PRESTIGE: Readonly<Record<string, number>> = {
  "amazon|software": 90,
  "uber|electrical": 86,
  "ibm|software": 76,
  "infosys|software": 50,
  "cognizant|electrical": 48,
  "walmart|computer": 30,
  "mcdonalds|software": 30,
  "food for good|software": 14,
};

function example(row: {
  id: string;
  company: string;
  discipline: FieldId;
  elo: number;
}): PersonCard {
  return {
    id: row.id,
    name: `Example · ${row.company}`,
    company: row.company,
    discipline: row.discipline,
    connection: "none",
    scoresPublic: true,
    scores: [
      { id: "overall", label: "Overall", elo: row.elo, status: "rated" },
      {
        id: row.discipline,
        label: fieldLabel(row.discipline),
        elo: row.elo,
        status: "rated",
      },
    ],
  };
}

export const SAMPLE_FRIENDS: readonly PersonCard[] = [
  example({ id: "example-amazon", company: "Amazon", discipline: "software", elo: 1260 }),
  example({ id: "example-uber", company: "Uber", discipline: "electrical", elo: 1170 }),
  example({ id: "example-ibm", company: "IBM", discipline: "software", elo: 1100 }),
  example({
    id: "example-infosys",
    company: "Infosys Springboard",
    discipline: "software",
    elo: 1040,
  }),
  example({ id: "example-cognizant", company: "Cognizant", discipline: "electrical", elo: 990 }),
  example({ id: "example-mcdonalds", company: "McDonald's", discipline: "software", elo: 1020 }),
  example({ id: "example-food-for-good", company: "Food For Good", discipline: "software", elo: 980 }),
  example({ id: "example-walmart", company: "Walmart", discipline: "computer", elo: 950 }),
];
