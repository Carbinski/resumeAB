import { prestigeKey } from "./employers.ts";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart, drawn from the public résumé corpus
 * in tests/fixtures/reddit_cs. Elo and prestige are examples so the axes have
 * a shape. They are not ladder scores and they are not Jev prestige.
 */
export interface ExampleResume {
  id: string;
  company: string | null;
  discipline: FieldId;
  elo: number;
  prestige: number;
}

export const EXAMPLE_RESUMES: readonly ExampleResume[] = [
  { id: "example-01", company: "Amazon Web Services", discipline: "software", elo: 1304, prestige: 90 },
  { id: "example-02", company: "Autodesk", discipline: "software", elo: 1258, prestige: 78 },
  { id: "example-03", company: "Mobile Klinik", discipline: "computer", elo: 1007, prestige: 22 },
  { id: "example-04", company: "Paychex", discipline: "software", elo: 1168, prestige: 62 },
  { id: "example-05", company: "Engineering Without Borders", discipline: "electrical", elo: 966, prestige: 18 },
  { id: "example-06", company: "McDonald's", discipline: "software", elo: 1049, prestige: 30 },
  { id: "example-07", company: "Walnutech PBC", discipline: "software", elo: 1024, prestige: 24 },
  { id: "example-08", company: "Advantus Corp", discipline: "software", elo: 1007, prestige: 28 },
  { id: "example-09", company: "Netsol IT Solution", discipline: "software", elo: 1028, prestige: 26 },
  { id: "example-10", company: null, discipline: "software", elo: 971, prestige: 18 },
  { id: "example-11", company: "GOCO", discipline: "computer", elo: 1072, prestige: 34 },
  { id: "example-12", company: "Vaidsys Technologies", discipline: "software", elo: 1110, prestige: 38 },
  { id: "example-13", company: "Docny", discipline: "software", elo: 1046, prestige: 29 },
  { id: "example-14", company: "OmniMarketX", discipline: "computer", elo: 1113, prestige: 38 },
  { id: "example-15", company: "Suyog Electricals Ltd", discipline: "software", elo: 937, prestige: 16 },
  { id: "example-16", company: "Food For Good", discipline: "software", elo: 931, prestige: 14 },
  { id: "example-17", company: "Rowan IRT", discipline: "software", elo: 1054, prestige: 30 },
  { id: "example-18", company: "BMO", discipline: "software", elo: 1173, prestige: 66 },
  { id: "example-19", company: "Best Buy Canada", discipline: "software", elo: 1085, prestige: 34 },
  { id: "example-20", company: "Texas Instruments India", discipline: "software", elo: 1286, prestige: 80 },
  { id: "example-21", company: "IBM", discipline: "software", elo: 1230, prestige: 76 },
  { id: "example-22", company: "Swiggy", discipline: "software", elo: 1176, prestige: 68 },
  { id: "example-23", company: "Xopuntech India Pvt. Ltd", discipline: "software", elo: 1087, prestige: 36 },
  { id: "example-24", company: "BluePMS Software Solutions", discipline: "software", elo: 944, prestige: 17 },
  { id: "example-25", company: "Ashok Leyland", discipline: "software", elo: 1149, prestige: 54 },
  { id: "example-26", company: "emSphere Technologies", discipline: "electrical", elo: 1093, prestige: 36 },
  { id: "example-27", company: "Amazon", discipline: "software", elo: 1307, prestige: 90 },
  { id: "example-28", company: "RxBB.io", discipline: "software", elo: 1064, prestige: 33 },
  { id: "example-29", company: "Lear Corporation", discipline: "software", elo: 1153, prestige: 58 },
  { id: "example-30", company: "FOSSEE", discipline: "software", elo: 1133, prestige: 39 },
  { id: "example-31", company: "Cognizant", discipline: "electrical", elo: 1134, prestige: 48 },
  { id: "example-32", company: "Acceldata", discipline: "software", elo: 944, prestige: 17 },
  { id: "example-33", company: "Amazon", discipline: "software", elo: 1337, prestige: 90 },
  { id: "example-34", company: "Mercedes-Benz", discipline: "software", elo: 1178, prestige: 74 },
  { id: "example-35", company: "British Columbia Electronic Library Network", discipline: "software", elo: 1046, prestige: 28 },
  { id: "example-36", company: "The Aerospace Corporation", discipline: "computer", elo: 1184, prestige: 74 },
  { id: "example-37", company: "PerfectMatch.ai", discipline: "software", elo: 1107, prestige: 37 },
  { id: "example-38", company: "City of Stockton", discipline: "software", elo: 1132, prestige: 38 },
  { id: "example-39", company: "Samsung Innovation Campus", discipline: "software", elo: 1172, prestige: 64 },
  { id: "example-40", company: "Uber", discipline: "electrical", elo: 1290, prestige: 86 },
  { id: "example-41", company: "Accenture", discipline: "electrical", elo: 1154, prestige: 58 },
  { id: "example-42", company: "IBM", discipline: "software", elo: 1242, prestige: 76 },
  { id: "example-43", company: "Tata Consultancy Services", discipline: "software", elo: 1146, prestige: 52 },
  { id: "example-44", company: "Infor", discipline: "software", elo: 1158, prestige: 60 },
  { id: "example-45", company: "Ask WebSolutions", discipline: "software", elo: 1068, prestige: 33 },
  { id: "example-46", company: "TechDigi Software Pvt. Ltd", discipline: "software", elo: 1030, prestige: 26 },
  { id: "example-47", company: "Lognormal", discipline: "software", elo: 1014, prestige: 22 },
  { id: "example-48", company: "SynkDot Labs Pvt. Ltd", discipline: "software", elo: 951, prestige: 17 },
  { id: "example-49", company: "PyxisBlu Solutions Pvt. Ltd", discipline: "software", elo: 1064, prestige: 31 },
  { id: "example-50", company: "NPT Solution", discipline: "software", elo: 975, prestige: 18 },
  { id: "example-51", company: "Qyupe Software Pvt. Ltd", discipline: "software", elo: 1002, prestige: 19 },
  { id: "example-52", company: "Naxasware", discipline: "software", elo: 1092, prestige: 34 },
  { id: "example-53", company: "Testright Nanosystems", discipline: "software", elo: 1020, prestige: 22 },
  { id: "example-54", company: "Tiesverse", discipline: "software", elo: 1047, prestige: 29 },
  { id: "example-55", company: "InvizioX", discipline: "software", elo: 957, prestige: 17 },
  { id: "example-56", company: "Infosys Springboard", discipline: "software", elo: 1140, prestige: 50 },
  { id: "example-57", company: "MPOnline Limited", discipline: "software", elo: 1070, prestige: 33 },
  { id: "example-58", company: "Intune AI", discipline: "software", elo: 997, prestige: 18 },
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
  return {
    id: row.id,
    name: row.company ? `Example · ${row.company}` : "Example · Resume",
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
