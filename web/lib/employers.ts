/**
 * Ten employer rows, strongest signal for that major first.
 * Each row is one step below the one above. The default list is how selective
 * an early-career role is, not how famous the name is. A major override moves
 * a company when that field would rank it differently. Any other non-empty
 * name shares "Not ranked". A blank company shares "No company".
 */

export const EMPLOYER_BANDS = [
  { id: "defines", label: "Defines the field" },
  { id: "extreme", label: "Extremely selective" },
  { id: "high", label: "Highly selective" },
  { id: "selective", label: "Selective" },
  { id: "competitive", label: "Competitive" },
  { id: "established", label: "Established" },
  { id: "known", label: "Known employer" },
  { id: "broad", label: "Broader employer" },
  { id: "unlisted", label: "Not ranked" },
  { id: "none", label: "No company" },
] as const;

export type EmployerBandId = (typeof EMPLOYER_BANDS)[number]["id"];

export interface EmployerBand {
  id: EmployerBandId;
  label: string;
}

/** Default row when no major override applies. "Defines the field" is only an override. */
export const EMPLOYER_EXTREME = [
  "anthropic",
  "asml",
  "citadel",
  "de shaw",
  "deepmind",
  "hudson river trading",
  "jane street",
  "nvidia",
  "openai",
  "optiver",
  "spacex",
  "tsmc",
  "two sigma",
  "xai",
] as const;

export const EMPLOYER_HIGH = [
  "apple",
  "bain",
  "bcg",
  "blackrock",
  "databricks",
  "goldman sachs",
  "google",
  "jpmorgan",
  "lockheed martin",
  "mckinsey",
  "meta",
  "microsoft",
  "morgan stanley",
  "nasa",
  "northrop grumman",
  "palantir",
  "stripe",
  "tesla",
] as const;

export const EMPLOYER_SELECTIVE = [
  "abbott",
  "accenture",
  "adobe",
  "airbus",
  "amazon",
  "amd",
  "anduril",
  "bloomberg",
  "blue origin",
  "boeing",
  "broadcom",
  "capital one",
  "cisco",
  "deloitte",
  "epic systems",
  "ge aerospace",
  "general dynamics",
  "ibm",
  "illumina",
  "intel",
  "johnson and johnson",
  "medtronic",
  "merck",
  "oracle",
  "pfizer",
  "qualcomm",
  "rtx",
  "salesforce",
  "texas instruments",
  "thermo fisher",
  "unitedhealth",
  "waymo",
] as const;

export const EMPLOYER_COMPETITIVE = [
  "3m",
  "aecom",
  "ansys",
  "applied materials",
  "bank of america",
  "basf",
  "bayer",
  "bechtel",
  "bmw",
  "boston dynamics",
  "cadence",
  "caterpillar",
  "chevron",
  "citigroup",
  "cloudflare",
  "crowdstrike",
  "datadog",
  "dow",
  "draper",
  "dupont",
  "exxonmobil",
  "ey",
  "ford",
  "general electric",
  "general motors",
  "honda",
  "honeywell",
  "jacobs",
  "jet propulsion laboratory",
  "john deere",
  "kbr",
  "kiewit",
  "kpmg",
  "lawrence livermore",
  "lincoln laboratory",
  "los alamos",
  "mastercard",
  "mathworks",
  "micron",
  "mitre",
  "palo alto networks",
  "pwc",
  "sandia national laboratories",
  "shell",
  "siemens",
  "sk hynix",
  "snowflake",
  "synopsys",
  "toyota",
  "visa",
  "wells fargo",
] as const;

