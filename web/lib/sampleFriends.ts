import { prestigeKey } from "./employers.ts";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart, drawn from the public résumé corpora
 * in tests/fixtures/cs and tests/fixtures/noncs. Schools, employers, and
 * levels come from those résumés. Elo and prestige are examples so the axes
 * have a shape. They are not ladder scores and they are not Jev prestige.
 * Elo is only loosely tied to employer prestige, with enough scatter that
 * the chart is a cloud rather than a line.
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
  { id: "example-01", company: "SpaceX", school: "Michigan", level: "Student", discipline: "software", elo: 1332, prestige: 79 },
  { id: "example-02", company: "Google", school: "Cornell", level: "Student", discipline: "software", elo: 1336, prestige: 90 },
  { id: "example-03", company: "Meta", school: "Cambridge", level: "Student", discipline: "software", elo: 1292, prestige: 90 },
  { id: "example-04", company: "Apple", school: "South Florida", level: "Student", discipline: "software", elo: 1218, prestige: 81 },
  { id: "example-05", company: "Uber", school: "BITS Pilani", level: "New grad", discipline: "electrical", elo: 1310, prestige: 90 },
  { id: "example-06", company: "NVIDIA", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1330, prestige: 90 },
  { id: "example-07", company: "Palantir", school: "Michigan", level: "New grad", discipline: "electrical", elo: 1012, prestige: 90 },
  { id: "example-08", company: "Stripe", school: "Washington", level: "New grad", discipline: "computer", elo: 1175, prestige: 88 },
  { id: "example-09", company: "LinkedIn", school: "Waterloo", level: "Student", discipline: "software", elo: 1285, prestige: 67 },
  { id: "example-10", company: "NASA", school: "San Jose State", level: "Student", discipline: "computer", elo: 1244, prestige: 72 },
  { id: "example-11", company: "AMD", school: "UC Santa Barbara", level: "Student", discipline: "computer", elo: 1146, prestige: 64 },
  { id: "example-12", company: "Intel", school: "Berkeley", level: "Student", discipline: "electrical", elo: 1215, prestige: 51 },
  { id: "example-13", company: "Goldman Sachs", school: "Edinburgh", level: "Student", discipline: "software", elo: 988, prestige: 84 },
  { id: "example-14", company: "Capital One", school: "Berkeley", level: "Student", discipline: "software", elo: 1234, prestige: 49 },
  { id: "example-15", company: "Shopify", school: "Waterloo", level: "Student", discipline: "software", elo: 1164, prestige: 70 },
  { id: "example-16", company: "MIT Media Lab", school: "Northeastern", level: "Student", discipline: "software", elo: 1282, prestige: 53 },
  { id: "example-17", company: "PlayStation", school: "Waterloo", level: "Student", discipline: "software", elo: 1303, prestige: 66 },
  { id: "example-18", company: "Texas Instruments India", school: null, level: "New grad", discipline: "software", elo: 1169, prestige: 77 },
  { id: "example-19", company: "TD Bank", school: "NJIT", level: "Student", discipline: "software", elo: 1128, prestige: 71 },
  { id: "example-20", company: "Honeywell Technologies", school: "Stony Brook", level: "Student", discipline: "software", elo: 1226, prestige: 48 },
  { id: "example-21", company: "Grammarly", school: "Waterloo", level: "Student", discipline: "software", elo: 1185, prestige: 78 },
  { id: "example-22", company: "Tenstorrent", school: "Waterloo", level: "Student", discipline: "software", elo: 1051, prestige: 63 },
  { id: "example-23", company: "IBM", school: "UPES", level: "Student", discipline: "software", elo: 1078, prestige: 78 },
  { id: "example-24", company: "Blackhawk Network", school: "Maryland", level: "New grad", discipline: "software", elo: 1163, prestige: 50 },
  { id: "example-25", company: "Cargill", school: "Chapman", level: "New grad", discipline: "software", elo: 1084, prestige: 67 },
  { id: "example-26", company: "UniteCare Software Solutions", school: "IIT Madras", level: "New grad", discipline: "software", elo: 1007, prestige: 47 },
  { id: "example-27", company: "Expedia Group", school: "Virginia", level: "Student", discipline: "software", elo: 1112, prestige: 45 },
  { id: "example-28", company: "Fenergo", school: "Dundalk", level: "Student", discipline: "software", elo: 1175, prestige: 52 },
  { id: "example-29", company: "Dassault Systèmes", school: "UC Irvine", level: "Student", discipline: "software", elo: 1065, prestige: 60 },
  { id: "example-30", company: "GoDaddy", school: "Florida", level: "Student", discipline: "software", elo: 1035, prestige: 61 },
  { id: "example-31", company: "Verkada", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1148, prestige: 43 },
  { id: "example-32", company: "Tata Technologies Limited", school: "SMIT", level: "Student", discipline: "software", elo: 1134, prestige: 28 },
  { id: "example-33", company: "Infosys", school: "Amity", level: "Student", discipline: "software", elo: 1003, prestige: 28 },
  { id: "example-34", company: "Cognizant", school: "SGSITS", level: "New grad", discipline: "electrical", elo: 1019, prestige: 40 },
  { id: "example-35", company: "Pinnacle Labs Pvt. Ltd", school: "VIT", level: "Student", discipline: "software", elo: 1107, prestige: 21 },
  { id: "example-36", company: "Sooru.AI", school: "VIT", level: "New grad", discipline: "software", elo: 1030, prestige: 21 },
  { id: "example-37", company: "PayGlocal", school: "Chitkara", level: "Student", discipline: "software", elo: 921, prestige: 54 },
  { id: "example-38", company: "Astrik", school: "FAST-NUCES", level: "Student", discipline: "software", elo: 992, prestige: 23 },
  { id: "example-39", company: "Flops and Friends", school: "Northeastern", level: "Student", discipline: "software", elo: 1057, prestige: 26 },
  { id: "example-40", company: "VALT Health", school: "Northeastern", level: "Student", discipline: "software", elo: 950, prestige: 34 },
  { id: "example-41", company: "Trailspur Capital Partners", school: "TCU", level: "New grad", discipline: "software", elo: 921, prestige: 38 },
  { id: "example-42", company: "Semgrep", school: "Colby", level: "Student", discipline: "software", elo: 1030, prestige: 58 },
  { id: "example-43", company: "Mobile Klinik", school: "Waterloo", level: "Student", discipline: "computer", elo: 1186, prestige: 20 },
  { id: "example-44", company: "Zaalima Development", school: "IIIT", level: "Student", discipline: "software", elo: 946, prestige: 21 },
  { id: "example-45", company: "Food For Good", school: "Toronto Metropolitan", level: "Student", discipline: "software", elo: 1104, prestige: 12 },
  { id: "example-46", company: null, school: "Cornell", level: "Student", discipline: "software", elo: 1087, prestige: 18 },
  { id: "example-47", company: "McDonald's", school: "McGill", level: "Student", discipline: "software", elo: 1044, prestige: 13 },
  { id: "example-48", company: "TechtoGreen Drone & Robotics Private Limited", school: "VIT-AP", level: "Student", discipline: "software", elo: 933, prestige: 19 },
  { id: "example-49", company: "City of Stockton", school: "Pacific", level: "New grad", discipline: "software", elo: 976, prestige: 21 },
  { id: "example-50", company: "WEDOGOOD", school: "RCOEM", level: "Student", discipline: "software", elo: 1045, prestige: 18 },
  { id: "example-51", company: "Vet Scientia", school: "Sierra College", level: "Student", discipline: "software", elo: 938, prestige: 14 },
  { id: "example-52", company: "Assigninc Solution Pvt. Ltd", school: "Poornima", level: "Student", discipline: "software", elo: 944, prestige: 17 },
  { id: "example-53", company: "Webamboos", school: "Timișoara", level: "Student", discipline: "software", elo: 972, prestige: 25 },
  { id: "example-54", company: "Suyog Electricals Ltd", school: "MS University", level: "Student", discipline: "software", elo: 1002, prestige: 22 },
  { id: "example-55", company: "Appergence OPC", school: "Makati", level: "Student", discipline: "software", elo: 955, prestige: 14 },
  { id: "example-56", company: "FlyRank AI", school: "Rajarambapu", level: "Student", discipline: "software", elo: 966, prestige: 36 },
  { id: "example-57", company: "The Whiskey Library", school: "GTBIT", level: "New grad", discipline: "software", elo: 1029, prestige: 12 },

  { id: "example-58", company: "Ames National Laboratory", school: "Iowa State", level: "Student", discipline: "computer", elo: 1172, prestige: 53 },
  { id: "example-59", company: "Northeast Metropolitan Regional Vocational School", school: "UMass Lowell", level: "New grad", discipline: "software", elo: 1216, prestige: 12 },
  { id: "example-60", company: "Engie Energy Access", school: "Pacific Lutheran", level: "Student", discipline: "software", elo: 1052, prestige: 28 },
  { id: "example-61", company: "LokaLingo Tech AI Startup", school: "San Diego Community College", level: "Student", discipline: "software", elo: 1292, prestige: 19 },
  { id: "example-62", company: "U.S. Department of Homeland Security", school: "Mercy", level: "Student", discipline: "software", elo: 1134, prestige: 51 },
  { id: "example-63", company: "iMerit Technology", school: "LSU New Orleans", level: "New grad", discipline: "software", elo: 1026, prestige: 28 },
  { id: "example-64", company: "YMCA", school: "UNC", level: "Student", discipline: "software", elo: 1088, prestige: 16 },
  { id: "example-65", company: "WorkSource Spokane", school: "Eastern Washington", level: "Student", discipline: "software", elo: 968, prestige: 22 },
  { id: "example-66", company: "Morgan State University Applied AI Lab", school: "Morgan State", level: "Student", discipline: "software", elo: 1264, prestige: 28 },
  { id: "example-67", company: "Amazon", school: "Western Governors", level: "Student", discipline: "software", elo: 924, prestige: 88 },
  { id: "example-68", company: "Adobe", school: "Alabama A&M", level: "Student", discipline: "software", elo: 1108, prestige: 67 },
  { id: "example-69", company: "Mary Mercedes Swim", school: "Michigan", level: "Student", discipline: "software", elo: 1326, prestige: 22 },
  { id: "example-70", company: "Family Dollar", school: "UMass Boston", level: "Student", discipline: "software", elo: 938, prestige: 16 },
  { id: "example-71", company: "Intuitive Machines", school: "UT Austin", level: "Student", discipline: "mechanical", elo: 1310, prestige: 55 },
  { id: "example-72", company: "Blue Origin", school: "Georgia Tech", level: "Student", discipline: "aerospace", elo: 1198, prestige: 90 },
  { id: "example-73", company: "Cambridge Health Alliance", school: "UMass Boston", level: "Student", discipline: "finance", elo: 1224, prestige: 28 },
  { id: "example-74", company: "Exalta Group", school: "Kelley", level: "Student", discipline: "consulting", elo: 1270, prestige: 30 },
  { id: "example-75", company: "Deloitte", school: "Maryland", level: "Student", discipline: "software", elo: 956, prestige: 78 },
  { id: "example-76", company: "Koops Automation Systems", school: "Calvin", level: "Student", discipline: "mechanical", elo: 1252, prestige: 28 },
  { id: "example-77", company: "Fleis & VandenBrink", school: "Calvin", level: "Student", discipline: "civil", elo: 1232, prestige: 28 },
  { id: "example-78", company: "Bank of America", school: "Clemson", level: "Student", discipline: "finance", elo: 996, prestige: 72 },
  { id: "example-79", company: "Deloitte", school: "Clemson", level: "Student", discipline: "finance", elo: 1176, prestige: 78 },
  { id: "example-80", company: "Morgan Stanley", school: "Clemson", level: "Student", discipline: "finance", elo: 948, prestige: 90 },
  { id: "example-81", company: "First National Bank of Bastrop", school: "Texas A&M", level: "Student", discipline: "finance", elo: 1142, prestige: 27 },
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
