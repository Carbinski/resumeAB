import { EXAMPLE_SCORES } from "./example-scores.ts";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart, drawn from the public résumé corpora
 * in tests/fixtures/cs and tests/fixtures/noncs. Schools, employers, and
 * levels come from those résumés. Elo is the ladder score from placing that
 * résumé. Prestige is the cached Jev score for the company and major.
 */
export interface ExampleResume {
  id: string;
  company: string | null;
  school: string | null;
  level: "Student" | "New grad";
  discipline: FieldId;
  overall: number;
  elo: number;
}

interface ExampleIdentity {
  id: string;
  company: string | null;
  school: string | null;
  level: "Student" | "New grad";
  discipline: FieldId;
}

const EXAMPLE_IDENTITIES: readonly ExampleIdentity[] = [
  { id: "example-01", company: "SpaceX", school: "Michigan", level: "Student", discipline: "software" },
  { id: "example-02", company: "Google", school: "Cornell", level: "Student", discipline: "software" },
  { id: "example-03", company: "Meta", school: "Cambridge", level: "Student", discipline: "software" },
  { id: "example-04", company: "Apple", school: "South Florida", level: "Student", discipline: "software" },
  { id: "example-05", company: "Uber", school: "BITS Pilani", level: "New grad", discipline: "electrical" },
  { id: "example-07", company: "Palantir", school: "Michigan", level: "New grad", discipline: "electrical" },
  { id: "example-08", company: "Stripe", school: "Washington", level: "New grad", discipline: "computer" },
  { id: "example-09", company: "LinkedIn", school: "Waterloo", level: "Student", discipline: "software" },
  { id: "example-10", company: "NASA", school: "San Jose State", level: "Student", discipline: "computer" },
  { id: "example-11", company: "AMD", school: "UC Santa Barbara", level: "Student", discipline: "computer" },
  { id: "example-12", company: "Intel", school: "Berkeley", level: "Student", discipline: "electrical" },
  { id: "example-13", company: "Goldman Sachs", school: "Edinburgh", level: "Student", discipline: "software" },
  { id: "example-14", company: "Capital One", school: "Berkeley", level: "Student", discipline: "software" },
  { id: "example-15", company: "Shopify", school: "Waterloo", level: "Student", discipline: "software" },
  { id: "example-17", company: "PlayStation", school: "Waterloo", level: "Student", discipline: "software" },
  { id: "example-18", company: "Texas Instruments India", school: null, level: "New grad", discipline: "software" },
  { id: "example-19", company: "TD Bank", school: "NJIT", level: "Student", discipline: "software" },
  { id: "example-20", company: "Honeywell Technologies", school: "Stony Brook", level: "Student", discipline: "software" },
  { id: "example-21", company: "Grammarly", school: "Waterloo", level: "Student", discipline: "software" },
  { id: "example-22", company: "Tenstorrent", school: "Waterloo", level: "Student", discipline: "software" },
  { id: "example-23", company: "IBM", school: "UPES", level: "Student", discipline: "software" },
  { id: "example-24", company: "Blackhawk Network", school: "Maryland", level: "New grad", discipline: "software" },
  { id: "example-25", company: "Cargill", school: "Chapman", level: "New grad", discipline: "software" },
  { id: "example-26", company: "UniteCare Software Solutions", school: "IIT Madras", level: "New grad", discipline: "software" },
  { id: "example-27", company: "Expedia Group", school: "Virginia", level: "Student", discipline: "software" },
  { id: "example-28", company: "Fenergo", school: "Dundalk", level: "Student", discipline: "software" },
  { id: "example-29", company: "Dassault Systèmes", school: "UC Irvine", level: "Student", discipline: "software" },
  { id: "example-30", company: "GoDaddy", school: "Florida", level: "Student", discipline: "software" },
  { id: "example-31", company: "Verkada", school: "Georgia Tech", level: "Student", discipline: "software" },
  { id: "example-32", company: "Tata Technologies Limited", school: "SMIT", level: "Student", discipline: "software" },
  { id: "example-33", company: "Infosys", school: "Amity", level: "Student", discipline: "software" },
  { id: "example-34", company: "Cognizant", school: "SGSITS", level: "New grad", discipline: "electrical" },
  { id: "example-35", company: "Pinnacle Labs Pvt. Ltd", school: "VIT", level: "Student", discipline: "software" },
  { id: "example-36", company: "Sooru.AI", school: "VIT", level: "New grad", discipline: "software" },
  { id: "example-37", company: "PayGlocal", school: "Chitkara", level: "Student", discipline: "software" },
  { id: "example-38", company: "Astrik", school: "FAST-NUCES", level: "Student", discipline: "software" },
  { id: "example-39", company: "Flops and Friends", school: "Northeastern", level: "Student", discipline: "software" },
  { id: "example-40", company: "VALT Health", school: "Northeastern", level: "Student", discipline: "software" },
  { id: "example-41", company: "Trailspur Capital Partners", school: "TCU", level: "New grad", discipline: "software" },
  { id: "example-42", company: "Semgrep", school: "Colby", level: "Student", discipline: "software" },
  { id: "example-43", company: "Mobile Klinik", school: "Waterloo", level: "Student", discipline: "computer" },
  { id: "example-44", company: "Zaalima Development", school: "IIIT", level: "Student", discipline: "software" },
  { id: "example-45", company: "Food For Good", school: "Toronto Metropolitan", level: "Student", discipline: "software" },
  { id: "example-46", company: null, school: "Cornell", level: "Student", discipline: "software" },
  { id: "example-47", company: "McDonald's", school: "McGill", level: "Student", discipline: "software" },
  { id: "example-48", company: "TechtoGreen Drone & Robotics Private Limited", school: "VIT-AP", level: "Student", discipline: "software" },
  { id: "example-49", company: "City of Stockton", school: "Pacific", level: "New grad", discipline: "software" },
  { id: "example-50", company: "WEDOGOOD", school: "RCOEM", level: "Student", discipline: "software" },
  { id: "example-51", company: "Vet Scientia", school: "Sierra College", level: "Student", discipline: "software" },
  { id: "example-52", company: "Assigninc Solution Pvt. Ltd", school: "Poornima", level: "Student", discipline: "software" },
  { id: "example-53", company: "Webamboos", school: "Timișoara", level: "Student", discipline: "software" },
  { id: "example-54", company: "Suyog Electricals Ltd", school: "MS University", level: "Student", discipline: "software" },
  { id: "example-55", company: "Appergence OPC", school: "Makati", level: "Student", discipline: "software" },
  { id: "example-56", company: "FlyRank AI", school: "Rajarambapu", level: "Student", discipline: "software" },
  { id: "example-57", company: "The Whiskey Library", school: "GTBIT", level: "New grad", discipline: "software" },
  { id: "example-58", company: "Ames National Laboratory", school: "Iowa State", level: "Student", discipline: "computer" },
  { id: "example-59", company: "Northeast Metropolitan Regional Vocational School", school: "UMass Lowell", level: "New grad", discipline: "software" },
  { id: "example-60", company: "Engie Energy Access", school: "Pacific Lutheran", level: "Student", discipline: "software" },
  { id: "example-61", company: "LokaLingo Tech AI Startup", school: "San Diego Community College", level: "Student", discipline: "software" },
  { id: "example-62", company: "U.S. Department of Homeland Security", school: "Mercy", level: "Student", discipline: "software" },
  { id: "example-63", company: "iMerit Technology", school: "LSU New Orleans", level: "New grad", discipline: "software" },
  { id: "example-64", company: "YMCA", school: "UNC", level: "Student", discipline: "software" },
  { id: "example-65", company: "WorkSource Spokane", school: "Eastern Washington", level: "Student", discipline: "software" },
  { id: "example-66", company: "Morgan State University Applied AI Lab", school: "Morgan State", level: "Student", discipline: "software" },
  { id: "example-67", company: "Amazon", school: "Western Governors", level: "Student", discipline: "software" },
  { id: "example-68", company: "Adobe", school: "Alabama A&M", level: "Student", discipline: "software" },
  { id: "example-69", company: "Mary Mercedes Swim", school: "Michigan", level: "Student", discipline: "software" },
  { id: "example-70", company: "Family Dollar", school: "UMass Boston", level: "Student", discipline: "software" },
  { id: "example-71", company: "Intuitive Machines", school: "UT Austin", level: "Student", discipline: "mechanical" },
  { id: "example-72", company: "Blue Origin", school: "Georgia Tech", level: "Student", discipline: "aerospace" },
  { id: "example-73", company: "Cambridge Health Alliance", school: "UMass Boston", level: "Student", discipline: "finance" },
  { id: "example-74", company: "Exalta Group", school: "Kelley", level: "Student", discipline: "consulting" },
  { id: "example-75", company: "Deloitte", school: "Maryland", level: "Student", discipline: "software" },
  { id: "example-76", company: "Koops Automation Systems", school: "Calvin", level: "Student", discipline: "mechanical" },
  { id: "example-77", company: "Fleis & VandenBrink", school: "Calvin", level: "Student", discipline: "civil" },
  { id: "example-78", company: "Bank of America", school: "Clemson", level: "Student", discipline: "finance" },
  { id: "example-79", company: "Deloitte", school: "Clemson", level: "Student", discipline: "finance" },
  { id: "example-80", company: "Morgan Stanley", school: "Clemson", level: "Student", discipline: "finance" },
  { id: "example-81", company: "First National Bank of Bastrop", school: "Texas A&M", level: "Student", discipline: "finance" },
  { id: "example-82", company: "TE Connectivity", school: "Penn State", level: "Student", discipline: "mechanical" },
  { id: "example-83", company: "Harbinger Motors", school: "Stanford", level: "Student", discipline: "mechanical" },
  { id: "example-84", company: "GRU Space", school: "Berkeley", level: "Student", discipline: "mechanical" },
  { id: "example-85", company: "Daikin Comfort Technologies", school: "UT Austin", level: "Student", discipline: "mechanical" },
  { id: "example-86", company: "Soaring Aerospace", school: "UC Irvine", level: "Student", discipline: "aerospace" },
  { id: "example-87", company: "Concepts NREC", school: "Embry-Riddle", level: "Student", discipline: "aerospace" },
  { id: "example-88", company: "PCL Construction", school: "Purdue", level: "Student", discipline: "civil" },
  { id: "example-89", company: "Halmar International", school: "Tufts", level: "Student", discipline: "civil" },
  { id: "example-90", company: "Lawrence Berkeley National Laboratory", school: "Berkeley", level: "Student", discipline: "chemical" },
  { id: "example-91", company: "International Flavors & Fragrances", school: "UW-Madison", level: "Student", discipline: "chemical" },
  { id: "example-92", company: "Siemens Healthineers", school: "Helwan", level: "New grad", discipline: "biomedical" },
  { id: "example-93", company: "Sonic Concepts", school: "Georgia Tech", level: "Student", discipline: "biomedical" },
  { id: "example-94", company: "Westinghouse", school: "Northeastern", level: "Student", discipline: "electrical" },
  { id: "example-95", company: "Rocket Lab", school: "UC Riverside", level: "Student", discipline: "electrical" },
  { id: "example-96", company: "Cummins Power Generation", school: "Calvin", level: "Student", discipline: "mechanical" },
  { id: "example-97", company: "Gentex", school: "Calvin", level: "Student", discipline: "chemical" },
  { id: "example-98", company: "Moore & Bruggink", school: "Calvin", level: "Student", discipline: "civil" },
  { id: "example-99", company: "Dematic", school: "Calvin", level: "Student", discipline: "electrical" },
  { id: "example-100", company: "Colliers Engineering and Design", school: "Calvin", level: "Student", discipline: "civil" },
  { id: "example-101", company: "Consumers Energy", school: "Calvin", level: "Student", discipline: "electrical" },
  { id: "example-102", company: "Texas Instruments", school: "Michigan", level: "Student", discipline: "computer" },
  { id: "example-103", company: "Bio-Techne", school: "Michigan", level: "Student", discipline: "biomedical" },
  { id: "example-104", company: "Southwire", school: "Michigan", level: "Student", discipline: "chemical" },
  { id: "example-105", company: "SGH", school: "Michigan", level: "Student", discipline: "civil" },
  { id: "example-106", company: "Apple", school: "Michigan", level: "Student", discipline: "computer" },
  { id: "example-107", company: "NASA", school: "Michigan", level: "Student", discipline: "electrical" },
  { id: "example-108", company: "Toyota Motor North America", school: "Michigan", level: "Student", discipline: "mechanical" },
  { id: "example-109", company: "Tesla", school: "Michigan", level: "Student", discipline: "mechanical" },
  { id: "example-110", company: "PwC", school: "LSE", level: "New grad", discipline: "consulting" },
  { id: "example-111", company: "Avista Utilities", school: "Gonzaga", level: "Student", discipline: "biomedical" },
  { id: "example-112", company: "Vistra Corp", school: "Gonzaga", level: "Student", discipline: "mechanical" },
  { id: "example-113", company: "Bain & Company", school: "Texas A&M", level: "Student", discipline: "consulting" },
  { id: "example-114", company: "McKinsey & Company", school: "Texas A&M", level: "Student", discipline: "consulting" },
  { id: "example-115", company: "Alvarez and Marsal", school: "Texas A&M", level: "Student", discipline: "consulting" },
  { id: "example-116", company: "Aurora Flight Sciences", school: "Illinois", level: "Student", discipline: "aerospace" },
  { id: "example-117", company: "Varda Space Industries", school: "Maryland", level: "Student", discipline: "aerospace" },
  { id: "example-118", company: "Boeing", school: "Purdue", level: "Student", discipline: "aerospace" },
  { id: "example-119", company: "Boeing", school: "USC", level: "Student", discipline: "aerospace" },
  { id: "example-120", company: "Northrop Grumman", school: "Iowa State", level: "New grad", discipline: "aerospace" },
  { id: "example-121", company: "Siemens", school: "Purdue", level: "New grad", discipline: "aerospace" },
  { id: "example-122", company: "WHOOP", school: "Waterloo", level: "New grad", discipline: "biomedical" },
  { id: "example-123", company: "Genentech", school: "Penn", level: "Student", discipline: "biomedical" },
  { id: "example-124", company: "Exactech", school: "Florida", level: "New grad", discipline: "biomedical" },
  { id: "example-125", company: "Medtronic", school: "UC Irvine", level: "New grad", discipline: "biomedical" },
  { id: "example-126", company: "Moon Surgical", school: "Johns Hopkins", level: "New grad", discipline: "biomedical" },
  { id: "example-127", company: "Bio-Rad", school: "Michigan", level: "Student", discipline: "biomedical" },
  { id: "example-128", company: "ExxonMobil", school: "Illinois", level: "New grad", discipline: "chemical" },
  { id: "example-129", company: "Motiva", school: "UT Austin", level: "New grad", discipline: "chemical" },
  { id: "example-130", company: "Irving", school: "New Brunswick", level: "New grad", discipline: "chemical" },
  { id: "example-131", company: "Aavis Pharmaceuticals", school: "Penn State", level: "Student", discipline: "chemical" },
  { id: "example-132", company: "Intel", school: "NC State", level: "Student", discipline: "computer" },
  { id: "example-133", company: "Qualcomm", school: "Toronto", level: "Student", discipline: "computer" },
  { id: "example-134", company: "Qualcomm", school: "Texas A&M", level: "Student", discipline: "computer" },
  { id: "example-135", company: "Cadence", school: "Clemson", level: "Student", discipline: "computer" },
  { id: "example-136", company: "Walt Disney Imagineering", school: "UC San Diego", level: "Student", discipline: "electrical" },
  { id: "example-137", company: "Figure AI", school: "Memorial", level: "New grad", discipline: "electrical" },
  { id: "example-138", company: "Apple", school: "Waterloo", level: "Student", discipline: "electrical" },
  { id: "example-139", company: "SpaceX", school: "UNC Charlotte", level: "Student", discipline: "electrical" },
  { id: "example-140", company: "Altera", school: "Waterloo", level: "Student", discipline: "electrical" },
  { id: "example-141", company: "Emery Sapp & Sons", school: "Missouri", level: "Student", discipline: "civil" },
  { id: "example-142", company: "Burns & McDonnell", school: "Georgia", level: "New grad", discipline: "civil" },
  { id: "example-143", company: "Whiting-Turner", school: "Delaware", level: "New grad", discipline: "civil" },
  { id: "example-144", company: "Illinois Department of Transportation", school: "Southern Illinois", level: "Student", discipline: "civil" },
  { id: "example-145", company: "Tesla", school: "WashU", level: "Student", discipline: "mechanical" },
  { id: "example-146", company: "Tesla", school: "Purdue", level: "Student", discipline: "mechanical" },
  { id: "example-147", company: "SpaceX", school: "Iowa State", level: "New grad", discipline: "mechanical" },
  { id: "example-148", company: "SpaceX", school: "Cornell", level: "New grad", discipline: "mechanical" },
  { id: "example-149", company: "Tesla", school: "Queen's", level: "New grad", discipline: "mechanical" },
];

