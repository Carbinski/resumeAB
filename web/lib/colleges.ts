/**
 * Hardcoded college ranks for the friends chart.
 * U.S. schools use the 2027 U.S. News Best National Universities rank.
 * International schools and liberal-arts colleges use an equivalent band.
 * A named school that is not in this table still plots, in Other.
 * The chart never asks Jev for a college rank.
 */

export const COLLEGE_MIN = 1;
export const COLLEGE_MAX = 100;
export const COLLEGE_OTHER = 12;

export type CollegeBand = "T5" | "T20" | "T50" | "Top 100" | "Ranked" | "Other";

export interface CollegePlace {
  name: string;
  rank: number | null;
  band: CollegeBand;
  score: number;
}

interface CollegeRow {
  name: string;
  rank: number;
}

const COLLEGE_RANKS: Record<string, CollegeRow> = {
  "massachusetts institute of technology": { name: "Massachusetts Institute of Technology", rank: 1 },
  "princeton university": { name: "Princeton University", rank: 2 },
  "harvard university": { name: "Harvard University", rank: 3 },
  "university of oxford": { name: "University of Oxford", rank: 3 },
  "university of cambridge": { name: "University of Cambridge", rank: 4 },
  "yale university": { name: "Yale University", rank: 4 },
  "california institute of technology": { name: "California Institute of Technology", rank: 5 },
  "stanford university": { name: "Stanford University", rank: 5 },
  "eth zurich": { name: "ETH Zurich", rank: 6 },
  "university of pennsylvania": { name: "University of Pennsylvania", rank: 7 },
  "duke university": { name: "Duke University", rank: 8 },
  "imperial college london": { name: "Imperial College London", rank: 8 },
  "williams college": { name: "Williams College", rank: 8 },
  "johns hopkins university": { name: "Johns Hopkins University", rank: 9 },
  "northwestern university": { name: "Northwestern University", rank: 9 },
  "university of chicago": { name: "University of Chicago", rank: 9 },
  "amherst college": { name: "Amherst College", rank: 10 },
  "epfl": { name: "EPFL", rank: 10 },
  "columbia university": { name: "Columbia University", rank: 12 },
  "dartmouth college": { name: "Dartmouth College", rank: 12 },
  "national university of singapore": { name: "National University of Singapore", rank: 12 },
  "pomona college": { name: "Pomona College", rank: 12 },
  "swarthmore college": { name: "Swarthmore College", rank: 12 },
  "university college london": { name: "University College London", rank: 12 },
  "carnegie mellon university": { name: "Carnegie Mellon University", rank: 14 },
  "cornell university": { name: "Cornell University", rank: 14 },
  "harvey mudd college": { name: "Harvey Mudd College", rank: 14 },
  "nanyang technological university": { name: "Nanyang Technological University", rank: 14 },
  "university of hong kong": { name: "University of Hong Kong", rank: 14 },
  "wellesley college": { name: "Wellesley College", rank: 14 },
  "bowdoin college": { name: "Bowdoin College", rank: 16 },
  "brown university": { name: "Brown University", rank: 16 },
  "claremont mckenna college": { name: "Claremont McKenna College", rank: 16 },
  "iit bombay": { name: "IIT Bombay", rank: 16 },
  "rice university": { name: "Rice University", rank: 16 },
  "university of edinburgh": { name: "University of Edinburgh", rank: 16 },
  "university of toronto": { name: "University of Toronto", rank: 16 },
  "vanderbilt university": { name: "Vanderbilt University", rank: 16 },
  "washington university in st louis": { name: "Washington University in St. Louis", rank: 16 },
  "iit delhi": { name: "IIT Delhi", rank: 18 },
  "iit madras": { name: "IIT Madras", rank: 18 },
  "mcgill university": { name: "McGill University", rank: 18 },
  "middlebury college": { name: "Middlebury College", rank: 18 },
  "university of waterloo": { name: "University of Waterloo", rank: 18 },
  "carleton college": { name: "Carleton College", rank: 20 },
  "university of california berkeley": { name: "University of California, Berkeley", rank: 20 },
  "university of california los angeles": { name: "University of California, Los Angeles", rank: 20 },
  "university of notre dame": { name: "University of Notre Dame", rank: 20 },
  "iit kanpur": { name: "IIT Kanpur", rank: 22 },
  "iit kharagpur": { name: "IIT Kharagpur", rank: 22 },
  "university of british columbia": { name: "University of British Columbia", rank: 22 },
  "emory university": { name: "Emory University", rank: 23 },
  "georgetown university": { name: "Georgetown University", rank: 23 },
  "university of michigan ann arbor": { name: "University of Michigan Ann Arbor", rank: 25 },
  "university of virginia": { name: "University of Virginia", rank: 26 },
  "university of north carolina chapel hill": { name: "University of North Carolina Chapel Hill", rank: 27 },
  "university of southern california": { name: "University of Southern California", rank: 27 },
  "colby college": { name: "Colby College", rank: 28 },
  "iit hyderabad": { name: "IIT Hyderabad", rank: 28 },
  "georgia institute of technology": { name: "Georgia Institute of Technology", rank: 29 },
  "university of california san diego": { name: "University of California San Diego", rank: 29 },
  "boston college": { name: "Boston College", rank: 31 },
  "new york university": { name: "New York University", rank: 31 },
  "tufts university": { name: "Tufts University", rank: 31 },
  "iiit hyderabad": { name: "IIIT Hyderabad", rank: 32 },
  "boston university": { name: "Boston University", rank: 34 },
  "university of california davis": { name: "University of California, Davis", rank: 34 },
  "university of california irvine": { name: "University of California, Irvine", rank: 34 },
  "university of florida": { name: "University of Florida", rank: 34 },
  "university of illinois urbana champaign": { name: "University of Illinois Urbana-Champaign", rank: 34 },
  "university of texas austin": { name: "The University of Texas Austin", rank: 34 },
  "university of wisconsin madison": { name: "University of Wisconsin Madison", rank: 34 },
  "wake forest university": { name: "Wake Forest University", rank: 34 },
  "bits pilani": { name: "BITS Pilani", rank: 40 },
  "northeastern university": { name: "Northeastern University", rank: 42 },
  "villanova university": { name: "Villanova University", rank: 42 },
  "case western reserve university": { name: "Case Western Reserve University", rank: 44 },
  "lehigh university": { name: "Lehigh University", rank: 44 },
  "ohio state university": { name: "The Ohio State University", rank: 44 },
  "rutgers university new brunswick": { name: "Rutgers University New Brunswick", rank: 44 },
  "university of california santa barbara": { name: "University of California, Santa Barbara", rank: 44 },
  "university of maryland college park": { name: "University of Maryland, College Park", rank: 49 },
  "university of rochester": { name: "University of Rochester", rank: 49 },
  "university of washington": { name: "University of Washington", rank: 49 },
  "university of georgia": { name: "University of Georgia", rank: 52 },
  "virginia tech": { name: "Virginia Tech", rank: 52 },
  "william and mary": { name: "William & Mary", rank: 52 },
  "pennsylvania state university university park": { name: "The Pennsylvania State University University Park", rank: 55 },
  "purdue university main campus": { name: "Purdue University Main Campus", rank: 55 },
  "santa clara university": { name: "Santa Clara University", rank: 55 },
  "university of miami": { name: "University of Miami", rank: 55 },
  "brandeis university": { name: "Brandeis University", rank: 59 },
  "florida state university": { name: "Florida State University", rank: 59 },
  "george washington university": { name: "George Washington University", rank: 59 },
  "stevens institute of technology": { name: "Stevens Institute of Technology", rank: 59 },
  "stony brook university suny": { name: "Stony Brook University SUNY", rank: 59 },
  "texas a and m university": { name: "Texas A&M University", rank: 59 },
  "tulane university of louisiana": { name: "Tulane University of Louisiana", rank: 59 },
  "university of massachusetts amherst": { name: "University of Massachusetts Amherst", rank: 59 },
  "university of minnesota twin cities": { name: "University of Minnesota Twin Cities", rank: 59 },
  "university of pittsburgh": { name: "University of Pittsburgh", rank: 59 },
  "michigan state university": { name: "Michigan State University", rank: 69 },
  "rensselaer polytechnic institute": { name: "Rensselaer Polytechnic Institute", rank: 69 },
  "university of california merced": { name: "University of California, Merced", rank: 69 },
  "syracuse university": { name: "Syracuse University", rank: 72 },
  "binghamton university suny": { name: "Binghamton University SUNY", rank: 73 },
  "howard university": { name: "Howard University", rank: 73 },
  "indiana university bloomington": { name: "Indiana University Bloomington", rank: 73 },
  "north carolina state university": { name: "North Carolina State University", rank: 73 },
  "rutgers university newark": { name: "Rutgers University Newark", rank: 73 },
  "university of connecticut": { name: "University of Connecticut", rank: 73 },
  "worcester polytechnic institute": { name: "Worcester Polytechnic Institute", rank: 73 },
  "clemson university": { name: "Clemson University", rank: 80 },
  "colorado school of mines": { name: "Colorado School of Mines", rank: 80 },
  "drexel university": { name: "Drexel University", rank: 80 },
  "pepperdine university": { name: "Pepperdine University", rank: 80 },
  "toronto metropolitan university": { name: "Toronto Metropolitan University", rank: 80 },
  "university of california riverside": { name: "University of California, Riverside", rank: 80 },
  "fordham university": { name: "Fordham University", rank: 85 },
  "new jersey institute of technology": { name: "New Jersey Institute of Technology", rank: 85 },
  "southern methodist university": { name: "Southern Methodist University", rank: 85 },
  "university at buffalo suny": { name: "University at Buffalo SUNY", rank: 85 },
  "university of delaware": { name: "University of Delaware", rank: 85 },
  "baylor university": { name: "Baylor University", rank: 90 },
  "calvin university": { name: "Calvin University", rank: 90 },
  "gonzaga university": { name: "Gonzaga University", rank: 90 },
  "marquette university": { name: "Marquette University", rank: 90 },
  "texas christian university": { name: "Texas Christian University", rank: 90 },
  "yeshiva university": { name: "Yeshiva University", rank: 90 },
  "american university": { name: "American University", rank: 95 },
  "rochester institute of technology": { name: "Rochester Institute of Technology", rank: 95 },
  "rutgers university camden": { name: "Rutgers University Camden", rank: 95 },
  "university of illinois chicago": { name: "University of Illinois Chicago", rank: 95 },
  "university of missouri": { name: "University of Missouri", rank: 95 },
  "auburn university": { name: "Auburn University", rank: 100 },
  "chapman university": { name: "Chapman University", rank: 100 },
  "creighton university": { name: "Creighton University", rank: 100 },
  "elon university": { name: "Elon University", rank: 100 },
  "florida international university": { name: "Florida International University", rank: 100 },
  "saint louis university": { name: "Saint Louis University", rank: 100 },
  "university of iowa": { name: "University of Iowa", rank: 100 },
  "university of san diego": { name: "University of San Diego", rank: 100 },
  "university of south florida": { name: "University of South Florida", rank: 100 },
  "fairfield university": { name: "Fairfield University", rank: 109 },
  "loyola marymount university": { name: "Loyola Marymount University", rank: 109 },
  "temple university": { name: "Temple University", rank: 109 },
  "university of california santa cruz": { name: "University of California, Santa Cruz", rank: 109 },
  "university of colorado boulder": { name: "University of Colorado Boulder", rank: 109 },
  "university of new hampshire": { name: "University of New Hampshire", rank: 109 },
  "university of tennessee knoxville": { name: "University of Tennessee Knoxville", rank: 109 },
  "brigham young university": { name: "Brigham Young University", rank: 116 },
  "iowa state university of science and technology": { name: "Iowa State University of Science and Technology", rank: 116 },
  "university of oklahoma": { name: "The University of Oklahoma", rank: 116 },
  "university of oregon": { name: "University of Oregon", rank: 116 },
  "university of san francisco": { name: "University of San Francisco", rank: 116 },
  "vit": { name: "VIT", rank: 120 },
  "vit vellore": { name: "VIT Vellore", rank: 120 },
  "arizona state university": { name: "Arizona State University", rank: 121 },
  "george mason university": { name: "George Mason University", rank: 121 },
  "illinois institute of technology": { name: "Illinois Institute of Technology", rank: 121 },
  "loyola university chicago": { name: "Loyola University Chicago", rank: 121 },
  "university at albany suny": { name: "University at Albany SUNY", rank: 121 },
  "university of arizona": { name: "University of Arizona", rank: 121 },
  "university of central florida": { name: "University of Central Florida", rank: 121 },
  "university of dayton": { name: "University of Dayton", rank: 121 },
  "university of denver": { name: "University of Denver", rank: 121 },
  "university of south carolina": { name: "University of South Carolina", rank: 121 },
  "university of texas dallas": { name: "The University of Texas Dallas", rank: 121 },
  "university of the pacific": { name: "University of the Pacific", rank: 121 },
  "clark university": { name: "Clark University", rank: 133 },
  "miami university oxford": { name: "Miami University Oxford", rank: 133 },
  "thomas jefferson university": { name: "Thomas Jefferson University", rank: 133 },
  "university of vermont": { name: "University of Vermont", rank: 133 },
  "california state university long beach": { name: "California State University, Long Beach", rank: 137 },
  "clarkson university": { name: "Clarkson University", rank: 137 },
  "james madison university": { name: "James Madison University", rank: 137 },
  "saint josephs university": { name: "Saint Joseph's University", rank: 137 },
  "san diego state university": { name: "San Diego State University", rank: 137 },
  "san jose state university": { name: "San Jose State University", rank: 137 },
  "st johns university": { name: "St. John's University", rank: 137 },
  "university of alabama at birmingham": { name: "University of Alabama at Birmingham", rank: 137 },
  "university of houston": { name: "University of Houston", rank: 137 },
  "university of maryland baltimore county": { name: "University of Maryland Baltimore County", rank: 137 },
  "university of scranton": { name: "University of Scranton", rank: 137 },
  "california state university los angeles": { name: "California State University Los Angeles", rank: 148 },
  "catholic university of america": { name: "The Catholic University of America", rank: 148 },
  "mercer university": { name: "Mercer University", rank: 148 },
  "university of kansas": { name: "University of Kansas", rank: 148 },
  "university of kentucky": { name: "University of Kentucky", rank: 148 },
  "university of massachusetts lowell": { name: "University of Massachusetts Lowell", rank: 148 },
  "university of rhode island": { name: "University of Rhode Island", rank: 148 },
  "university of tulsa": { name: "University of Tulsa", rank: 148 },
  "university of massachusetts boston": { name: "University of Massachusetts Boston", rank: 202 },
  "morgan state university": { name: "Morgan State University", rank: 317 },
  "mercy university": { name: "Mercy University", rank: 332 },
  "eastern washington university": { name: "Eastern Washington University", rank: 365 },
};


