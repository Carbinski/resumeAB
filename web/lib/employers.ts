/**
 * Ten employer rows, highest recognition first.
 * A short list of names plus aliases. Any other non-empty name shares
 * "Not on the list". A blank company shares "No company".
 */

export const EMPLOYER_BANDS = [
  { id: "household", label: "Household name" },
  { id: "defining", label: "Field defining" },
  { id: "major", label: "Major employer" },
  { id: "national", label: "National name" },
  { id: "established", label: "Established" },
  { id: "recognized", label: "Recognized" },
  { id: "known", label: "Known in the field" },
  { id: "specialized", label: "Specialized" },
  { id: "unlisted", label: "Not on the list" },
  { id: "none", label: "No company" },
] as const;

export type EmployerBandId = (typeof EMPLOYER_BANDS)[number]["id"];

export interface EmployerBand {
  id: EmployerBandId;
  label: string;
}

export const EMPLOYER_HOUSEHOLD = [
  "airbnb",
  "amazon",
  "apple",
  "coca cola",
  "disney",
  "google",
  "mcdonalds",
  "meta",
  "microsoft",
  "netflix",
  "nike",
  "nvidia",
  "samsung",
  "sony",
  "spotify",
  "tesla",
  "toyota",
  "uber",
  "walmart",
] as const;

export const EMPLOYER_DEFINING = [
  "anthropic",
  "asml",
  "citadel",
  "deepmind",
  "jane street",
  "nasa",
  "openai",
  "palantir",
  "spacex",
  "stripe",
  "tsmc",
  "two sigma",
  "xai",
] as const;

export const EMPLOYER_MAJOR = [
  "accenture",
  "adobe",
  "abbott",
  "aecom",
  "airbus",
  "amd",
  "bain",
  "bank of america",
  "bcg",
  "bechtel",
  "blackrock",
  "bloomberg",
  "boeing",
  "broadcom",
  "capital one",
  "caterpillar",
  "chevron",
  "cisco",
  "deloitte",
  "exxonmobil",
  "ey",
  "ford",
  "general dynamics",
  "general electric",
  "general motors",
  "goldman sachs",
  "honeywell",
  "ibm",
  "intel",
  "jacobs",
  "john deere",
  "johnson and johnson",
  "jpmorgan",
  "kpmg",
  "lockheed martin",
  "mckinsey",
  "medtronic",
  "merck",
  "morgan stanley",
  "northrop grumman",
  "oracle",
  "pfizer",
  "pwc",
  "qualcomm",
  "rtx",
  "salesforce",
  "shell",
  "siemens",
  "texas instruments",
  "thermo fisher",
  "unitedhealth",
] as const;

export const EMPLOYER_NATIONAL = [
  "american airlines",
  "applied materials",
  "at and t",
  "autodesk",
  "bae systems",
  "blue origin",
  "booz allen",
  "cadence",
  "citigroup",
  "comcast",
  "costco",
  "delta air lines",
  "fedex",
  "ge aerospace",
  "intuit",
  "l3harris",
  "leidos",
  "linkedin",
  "mastercard",
  "mayo clinic",
  "micron",
  "paypal",
  "servicenow",
  "shopify",
  "snap",
  "synopsys",
  "t mobile",
  "target",
  "twitter",
  "united airlines",
  "ups",
  "verizon",
  "visa",
  "wells fargo",
  "workday",
] as const;

export const EMPLOYER_ESTABLISHED = [
  "3m",
  "abb",
  "basf",
  "bayer",
  "bmw",
  "bosch",
  "capgemini",
  "carrier",
  "cognizant",
  "continental",
  "dell",
  "denso",
  "dow",
  "dupont",
  "eaton",
  "emerson",
  "fluor",
  "hewlett packard",
  "hewlett packard enterprise",
  "hitachi",
  "honda",
  "hyundai",
  "illinois tool works",
  "infosys",
  "kbr",
  "kiewit",
  "lenovo",
  "linde",
  "magna",
  "parker hannifin",
  "philips",
  "procter and gamble",
  "rockwell automation",
  "schneider electric",
  "sk hynix",
  "tata consultancy services",
  "unilever",
  "volkswagen",
  "volvo",
  "whirlpool",
  "wipro",
] as const;