export const EMPLOYER_ESTABLISHED = [
  "abb",
  "airbnb",
  "autodesk",
  "bae systems",
  "booz allen",
  "bosch",
  "coca cola",
  "continental",
  "dell",
  "denso",
  "disney",
  "eaton",
  "emerson",
  "fluor",
  "hewlett packard",
  "hewlett packard enterprise",
  "hitachi",
  "illinois tool works",
  "intuit",
  "l3harris",
  "leidos",
  "lenovo",
  "linde",
  "linkedin",
  "magna",
  "mayo clinic",
  "netflix",
  "nike",
  "parker hannifin",
  "paypal",
  "philips",
  "procter and gamble",
  "rockwell automation",
  "samsung",
  "schneider electric",
  "servicenow",
  "shopify",
  "snap",
  "sony",
  "spotify",
  "uber",
  "unilever",
  "volkswagen",
  "volvo",
  "workday",
] as const;

export const EMPLOYER_KNOWN = [
  "allen institute",
  "argonne national laboratory",
  "atlassian",
  "benchling",
  "bentley systems",
  "block",
  "boston scientific",
  "broad institute",
  "burns and mcdonnell",
  "cern",
  "cohere",
  "coinbase",
  "discord",
  "doordash",
  "dropbox",
  "duolingo",
  "epic games",
  "esri",
  "fermilab",
  "figma",
  "firefly aerospace",
  "formlabs",
  "fraunhofer",
  "garmin",
  "gensler",
  "ginkgo bioworks",
  "gitlab",
  "hadrian",
  "huggingface",
  "intuitive surgical",
  "joby aviation",
  "johns hopkins applied physics laboratory",
  "keysight",
  "lyft",
  "modal",
  "mongodb",
  "national instruments",
  "notion",
  "oak ridge national laboratory",
  "okta",
  "perplexity",
  "procore",
  "relativity space",
  "replit",
  "rippling",
  "roblox",
  "robinhood",
  "rocket lab",
  "scale ai",
  "sentry",
  "shield ai",
  "sierra space",
  "southwest research institute",
  "stryker",
  "tempus",
  "twilio",
  "vercel",
  "weights and biases",
  "zipline",
] as const;

export const EMPLOYER_BROAD = [
  "american airlines",
  "at and t",
  "capgemini",
  "carrier",
  "cognizant",
  "comcast",
  "costco",
  "delta air lines",
  "fedex",
  "hyundai",
  "infosys",
  "mcdonalds",
  "t mobile",
  "target",
  "tata consultancy services",
  "twitter",
  "united airlines",
  "ups",
  "verizon",
  "walmart",
  "whirlpool",
  "wipro",
] as const;

/**
 * A company whose row changes for one major. The name is the default-list key.
 * "Defines the field" exists only here, because that row is meaningless without a major.
 */
