import { prestigeKey } from "./employers.ts";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart, drawn from the public résumé corpus
 * in tests/fixtures/cs. Schools and levels come from that corpus. Elo and
 * prestige are examples so the axes have a shape. They are not ladder scores
 * and they are not Jev prestige.
 */
export interface ExampleResume {
  id: string;
  company: string | null;
  school: string | null;
  level: "Student" | "New grad";
  discipline: FieldId;
  elo: number;
  prestige: number;
}

export const EXAMPLE_RESUMES: readonly ExampleResume[] = [
  { id: "example-01", company: "SpaceX", school: "Michigan", level: "Student", discipline: "software", elo: 1337, prestige: 90 },
  { id: "example-02", company: "Google", school: "Cornell", level: "Student", discipline: "software", elo: 1322, prestige: 90 },
  { id: "example-03", company: "Meta", school: "Cambridge", level: "Student", discipline: "software", elo: 1310, prestige: 88 },
  { id: "example-04", company: "Apple", school: "South Florida", level: "Student", discipline: "software", elo: 1296, prestige: 86 },
  { id: "example-05", company: "Uber", school: "BITS Pilani", level: "New grad", discipline: "electrical", elo: 1290, prestige: 84 },
  { id: "example-06", company: "NVIDIA", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1288, prestige: 86 },
  { id: "example-07", company: "Palantir", school: "Michigan", level: "New grad", discipline: "electrical", elo: 1274, prestige: 82 },
  { id: "example-08", company: "Stripe", school: "Washington", level: "New grad", discipline: "computer", elo: 1266, prestige: 80 },
  { id: "example-09", company: "LinkedIn", school: "Waterloo", level: "Student", discipline: "software", elo: 1252, prestige: 78 },
  { id: "example-10", company: "NASA", school: "San Jose State", level: "Student", discipline: "computer", elo: 1244, prestige: 76 },
  { id: "example-11", company: "AMD", school: "UC Santa Barbara", level: "Student", discipline: "computer", elo: 1236, prestige: 76 },
  { id: "example-12", company: "Intel", school: "Berkeley", level: "Student", discipline: "electrical", elo: 1228, prestige: 74 },
  { id: "example-13", company: "Goldman Sachs", school: "Edinburgh", level: "Student", discipline: "software", elo: 1220, prestige: 74 },
  { id: "example-14", company: "Capital One", school: "Berkeley", level: "Student", discipline: "software", elo: 1210, prestige: 72 },
  { id: "example-15", company: "Shopify", school: "Waterloo", level: "Student", discipline: "software", elo: 1196, prestige: 70 },
  { id: "example-16", company: "MIT Media Lab", school: "Northeastern", level: "Student", discipline: "software", elo: 1188, prestige: 72 },
  { id: "example-17", company: "PlayStation", school: "Waterloo", level: "Student", discipline: "software", elo: 1184, prestige: 68 },
  { id: "example-18", company: "Texas Instruments India", school: null, level: "New grad", discipline: "software", elo: 1176, prestige: 66 },
  { id: "example-19", company: "TD Bank", school: "NJIT", level: "Student", discipline: "software", elo: 1168, prestige: 62 },
  { id: "example-20", company: "Honeywell Technologies", school: "Stony Brook", level: "Student", discipline: "software", elo: 1160, prestige: 60 },
  { id: "example-21", company: "Grammarly", school: "Waterloo", level: "Student", discipline: "software", elo: 1152, prestige: 58 },
  { id: "example-22", company: "Tenstorrent", school: "Waterloo", level: "Student", discipline: "software", elo: 1144, prestige: 56 },
  { id: "example-23", company: "IBM", school: "UPES", level: "Student", discipline: "software", elo: 1136, prestige: 52 },
  { id: "example-24", company: "Blackhawk Network", school: "Maryland", level: "New grad", discipline: "software", elo: 1128, prestige: 48 },
  { id: "example-25", company: "Cargill", school: "Chapman", level: "New grad", discipline: "software", elo: 1120, prestige: 46 },
  { id: "example-26", company: "UniteCare Software Solutions", school: "IIT Madras", level: "New grad", discipline: "software", elo: 1118, prestige: 45 },
  { id: "example-27", company: "Expedia Group", school: "Virginia", level: "Student", discipline: "software", elo: 1112, prestige: 44 },
  { id: "example-28", company: "Fenergo", school: "Dundalk", level: "Student", discipline: "software", elo: 1104, prestige: 42 },
  { id: "example-29", company: "Dassault Systèmes", school: "UC Irvine", level: "Student", discipline: "software", elo: 1096, prestige: 40 },
  { id: "example-30", company: "GoDaddy", school: "Florida", level: "Student", discipline: "software", elo: 1088, prestige: 38 },
  { id: "example-31", company: "Verkada", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1080, prestige: 36 },
  { id: "example-32", company: "Tata Technologies Limited", school: "SMIT", level: "Student", discipline: "software", elo: 1072, prestige: 34 },
  { id: "example-33", company: "Infosys", school: "Amity", level: "Student", discipline: "software", elo: 1064, prestige: 33 },
  { id: "example-34", company: "Cognizant", school: "SGSITS", level: "New grad", discipline: "electrical", elo: 1056, prestige: 32 },
  { id: "example-35", company: "Pinnacle Labs Pvt. Ltd", school: "VIT", level: "Student", discipline: "software", elo: 1048, prestige: 30 },
  { id: "example-36", company: "Sooru.AI", school: "VIT", level: "New grad", discipline: "software", elo: 1040, prestige: 29 },
  { id: "example-37", company: "PayGlocal", school: "Chitkara", level: "Student", discipline: "software", elo: 1032, prestige: 28 },
  { id: "example-38", company: "Astrik", school: "FAST-NUCES", level: "Student", discipline: "software", elo: 1024, prestige: 26 },
  { id: "example-39", company: "Flops and Friends", school: "Northeastern", level: "Student", discipline: "software", elo: 1016, prestige: 24 },
  { id: "example-40", company: "VALT Health", school: "Northeastern", level: "Student", discipline: "software", elo: 1008, prestige: 22 },
  { id: "example-41", company: "Trailspur Capital Partners", school: "TCU", level: "New grad", discipline: "software", elo: 1000, prestige: 20 },
  { id: "example-42", company: "Semgrep", school: "Colby", level: "Student", discipline: "software", elo: 992, prestige: 19 },
  { id: "example-43", company: "Mobile Klinik", school: "Waterloo", level: "Student", discipline: "computer", elo: 984, prestige: 18 },
  { id: "example-44", company: "Zaalima Development", school: "IIIT", level: "Student", discipline: "software", elo: 980, prestige: 18 },
  { id: "example-45", company: "Food For Good", school: "Toronto Metropolitan", level: "Student", discipline: "software", elo: 976, prestige: 17 },
  { id: "example-46", company: null, school: "Cornell", level: "Student", discipline: "software", elo: 971, prestige: 18 },
  { id: "example-47", company: "McDonald's", school: "McGill", level: "Student", discipline: "software", elo: 968, prestige: 16 },
  { id: "example-48", company: "TechtoGreen Drone & Robotics Private Limited", school: "VIT-AP", level: "Student", discipline: "software", elo: 964, prestige: 16 },
  { id: "example-49", company: "City of Stockton", school: "Pacific", level: "New grad", discipline: "software", elo: 960, prestige: 16 },
  { id: "example-50", company: "WEDOGOOD", school: "RCOEM", level: "Student", discipline: "software", elo: 956, prestige: 15 },
  { id: "example-51", company: "Vet Scientia", school: "Sierra College", level: "Student", discipline: "software", elo: 952, prestige: 15 },
  { id: "example-52", company: "Assigninc Solution Pvt. Ltd", school: "Poornima", level: "Student", discipline: "software", elo: 948, prestige: 16 },
  { id: "example-53", company: "Webamboos", school: "Timișoara", level: "Student", discipline: "software", elo: 944, prestige: 15 },
  { id: "example-54", company: "Suyog Electricals Ltd", school: "MS University", level: "Student", discipline: "software", elo: 940, prestige: 14 },
  { id: "example-55", company: "Appergence OPC", school: "Makati", level: "Student", discipline: "software", elo: 936, prestige: 14 },
  { id: "example-56", company: "FlyRank AI", school: "Rajarambapu", level: "Student", discipline: "software", elo: 934, prestige: 14 },
  { id: "example-57", company: "The Whiskey Library", school: "GTBIT", level: "New grad", discipline: "software", elo: 931, prestige: 14 },
];

/** Example Elo values used to fill the around-you histogram. */
export const EXAMPLE_ELOS: readonly number[] = EXAMPLE_RESUMES.map((row) => row.elo);

export const SAMPLE_PRESTIGE: Readonly<Record<string, number>> = Object.fromEntries(
  EXAMPLE_RESUMES.flatMap((row) => {
    const key = prestigeKey(row.company, row.discipline);
    return key ? [[key, row.prestige]] : [];
  }),
);

function example(row: ExampleResume): PersonCard {
  const who = [row.level, row.school].filter(Boolean).join(" · ");
  return {
    id: row.id,
    name: who ? `Example · ${who}` : "Example · Resume",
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

export const SAMPLE_FRIENDS: readonly PersonCard[] = EXAMPLE_RESUMES.filter((row) => row.company).map(example);

export function isExamplePerson(id: string): boolean {
  return id.startsWith("example-");
}