export const EMPLOYER_RECOGNIZED = [
  "anduril",
  "ansys",
  "atlassian",
  "block",
  "boston dynamics",
  "cloudflare",
  "coinbase",
  "crowdstrike",
  "databricks",
  "datadog",
  "de shaw",
  "discord",
  "dropbox",
  "epic games",
  "epic systems",
  "figma",
  "gitlab",
  "huggingface",
  "hudson river trading",
  "illumina",
  "jet propulsion laboratory",
  "mathworks",
  "mitre",
  "mongodb",
  "notion",
  "okta",
  "optiver",
  "palo alto networks",
  "roblox",
  "rocket lab",
  "robinhood",
  "scale ai",
  "snowflake",
  "twilio",
  "waymo",
] as const;

export const EMPLOYER_KNOWN = [
  "benchling",
  "boston scientific",
  "burns and mcdonnell",
  "cohere",
  "draper",
  "duolingo",
  "doordash",
  "esri",
  "formlabs",
  "garmin",
  "gensler",
  "intuitive surgical",
  "keysight",
  "lawrence livermore",
  "los alamos",
  "lyft",
  "national instruments",
  "perplexity",
  "procore",
  "relativity space",
  "rippling",
  "sandia national laboratories",
  "sentry",
  "shield ai",
  "stryker",
  "vercel",
] as const;

export const EMPLOYER_SPECIALIZED = [
  "allen institute",
  "argonne national laboratory",
  "bentley systems",
  "broad institute",
  "cern",
  "fermilab",
  "firefly aerospace",
  "fraunhofer",
  "ginkgo bioworks",
  "hadrian",
  "joby aviation",
  "johns hopkins applied physics laboratory",
  "lincoln laboratory",
  "modal",
  "oak ridge national laboratory",
  "replit",
  "sierra space",
  "southwest research institute",
  "tempus",
  "weights and biases",
  "zipline",
] as const;

/** Normalized spelling -> canonical name already in a band list. */
export const EMPLOYER_ALIASES = [
  { from: "alphabet", to: "google" },
  { from: "amazon com", to: "amazon" },
  { from: "amazon web services", to: "amazon" },
  { from: "argonne", to: "argonne national laboratory" },
  { from: "at t", to: "at and t" },
  { from: "att", to: "at and t" },
  { from: "aws", to: "amazon" },
  { from: "bae", to: "bae systems" },
  { from: "bofa", to: "bank of america" },
  { from: "boston consulting group", to: "bcg" },
  { from: "collins aerospace", to: "rtx" },
  { from: "deep mind", to: "deepmind" },
  { from: "deloitte touche", to: "deloitte" },
  { from: "delta", to: "delta air lines" },
  { from: "ernst and young", to: "ey" },
  { from: "exxon mobil", to: "exxonmobil" },
  { from: "facebook", to: "meta" },
  { from: "ge", to: "general electric" },
  { from: "gm", to: "general motors" },
  { from: "goldman", to: "goldman sachs" },
  { from: "goldman sachs group", to: "goldman sachs" },
  { from: "google deepmind", to: "deepmind" },
  { from: "hp", to: "hewlett packard" },
  { from: "hpe", to: "hewlett packard enterprise" },
  { from: "instagram", to: "meta" },
  { from: "j and j", to: "johnson and johnson" },
  { from: "johnson johnson", to: "johnson and johnson" },
  { from: "j p morgan", to: "jpmorgan" },
  { from: "j p morgan chase", to: "jpmorgan" },
  { from: "jhu apl", to: "johns hopkins applied physics laboratory" },
  { from: "johns hopkins apl", to: "johns hopkins applied physics laboratory" },
  { from: "jp morgan", to: "jpmorgan" },
  { from: "jp morgan chase", to: "jpmorgan" },
  { from: "jpl", to: "jet propulsion laboratory" },
  { from: "jpmorgan chase", to: "jpmorgan" },
  { from: "l3 harris", to: "l3harris" },
  { from: "lanl", to: "los alamos" },
  { from: "lincoln lab", to: "lincoln laboratory" },
  { from: "livermore", to: "lawrence livermore" },
  { from: "llnl", to: "lawrence livermore" },
  { from: "lockheed", to: "lockheed martin" },
  { from: "meta platforms", to: "meta" },
  { from: "mit lincoln laboratory", to: "lincoln laboratory" },
  { from: "nasa jpl", to: "jet propulsion laboratory" },
  { from: "northrop", to: "northrop grumman" },
  { from: "oak ridge", to: "oak ridge national laboratory" },
  { from: "open ai", to: "openai" },
  { from: "p and g", to: "procter and gamble" },
  { from: "ornl", to: "oak ridge national laboratory" },
  { from: "pratt and whitney", to: "rtx" },
  { from: "pricewaterhouse coopers", to: "pwc" },
  { from: "pricewaterhousecoopers", to: "pwc" },
  { from: "raytheon", to: "rtx" },
  { from: "raytheon technologies", to: "rtx" },
  { from: "sandia", to: "sandia national laboratories" },
  { from: "space x", to: "spacex" },
  { from: "square", to: "block" },
  { from: "swri", to: "southwest research institute" },
  { from: "thermo fisher scientific", to: "thermo fisher" },
  { from: "ti", to: "texas instruments" },
  { from: "united health", to: "unitedhealth" },
  { from: "unitedhealth group", to: "unitedhealth" },
  { from: "whatsapp", to: "meta" },
] as const;