function scored(row: ExampleIdentity): ExampleResume {
  const score = EXAMPLE_SCORES[row.id];
  if (!score) throw new Error(`Missing ladder score for ${row.id}`);
  return { ...row, overall: score.overall, elo: score.major };
}

export const EXAMPLE_RESUMES: readonly ExampleResume[] = EXAMPLE_IDENTITIES.map(scored);

/** Overall Elo for each example résumé, used to fill the around-you histogram. */
export const EXAMPLE_ELOS: readonly number[] = EXAMPLE_RESUMES.map((row) => row.overall);

function example(row: ExampleResume): PersonCard {
  const who = [row.level, row.school].filter(Boolean).join(" · ");
  return {
    id: row.id,
    name: who ? `Example · ${who}` : "Example · Resume",
    company: row.company,
    school: row.school,
    discipline: row.discipline,
    connection: "none",
    scoresPublic: true,
    scores: [
      { id: "overall", label: "Overall", elo: row.overall, status: "rated" },
      {
        id: row.discipline,
        label: fieldLabel(row.discipline),
        elo: row.elo,
        status: "rated",
      },
    ],
  };
}

export const SAMPLE_FRIENDS: readonly PersonCard[] = EXAMPLE_RESUMES.filter(
  (row) => row.company || row.school,
).map(example);

export function isExamplePerson(id: string): boolean {
  return id.startsWith("example-");
}