/** Short names people type, mapped onto a key in COLLEGE_RANKS. */
export const COLLEGE_ALIASES = [
  { from: "berkeley", to: "university of california berkeley" },
  { from: "bits", to: "bits pilani" },
  { from: "bits pilani hyderabad", to: "bits pilani" },
  { from: "boston u", to: "boston university" },
  { from: "bu", to: "boston university" },
  { from: "cal", to: "university of california berkeley" },
  { from: "caltech", to: "california institute of technology" },
  { from: "cambridge", to: "university of cambridge" },
  { from: "cmu", to: "carnegie mellon university" },
  { from: "columbia", to: "columbia university" },
  { from: "cornell", to: "cornell university" },
  { from: "dartmouth", to: "dartmouth college" },
  { from: "edinburgh", to: "university of edinburgh" },
  { from: "gatech", to: "georgia institute of technology" },
  { from: "georgia tech", to: "georgia institute of technology" },
  { from: "gt", to: "georgia institute of technology" },
  { from: "harvard", to: "harvard university" },
  { from: "iit", to: "iit madras" },
  { from: "iit madras", to: "iit madras" },
  { from: "iiit", to: "iiit hyderabad" },
  { from: "indiana", to: "indiana university bloomington" },
  { from: "indiana university", to: "indiana university bloomington" },
  { from: "kelley", to: "indiana university bloomington" },
  { from: "maryland", to: "university of maryland college park" },
  { from: "mcgill", to: "mcgill university" },
  { from: "michigan", to: "university of michigan ann arbor" },
  { from: "mit", to: "massachusetts institute of technology" },
  { from: "nc state", to: "north carolina state university" },
  { from: "northeastern", to: "northeastern university" },
  { from: "northwestern", to: "northwestern university" },
  { from: "notre dame", to: "university of notre dame" },
  { from: "nyu", to: "new york university" },
  { from: "osu", to: "ohio state university" },
  { from: "oxford", to: "university of oxford" },
  { from: "penn", to: "university of pennsylvania" },
  { from: "penn state", to: "pennsylvania state university university park" },
  { from: "princeton", to: "princeton university" },
  { from: "purdue", to: "purdue university main campus" },
  { from: "rutgers", to: "rutgers university new brunswick" },
  { from: "stanford", to: "stanford university" },
  { from: "stony brook", to: "stony brook university suny" },
  { from: "tamu", to: "texas a and m university" },
  { from: "texas a m", to: "texas a and m university" },
  { from: "texas am", to: "texas a and m university" },
  { from: "toronto metropolitan", to: "toronto metropolitan university" },
  { from: "tcu", to: "texas christian university" },
  { from: "uc berkeley", to: "university of california berkeley" },
  { from: "uc davis", to: "university of california davis" },
  { from: "uc irvine", to: "university of california irvine" },
  { from: "uc san diego", to: "university of california san diego" },
  { from: "uc santa barbara", to: "university of california santa barbara" },
  { from: "uci", to: "university of california irvine" },
  { from: "ucla", to: "university of california los angeles" },
  { from: "ucsb", to: "university of california santa barbara" },
  { from: "ucsd", to: "university of california san diego" },
  { from: "uiuc", to: "university of illinois urbana champaign" },
  { from: "umass amherst", to: "university of massachusetts amherst" },
  { from: "umass boston", to: "university of massachusetts boston" },
  { from: "umass lowell", to: "university of massachusetts lowell" },
  { from: "umd", to: "university of maryland college park" },
  { from: "umich", to: "university of michigan ann arbor" },
  { from: "unc", to: "university of north carolina chapel hill" },
  { from: "unc chapel hill", to: "university of north carolina chapel hill" },
  { from: "university of michigan", to: "university of michigan ann arbor" },
  { from: "university of texas austin", to: "university of texas austin" },
  { from: "university of washington", to: "university of washington" },
  { from: "usc", to: "university of southern california" },
  { from: "ut austin", to: "university of texas austin" },
  { from: "uva", to: "university of virginia" },
  { from: "uw", to: "university of washington" },
  { from: "uw madison", to: "university of wisconsin madison" },
  { from: "virginia", to: "university of virginia" },
  { from: "washington", to: "university of washington" },
  { from: "washu", to: "washington university in st louis" },
  { from: "waterloo", to: "university of waterloo" },
  { from: "wisconsin", to: "university of wisconsin madison" },
  { from: "yale", to: "yale university" },
  { from: "florida", to: "university of florida" },
  { from: "south florida", to: "university of south florida" },
  { from: "usf", to: "university of south florida" },
  { from: "njit", to: "new jersey institute of technology" },
  { from: "georgia", to: "university of georgia" },
  { from: "illinois", to: "university of illinois urbana champaign" },
  { from: "texas", to: "university of texas austin" },
  { from: "ohio state", to: "ohio state university" },
  { from: "penn state university", to: "pennsylvania state university university park" },
  { from: "virginia tech", to: "virginia tech" },
  { from: "vt", to: "virginia tech" },
  { from: "college of william and mary", to: "william and mary" },
  { from: "william mary", to: "william and mary" },
  { from: "university of texas at austin", to: "university of texas austin" },
  { from: "university of north carolina at chapel hill", to: "university of north carolina chapel hill" },
  { from: "jhu", to: "johns hopkins university" },
  { from: "hopkins", to: "johns hopkins university" },
  { from: "upenn", to: "university of pennsylvania" },
  { from: "uchicago", to: "university of chicago" },
  { from: "chicago", to: "university of chicago" },
  { from: "brown", to: "brown university" },
  { from: "rice", to: "rice university" },
  { from: "vanderbilt", to: "vanderbilt university" },
  { from: "emory", to: "emory university" },
  { from: "georgetown", to: "georgetown university" },
  { from: "duke", to: "duke university" },
  { from: "tufts", to: "tufts university" },
  { from: "northeastern university", to: "northeastern university" },
  { from: "clemson", to: "clemson university" },
  { from: "chapman", to: "chapman university" },
  { from: "iowa state", to: "iowa state university of science and technology" },
  { from: "san jose state", to: "san jose state university" },
  { from: "umass", to: "university of massachusetts amherst" },
  { from: "pacific", to: "university of the pacific" },
  { from: "morgan state", to: "morgan state university" },
  { from: "eastern washington", to: "eastern washington university" },
  { from: "mercy", to: "mercy university" },
  { from: "colby", to: "colby college" },
  { from: "calvin", to: "calvin university" },
  { from: "toronto", to: "university of toronto" },
  { from: "ubc", to: "university of british columbia" },
  { from: "nus", to: "national university of singapore" },
  { from: "eth", to: "eth zurich" },
  { from: "imperial", to: "imperial college london" },
  { from: "ucl", to: "university college london" },
  { from: "bits pilani goa", to: "bits pilani" },
  { from: "indian institute of technology madras", to: "iit madras" },
  { from: "indian institute of technology bombay", to: "iit bombay" },
  { from: "indian institute of technology delhi", to: "iit delhi" },
  { from: "indian institute of technology kanpur", to: "iit kanpur" },
  { from: "indian institute of technology kharagpur", to: "iit kharagpur" },
  { from: "vellore institute of technology", to: "vit vellore" },
  { from: "vit ap", to: "vit" },
] as const;

