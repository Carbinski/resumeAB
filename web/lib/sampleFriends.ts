import { prestigeKey } from "./employers.ts";
import { fieldLabel, type FieldId } from "./fields.ts";
import type { PersonCard } from "./types.ts";

/**
 * Stand-in points for the friends chart, drawn from the public résumé corpora
 * in tests/fixtures/cs and tests/fixtures/noncs. Schools, employers, and
 * levels come from those résumés. Elo and prestige are examples so the axes
 * have a shape. They are not ladder scores and they are not Jev prestige.
 * Elo is only loosely tied to employer prestige.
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
  { id: "example-01", company: "SpaceX", school: "Michigan", level: "Student", discipline: "software", elo: 1332, prestige: 90 },
  { id: "example-02", company: "Google", school: "Cornell", level: "Student", discipline: "software", elo: 1336, prestige: 90 },
  { id: "example-03", company: "Meta", school: "Cambridge", level: "Student", discipline: "software", elo: 1292, prestige: 88 },
  { id: "example-04", company: "Apple", school: "South Florida", level: "Student", discipline: "software", elo: 1218, prestige: 86 },
  { id: "example-05", company: "Uber", school: "BITS Pilani", level: "New grad", discipline: "electrical", elo: 1310, prestige: 84 },
  { id: "example-06", company: "NVIDIA", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1330, prestige: 86 },
  { id: "example-07", company: "Palantir", school: "Michigan", level: "New grad", discipline: "electrical", elo: 1012, prestige: 82 },
  { id: "example-08", company: "Stripe", school: "Washington", level: "New grad", discipline: "computer", elo: 1175, prestige: 80 },
  { id: "example-09", company: "LinkedIn", school: "Waterloo", level: "Student", discipline: "software", elo: 1285, prestige: 78 },
  { id: "example-10", company: "NASA", school: "San Jose State", level: "Student", discipline: "computer", elo: 1244, prestige: 76 },
  { id: "example-11", company: "AMD", school: "UC Santa Barbara", level: "Student", discipline: "computer", elo: 1146, prestige: 76 },
  { id: "example-12", company: "Intel", school: "Berkeley", level: "Student", discipline: "electrical", elo: 1215, prestige: 74 },
  { id: "example-13", company: "Goldman Sachs", school: "Edinburgh", level: "Student", discipline: "software", elo: 988, prestige: 74 },
  { id: "example-14", company: "Capital One", school: "Berkeley", level: "Student", discipline: "software", elo: 1234, prestige: 72 },
  { id: "example-15", company: "Shopify", school: "Waterloo", level: "Student", discipline: "software", elo: 1164, prestige: 70 },
  { id: "example-16", company: "MIT Media Lab", school: "Northeastern", level: "Student", discipline: "software", elo: 1282, prestige: 72 },
  { id: "example-17", company: "PlayStation", school: "Waterloo", level: "Student", discipline: "software", elo: 1303, prestige: 68 },
  { id: "example-18", company: "Texas Instruments India", school: null, level: "New grad", discipline: "software", elo: 1169, prestige: 66 },
  { id: "example-19", company: "TD Bank", school: "NJIT", level: "Student", discipline: "software", elo: 1128, prestige: 62 },
  { id: "example-20", company: "Honeywell Technologies", school: "Stony Brook", level: "Student", discipline: "software", elo: 1226, prestige: 60 },
  { id: "example-21", company: "Grammarly", school: "Waterloo", level: "Student", discipline: "software", elo: 1185, prestige: 58 },
  { id: "example-22", company: "Tenstorrent", school: "Waterloo", level: "Student", discipline: "software", elo: 1051, prestige: 56 },
  { id: "example-23", company: "IBM", school: "UPES", level: "Student", discipline: "software", elo: 1078, prestige: 52 },
  { id: "example-24", company: "Blackhawk Network", school: "Maryland", level: "New grad", discipline: "software", elo: 1163, prestige: 48 },
  { id: "example-25", company: "Cargill", school: "Chapman", level: "New grad", discipline: "software", elo: 1084, prestige: 46 },
  { id: "example-26", company: "UniteCare Software Solutions", school: "IIT Madras", level: "New grad", discipline: "software", elo: 1007, prestige: 45 },
  { id: "example-27", company: "Expedia Group", school: "Virginia", level: "Student", discipline: "software", elo: 1112, prestige: 44 },
  { id: "example-28", company: "Fenergo", school: "Dundalk", level: "Student", discipline: "software", elo: 1175, prestige: 42 },
  { id: "example-29", company: "Dassault Systèmes", school: "UC Irvine", level: "Student", discipline: "software", elo: 1065, prestige: 40 },
  { id: "example-30", company: "GoDaddy", school: "Florida", level: "Student", discipline: "software", elo: 1035, prestige: 38 },
  { id: "example-31", company: "Verkada", school: "Georgia Tech", level: "Student", discipline: "software", elo: 1148, prestige: 36 },
  { id: "example-32", company: "Tata Technologies Limited", school: "SMIT", level: "Student", discipline: "software", elo: 1134, prestige: 34 },
  { id: "example-33", company: "Infosys", school: "Amity", level: "Student", discipline: "software", elo: 1003, prestige: 33 },
  { id: "example-34", company: "Cognizant", school: "SGSITS", level: "New grad", discipline: "electrical", elo: 1019, prestige: 32 },
  { id: "example-35", company: "Pinnacle Labs Pvt. Ltd", school: "VIT", level: "Student", discipline: "software", elo: 1107, prestige: 30 },
  { id: "example-36", company: "Sooru.AI", school: "VIT", level: "New grad", discipline: "software", elo: 1030, prestige: 29 },
  { id: "example-37", company: "PayGlocal", school: "Chitkara", level: "Student", discipline: "software", elo: 921, prestige: 28 },
  { id: "example-38", company: "Astrik", school: "FAST-NUCES", level: "Student", discipline: "software", elo: 992, prestige: 26 },
  { id: "example-39", company: "Flops and Friends", school: "Northeastern", level: "Student", discipline: "software", elo: 1057, prestige: 24 },
  { id: "example-40", company: "VALT Health", school: "Northeastern", level: "Student", discipline: "software", elo: 950, prestige: 22 },
  { id: "example-41", company: "Trailspur Capital Partners", school: "TCU", level: "New grad", discipline: "software", elo: 921, prestige: 20 },
  { id: "example-42", company: "Semgrep", school: "Colby", level: "Student", discipline: "software", elo: 1030, prestige: 19 },
  { id: "example-43", company: "Mobile Klinik", school: "Waterloo", level: "Student", discipline: "computer", elo: 1186, prestige: 18 },
  { id: "example-44", company: "Zaalima Development", school: "IIIT", level: "Student", discipline: "software", elo: 946, prestige: 18 },
  { id: "example-45", company: "Food For Good", school: "Toronto Metropolitan", level: "Student", discipline: "software", elo: 1104, prestige: 17 },
  { id: "example-46", company: null, school: "Cornell", level: "Student", discipline: "software", elo: 1087, prestige: 18 },
  { id: "example-47", company: "McDonald's", school: "McGill", level: "Student", discipline: "software", elo: 1044, prestige: 16 },
  { id: "example-48", company: "TechtoGreen Drone & Robotics Private Limited", school: "VIT-AP", level: "Student", discipline: "software", elo: 933, prestige: 16 },
  { id: "example-49", company: "City of Stockton", school: "Pacific", level: "New grad", discipline: "software", elo: 976, prestige: 16 },
  { id: "example-50", company: "WEDOGOOD", school: "RCOEM", level: "Student", discipline: "software", elo: 1045, prestige: 15 },
  { id: "example-51", company: "Vet Scientia", school: "Sierra College", level: "Student", discipline: "software", elo: 938, prestige: 15 },
  { id: "example-52", company: "Assigninc Solution Pvt. Ltd", school: "Poornima", level: "Student", discipline: "software", elo: 944, prestige: 16 },
  { id: "example-53", company: "Webamboos", school: "Timișoara", level: "Student", discipline: "software", elo: 972, prestige: 15 },
  { id: "example-54", company: "Suyog Electricals Ltd", school: "MS University", level: "Student", discipline: "software", elo: 1002, prestige: 14 },
  { id: "example-55", company: "Appergence OPC", school: "Makati", level: "Student", discipline: "software", elo: 955, prestige: 14 },
  { id: "example-56", company: "FlyRank AI", school: "Rajarambapu", level: "Student", discipline: "software", elo: 966, prestige: 14 },
  { id: "example-57", company: "The Whiskey Library", school: "GTBIT", level: "New grad", discipline: "software", elo: 1029, prestige: 14 },

  { id: "example-58", company: "Ames National Laboratory", school: "Iowa State", level: "Student", discipline: "computer", elo: 1172, prestige: 58 },
  { id: "example-59", company: "Northeast Metropolitan Regional Vocational School", school: "UMass Lowell", level: "New grad", discipline: "software", elo: 1216, prestige: 19 },
  { id: "example-60", company: "Engie Energy Access", school: "Pacific Lutheran", level: "Student", discipline: "software", elo: 1052, prestige: 27 },
  { id: "example-61", company: "LokaLingo Tech AI Startup", school: "San Diego Community College", level: "Student", discipline: "software", elo: 1292, prestige: 16 },
  { id: "example-62", company: "U.S. Department of Homeland Security", school: "Mercy", level: "Student", discipline: "software", elo: 1134, prestige: 49 },
  { id: "example-63", company: "iMerit Technology", school: "LSU New Orleans", level: "New grad", discipline: "software", elo: 1026, prestige: 21 },
  { id: "example-64", company: "YMCA", school: "UNC", level: "Student", discipline: "software", elo: 1088, prestige: 13 },
  { id: "example-65", company: "WorkSource Spokane", school: "Eastern Washington", level: "Student", discipline: "software", elo: 968, prestige: 14 },
  { id: "example-66", company: "Morgan State University Applied AI Lab", school: "Morgan State", level: "Student", discipline: "software", elo: 1264, prestige: 22 },
  { id: "example-67", company: "Amazon", school: "Western Governors", level: "Student", discipline: "software", elo: 924, prestige: 90 },
  { id: "example-68", company: "Adobe", school: "Alabama A&M", level: "Student", discipline: "software", elo: 1108, prestige: 84 },
  { id: "example-69", company: "Mary Mercedes Swim", school: "Michigan", level: "Student", discipline: "software", elo: 1326, prestige: 12 },
  { id: "example-70", company: "Family Dollar", school: "UMass Boston", level: "Student", discipline: "software", elo: 938, prestige: 15 },
  { id: "example-71", company: "Intuitive Machines", school: "UT Austin", level: "Student", discipline: "mechanical", elo: 1310, prestige: 46 },
  { id: "example-72", company: "Blue Origin", school: "Georgia Tech", level: "Student", discipline: "aerospace", elo: 1198, prestige: 76 },
  { id: "example-73", company: "Cambridge Health Alliance", school: "UMass Boston", level: "Student", discipline: "finance", elo: 1224, prestige: 24 },
  { id: "example-74", company: "Exalta Group", school: "Kelley", level: "Student", discipline: "consulting", elo: 1270, prestige: 18 },
  { id: "example-75", company: "Deloitte", school: "Maryland", level: "Student", discipline: "software", elo: 956, prestige: 74 },
  { id: "example-76", company: "Koops Automation Systems", school: "Calvin", level: "Student", discipline: "mechanical", elo: 1252, prestige: 17 },
  { id: "example-77", company: "Fleis & VandenBrink", school: "Calvin", level: "Student", discipline: "civil", elo: 1232, prestige: 25 },
  { id: "example-78", company: "Bank of America", school: "Clemson", level: "Student", discipline: "finance", elo: 996, prestige: 71 },
  { id: "example-79", company: "Deloitte", school: "Clemson", level: "Student", discipline: "finance", elo: 1176, prestige: 73 },
  { id: "example-80", company: "Morgan Stanley", school: "Clemson", level: "Student", discipline: "finance", elo: 948, prestige: 81 },
  { id: "example-81", company: "First National Bank of Bastrop", school: "Texas A&M", level: "Student", discipline: "finance", elo: 1142, prestige: 22 },
  { id: "example-82", company: "TE Connectivity", school: "Penn State", level: "New grad", discipline: "mechanical", elo: 1058, prestige: 48 },
  { id: "example-83", company: "Harbinger Motors", school: "Stanford", level: "Student", discipline: "mechanical", elo: 978, prestige: 36 },
  { id: "example-84", company: "GRU Space", school: "Berkeley", level: "Student", discipline: "mechanical", elo: 1248, prestige: 34 },
  { id: "example-85", company: "Daikin Comfort Technologies", school: "UT Austin", level: "Student", discipline: "mechanical", elo: 1014, prestige: 52 },
  { id: "example-86", company: "Soaring Aerospace", school: "UC Irvine", level: "Student", discipline: "aerospace", elo: 1272, prestige: 22 },
  { id: "example-87", company: "Concepts NREC", school: "Embry-Riddle", level: "Student", discipline: "aerospace", elo: 1005, prestige: 40 },
  { id: "example-88", company: "PCL Construction", school: "Purdue", level: "Student", discipline: "civil", elo: 1064, prestige: 46 },
  { id: "example-89", company: "Halmar International", school: "Tufts", level: "Student", discipline: "civil", elo: 965, prestige: 38 },
  { id: "example-90", company: "Lawrence Berkeley National Laboratory", school: "Berkeley", level: "Student", discipline: "chemical", elo: 1102, prestige: 70 },
  { id: "example-91", company: "International Flavors & Fragrances", school: "UW-Madison", level: "Student", discipline: "chemical", elo: 1038, prestige: 58 },
  { id: "example-92", company: "Siemens Healthineers", school: "Helwan", level: "New grad", discipline: "biomedical", elo: 1127, prestige: 68 },
  { id: "example-93", company: "Sonic Concepts", school: "Georgia Tech", level: "Student", discipline: "biomedical", elo: 986, prestige: 28 },
  { id: "example-94", company: "Westinghouse", school: "Northeastern", level: "Student", discipline: "electrical", elo: 1098, prestige: 64 },
  { id: "example-95", company: "Rocket Lab", school: "UC Riverside", level: "Student", discipline: "electrical", elo: 1062, prestige: 72 },
  { id: "example-96", company: "Cummins Power Generation", school: "Calvin", level: "Student", discipline: "mechanical", elo: 1103, prestige: 56 },
  { id: "example-97", company: "Gentex", school: "Calvin", level: "Student", discipline: "chemical", elo: 1015, prestige: 44 },
  { id: "example-98", company: "Moore & Bruggink", school: "Calvin", level: "Student", discipline: "civil", elo: 1012, prestige: 24 },
  { id: "example-99", company: "Dematic", school: "Calvin", level: "Student", discipline: "electrical", elo: 975, prestige: 42 },
  { id: "example-100", company: "Colliers Engineering and Design", school: "Calvin", level: "Student", discipline: "civil", elo: 1030, prestige: 40 },
  { id: "example-101", company: "Consumers Energy", school: "Calvin", level: "Student", discipline: "electrical", elo: 1009, prestige: 46 },
  { id: "example-102", company: "Texas Instruments", school: "Michigan", level: "Student", discipline: "computer", elo: 1122, prestige: 66 },
  { id: "example-103", company: "Bio-Techne", school: "Michigan", level: "Student", discipline: "biomedical", elo: 1039, prestige: 50 },
  { id: "example-104", company: "Southwire", school: "Michigan", level: "Student", discipline: "chemical", elo: 1045, prestige: 42 },
  { id: "example-105", company: "SGH", school: "Michigan", level: "Student", discipline: "civil", elo: 1004, prestige: 48 },
  { id: "example-106", company: "Apple", school: "Michigan", level: "Student", discipline: "computer", elo: 1175, prestige: 86 },
  { id: "example-107", company: "NASA", school: "Michigan", level: "Student", discipline: "electrical", elo: 1091, prestige: 76 },
  { id: "example-108", company: "Toyota Motor North America", school: "Michigan", level: "Student", discipline: "mechanical", elo: 1103, prestige: 62 },
  { id: "example-109", company: "Tesla", school: "Michigan", level: "Student", discipline: "mechanical", elo: 1071, prestige: 82 },
  { id: "example-110", company: "PwC", school: "LSE", level: "New grad", discipline: "consulting", elo: 1112, prestige: 74 },
  { id: "example-111", company: "Avista Utilities", school: "Gonzaga", level: "Student", discipline: "biomedical", elo: 985, prestige: 36 },
  { id: "example-112", company: "Vistra Corp", school: "Gonzaga", level: "Student", discipline: "mechanical", elo: 1060, prestige: 40 },
  { id: "example-113", company: "Bain & Company", school: "Texas A&M", level: "Student", discipline: "consulting", elo: 1004, prestige: 88 },
  { id: "example-114", company: "McKinsey & Company", school: "Texas A&M", level: "Student", discipline: "consulting", elo: 986, prestige: 90 },
  { id: "example-115", company: "Alvarez and Marsal", school: "Texas A&M", level: "Student", discipline: "consulting", elo: 1057, prestige: 70 },
  { id: "example-116", company: "Aurora Flight Sciences", school: "Illinois", level: "New grad", discipline: "aerospace", elo: 1123, prestige: 64 },
  { id: "example-117", company: "Varda Space Industries", school: "Maryland", level: "Student", discipline: "aerospace", elo: 1048, prestige: 58 },
  { id: "example-118", company: "Boeing", school: "Purdue", level: "Student", discipline: "aerospace", elo: 1141, prestige: 78 },
  { id: "example-119", company: "Boeing", school: "USC", level: "Student", discipline: "aerospace", elo: 1061, prestige: 78 },
  { id: "example-120", company: "Northrop Grumman", school: "Iowa State", level: "New grad", discipline: "aerospace", elo: 1116, prestige: 76 },
  { id: "example-121", company: "Siemens", school: "Purdue", level: "New grad", discipline: "aerospace", elo: 1048, prestige: 62 },
  { id: "example-122", company: "WHOOP", school: "Waterloo", level: "New grad", discipline: "biomedical", elo: 1094, prestige: 54 },
  { id: "example-123", company: "Genentech", school: "Penn", level: "Student", discipline: "biomedical", elo: 1111, prestige: 80 },
  { id: "example-124", company: "Exactech", school: "Florida", level: "New grad", discipline: "biomedical", elo: 1035, prestige: 38 },
  { id: "example-125", company: "Medtronic", school: "UC Irvine", level: "New grad", discipline: "biomedical", elo: 1067, prestige: 74 },
  { id: "example-126", company: "Moon Surgical", school: "Johns Hopkins", level: "New grad", discipline: "biomedical", elo: 1208, prestige: 42 },
  { id: "example-127", company: "Bio-Rad", school: "Michigan", level: "Student", discipline: "biomedical", elo: 1043, prestige: 56 },
  { id: "example-128", company: "ExxonMobil", school: "Illinois", level: "New grad", discipline: "chemical", elo: 1127, prestige: 72 },
  { id: "example-129", company: "Motiva", school: "UT Austin", level: "New grad", discipline: "chemical", elo: 994, prestige: 50 },
  { id: "example-130", company: "Irving", school: "New Brunswick", level: "New grad", discipline: "chemical", elo: 1030, prestige: 40 },
  { id: "example-131", company: "Aavis Pharmaceuticals", school: "Penn State", level: "New grad", discipline: "chemical", elo: 1236, prestige: 26 },
  { id: "example-132", company: "Intel", school: "NC State", level: "Student", discipline: "computer", elo: 1142, prestige: 74 },
  { id: "example-133", company: "Qualcomm", school: "Toronto", level: "Student", discipline: "computer", elo: 1101, prestige: 76 },
  { id: "example-134", company: "Qualcomm", school: "Texas A&M", level: "Student", discipline: "computer", elo: 1126, prestige: 76 },
  { id: "example-135", company: "Cadence", school: "Clemson", level: "Student", discipline: "computer", elo: 1057, prestige: 70 },
  { id: "example-136", company: "Walt Disney Imagineering", school: "UC San Diego", level: "Student", discipline: "electrical", elo: 1132, prestige: 68 },
  { id: "example-137", company: "Figure AI", school: "Memorial", level: "New grad", discipline: "electrical", elo: 1053, prestige: 60 },
  { id: "example-138", company: "Apple", school: "Waterloo", level: "Student", discipline: "electrical", elo: 1160, prestige: 86 },
  { id: "example-139", company: "SpaceX", school: "UNC Charlotte", level: "Student", discipline: "electrical", elo: 1085, prestige: 88 },
  { id: "example-140", company: "Altera", school: "Waterloo", level: "Student", discipline: "electrical", elo: 1073, prestige: 58 },
  { id: "example-141", company: "Emery Sapp & Sons", school: "Missouri", level: "Student", discipline: "civil", elo: 966, prestige: 28 },
  { id: "example-142", company: "Burns & McDonnell", school: "Georgia", level: "New grad", discipline: "civil", elo: 1094, prestige: 54 },
  { id: "example-143", company: "Whiting-Turner", school: "Delaware", level: "New grad", discipline: "civil", elo: 1039, prestige: 50 },
  { id: "example-144", company: "Illinois Department of Transportation", school: "Southern Illinois", level: "New grad", discipline: "civil", elo: 1050, prestige: 44 },
  { id: "example-145", company: "Tesla", school: "WashU", level: "Student", discipline: "mechanical", elo: 1086, prestige: 82 },
  { id: "example-146", company: "Tesla", school: "Purdue", level: "Student", discipline: "mechanical", elo: 1166, prestige: 82 },
  { id: "example-147", company: "SpaceX", school: "Iowa State", level: "New grad", discipline: "mechanical", elo: 1120, prestige: 88 },
  { id: "example-148", company: "SpaceX", school: "Cornell", level: "New grad", discipline: "mechanical", elo: 1165, prestige: 88 },
  { id: "example-149", company: "Tesla", school: "Queen's", level: "New grad", discipline: "mechanical", elo: 1071, prestige: 82 },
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
    school: row.school,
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

export const SAMPLE_FRIENDS: readonly PersonCard[] = EXAMPLE_RESUMES.filter(
  (row) => row.company || row.school,
).map(example);

export function isExamplePerson(id: string): boolean {
  return id.startsWith("example-");
}