export const EMPLOYER_OVERRIDES = [
  { name: "aecom", major: "civil", band: "extreme" },
  { name: "airbus", major: "aerospace", band: "high" },
  { name: "apple", major: "computer", band: "defines" },
  { name: "asml", major: "electrical", band: "defines" },
  { name: "basf", major: "chemical", band: "extreme" },
  { name: "bechtel", major: "civil", band: "defines" },
  { name: "blue origin", major: "aerospace", band: "high" },
  { name: "boeing", major: "aerospace", band: "extreme" },
  { name: "boeing", major: "mechanical", band: "high" },
  { name: "caterpillar", major: "mechanical", band: "high" },
  { name: "chevron", major: "chemical", band: "high" },
  { name: "coca cola", major: "chemical", band: "competitive" },
  { name: "deepmind", major: "software", band: "defines" },
  { name: "dow", major: "chemical", band: "extreme" },
  { name: "dupont", major: "chemical", band: "extreme" },
  { name: "exxonmobil", major: "chemical", band: "defines" },
  { name: "fluor", major: "civil", band: "high" },
  { name: "ge aerospace", major: "aerospace", band: "high" },
  { name: "general electric", major: "mechanical", band: "high" },
  { name: "google", major: "software", band: "defines" },
  { name: "intel", major: "computer", band: "defines" },
  { name: "intel", major: "electrical", band: "extreme" },
  { name: "intuitive surgical", major: "biomedical", band: "high" },
  { name: "jacobs", major: "civil", band: "extreme" },
  { name: "jane street", major: "software", band: "defines" },
  { name: "jet propulsion laboratory", major: "aerospace", band: "defines" },
  { name: "john deere", major: "mechanical", band: "high" },
  { name: "johnson and johnson", major: "biomedical", band: "high" },
  { name: "kbr", major: "civil", band: "high" },
  { name: "kiewit", major: "civil", band: "high" },
  { name: "lockheed martin", major: "aerospace", band: "extreme" },
  { name: "medtronic", major: "biomedical", band: "defines" },
  { name: "nasa", major: "aerospace", band: "defines" },
  { name: "northrop grumman", major: "aerospace", band: "extreme" },
  { name: "nvidia", major: "computer", band: "defines" },
  { name: "nvidia", major: "electrical", band: "defines" },
  { name: "nvidia", major: "software", band: "defines" },
  { name: "openai", major: "software", band: "defines" },
  { name: "pfizer", major: "biomedical", band: "extreme" },
  { name: "procter and gamble", major: "chemical", band: "competitive" },
  { name: "qualcomm", major: "computer", band: "extreme" },
  { name: "qualcomm", major: "electrical", band: "extreme" },
  { name: "rtx", major: "aerospace", band: "high" },
  { name: "shell", major: "chemical", band: "high" },
  { name: "siemens", major: "mechanical", band: "high" },
  { name: "spacex", major: "aerospace", band: "defines" },
  { name: "spacex", major: "mechanical", band: "defines" },
  { name: "tesla", major: "mechanical", band: "extreme" },
  { name: "texas instruments", major: "electrical", band: "high" },
  { name: "thermo fisher", major: "biomedical", band: "defines" },
  { name: "tsmc", major: "electrical", band: "defines" },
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
  { from: "coke", to: "coca cola" },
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

const BAND_BY_ID = Object.fromEntries(EMPLOYER_BANDS.map((band) => [band.id, band])) as Record<
  EmployerBandId,
  EmployerBand
>;

const NAMES: ReadonlyArray<readonly [EmployerBandId, readonly string[]]> = [
  ["extreme", EMPLOYER_EXTREME],
  ["high", EMPLOYER_HIGH],
  ["selective", EMPLOYER_SELECTIVE],
  ["competitive", EMPLOYER_COMPETITIVE],
  ["established", EMPLOYER_ESTABLISHED],
  ["known", EMPLOYER_KNOWN],
  ["broad", EMPLOYER_BROAD],
];

const BY_NAME = new Map<string, EmployerBandId>();
for (const [band, names] of NAMES) {
  for (const name of names) BY_NAME.set(name, band);
}

const ALIASES = new Map<string, string>(EMPLOYER_ALIASES.map((alias) => [alias.from, alias.to]));

const OVERRIDE_BY_MAJOR = new Map<string, EmployerBandId>(
  EMPLOYER_OVERRIDES.map((row) => [`${row.major}:${row.name}`, row.band]),
);

/** Lowercase, drop punctuation and a trailing legal suffix. */
export function normalizeEmployer(value: string): string {
  const lowered = value.trim().toLowerCase().replace(/&/g, " and ").replace(/['’`]/g, "");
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

/** Row for this company in `major`. Without a major, the default selectivity row is used. */
export function employerBand(
  company: string | null | undefined,
  major?: string | null,
): EmployerBand {
  const key = normalizeEmployer(company ?? "");
  if (!key) return BAND_BY_ID.none;
  const canonical = ALIASES.get(key) ?? key;
  const override = major ? OVERRIDE_BY_MAJOR.get(`${major}:${canonical}`) : undefined;
  const id = override ?? BY_NAME.get(canonical) ?? "unlisted";
  return BAND_BY_ID[id];
}

export function employerBandIndex(id: EmployerBandId): number {
  return EMPLOYER_BANDS.findIndex((band) => band.id === id);
}