const ALIASES = new Map<string, string>(COLLEGE_ALIASES.map((alias) => [alias.from, alias.to]));

/** Lowercase, drop punctuation, and fold a leading "the". */
export function normalizeSchool(value: string): string {
  const stripped = value
    .trim()
    .normalize("NFKD")
    .replace(/\p{M}+/gu, "")
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/['’`]/g, "");
  const words = stripped
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (words[0] === "the") words.shift();
  return words.join(" ");
}

function canonicalSchool(value: string): string {
  const key = normalizeSchool(value);
  const aliased = ALIASES.get(key) ?? key;
  if (aliased in COLLEGE_RANKS) return aliased;
  const withoutAt = aliased.replace(/\bat\b/g, " ").replace(/\s+/g, " ").trim();
  return ALIASES.get(withoutAt) ?? withoutAt;
}

export function collegeBand(rank: number | null): CollegeBand {
  if (rank == null) return "Other";
  if (rank <= 5) return "T5";
  if (rank <= 20) return "T20";
  if (rank <= 50) return "T50";
  if (rank <= 100) return "Top 100";
  return "Ranked";
}

/** Rank 1 sits at 100. Other sits at 12, below every ranked school. */
export function collegeAxisScore(rank: number | null): number {
  if (rank == null || rank < 1) return COLLEGE_OTHER;
  const capped = Math.min(rank, 200);
  return Math.round(100 - ((capped - 1) / 199) * 80);
}

/** Left-axis ticks for the college chart. Labels are ranks, not the inverted score. */
export const COLLEGE_AXIS_TICKS: readonly { score: number; label: string }[] = [
  { score: collegeAxisScore(1), label: "1" },
  { score: collegeAxisScore(20), label: "20" },
  { score: collegeAxisScore(50), label: "50" },
  { score: collegeAxisScore(100), label: "100" },
  { score: COLLEGE_OTHER, label: "Other" },
];

/** Hardcoded place for this school. A blank name stays off the axis. */
export function collegeRanking(school: string | null | undefined): CollegePlace | null {
  const raw = (school ?? "").trim();
  if (!raw) return null;
  const row = COLLEGE_RANKS[canonicalSchool(raw)];
  if (!row) {
    return { name: raw, rank: null, band: "Other", score: COLLEGE_OTHER };
  }
  return {
    name: row.name,
    rank: row.rank,
    band: collegeBand(row.rank),
    score: collegeAxisScore(row.rank),
  };
}

export function collegeTickLabel(score: number): string {
  if (score >= collegeAxisScore(5)) return "T5";
  if (score >= collegeAxisScore(20)) return "T20";
  if (score >= collegeAxisScore(50)) return "T50";
  if (score >= collegeAxisScore(100)) return "Top 100";
  if (score > COLLEGE_OTHER) return "Ranked";
  return "Other";
}