const LEGAL_SUFFIXES = new Set([
  "ag",
  "bv",
  "co",
  "company",
  "corp",
  "corporation",
  "gmbh",
  "inc",
  "incorporated",
  "limited",
  "llc",
  "llp",
  "lp",
  "ltd",
  "nv",
  "pc",
  "plc",
  "pllc",
  "sa",
]);

const BAND_BY_ID = Object.fromEntries(
  EMPLOYER_BANDS.map((band) => [band.id, band]),
) as Record<EmployerBandId, EmployerBand>;

const NAMES: ReadonlyArray<readonly [EmployerBandId, readonly string[]]> = [
  ["household", EMPLOYER_HOUSEHOLD],
  ["defining", EMPLOYER_DEFINING],
  ["major", EMPLOYER_MAJOR],
  ["national", EMPLOYER_NATIONAL],
  ["established", EMPLOYER_ESTABLISHED],
  ["recognized", EMPLOYER_RECOGNIZED],
  ["known", EMPLOYER_KNOWN],
  ["specialized", EMPLOYER_SPECIALIZED],
];

const BY_NAME = new Map<string, EmployerBandId>();
for (const [band, names] of NAMES) {
  for (const name of names) BY_NAME.set(name, band);
}

const ALIASES = new Map<string, string>(
  EMPLOYER_ALIASES.map((alias) => [alias.from, alias.to]),
);

/** Lowercase, drop punctuation and a trailing legal suffix. */
export function normalizeEmployer(value: string): string {
  const lowered = value
    .trim()
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/['’`]/g, "");
  const words = lowered
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  while (words[0] === "the") words.shift();
  stripLegalTail(words);
  return words.join(" ");
}

function stripLegalTail(words: string[]): void {
  for (;;) {
    if (
      words.length > 2 &&
      words[words.length - 2] === "and" &&
      (words[words.length - 1] === "co" || words[words.length - 1] === "company")
    ) {
      words.pop();
      words.pop();
      continue;
    }
    if (words.length > 1) {
      let start = words.length;
      while (start > 1 && words[start - 1].length === 1 && words.length - start < 6) {
        start -= 1;
      }
      const glued = words.slice(start).join("");
      if (glued.length > 1 && LEGAL_SUFFIXES.has(glued)) {
        words.splice(start);
        continue;
      }
    }
    const last = words[words.length - 1];
    if (words.length > 1 && last && LEGAL_SUFFIXES.has(last)) {
      words.pop();
      continue;
    }
    return;
  }
}

export function employerBand(company: string | null | undefined): EmployerBand {
  const key = normalizeEmployer(company ?? "");
  if (!key) return BAND_BY_ID.none;
  const canonical = ALIASES.get(key) ?? key;
  const id = BY_NAME.get(canonical) ?? "unlisted";
  return BAND_BY_ID[id];
}

export function employerBandIndex(id: EmployerBandId): number {
  return EMPLOYER_BANDS.findIndex((band) => band.id === id);
}
