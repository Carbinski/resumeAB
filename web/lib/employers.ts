/**
 * Job prestige is an integer from 1 to 100, cached by normalized company and major.
 * A blank company is off the scale. A company with no cached score stays off the axis.
 */

import { JOB_PRESTIGE } from "./job-prestige.ts";

export const PRESTIGE_MIN = 1;
export const PRESTIGE_MAX = 100;

/** Normalized spelling -> canonical name used as the cache key. */
export const EMPLOYER_ALIASES = [
  { from: "alphabet", to: "google" },
  { from: "amazon com", to: "amazon" },
  { from: "amazon web services", to: "amazon" },
  { from: "argonne", to: "argonne national laboratory" },
  { from: "at t", to: "at and t" },
  { from: "att", to: "at and t" },
  { from: "aws", to: "amazon" },
  { from: "bae", to: "bae systems" },
  { from: "best buy canada", to: "best buy" },
  { from: "bmo", to: "bank of montreal" },
  { from: "bofa", to: "bank of america" },
  { from: "cognizant technology solutions", to: "cognizant" },
  { from: "cognizant technology solutions india", to: "cognizant" },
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
  { from: "hcl technologies", to: "hcl" },
  { from: "google deepmind", to: "deepmind" },
  { from: "hp", to: "hewlett packard" },
  { from: "hpe", to: "hewlett packard enterprise" },
  { from: "infosys springboard", to: "infosys" },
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
  { from: "tata consultancy services", to: "tcs" },
  { from: "tesla motors", to: "tesla" },
  { from: "texas instruments india", to: "texas instruments" },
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
  "pbc",
  "pc",
  "plc",
  "pllc",
  "private",
  "pvt",
  "sa",
]);

const ALIASES = new Map<string, string>(EMPLOYER_ALIASES.map((alias) => [alias.from, alias.to]));

const BUNDLED = JOB_PRESTIGE;

/** Team line with no parentheses: "Amazon Alexa", "Google Photos". */
const LINE_PARENTS = new Set([
  "adobe",
  "amazon",
  "apple",
  "google",
  "ibm",
  "intel",
  "linkedin",
  "meta",
  "microsoft",
  "netflix",
  "nvidia",
  "oracle",
  "playstation",
  "salesforce",
  "uber",
]);

function parentLine(key: string): string {
  const parts = key.split(" ").filter(Boolean);
  if (parts.length >= 2 && parts.length <= 5 && LINE_PARENTS.has(parts[0] ?? "")) {
    return parts[0] ?? key;
  }
  return key;
}

const ROLE_NOTES = new Set([
  "co founder",
  "cofounder",
  "founder",
  "hybrid",
  "in office",
  "intern",
  "internship",
  "on site",
  "onsite",
  "remote",
]);

/** Lowercase, drop punctuation and a trailing legal suffix. */
export function normalizeEmployer(value: string): string {
  const stripped = value
    .trim()
    .normalize("NFKD")
    .replace(/\p{M}+/gu, "")
    .replace(/(?<=\w)\.(?:io|ai|com|app|dev)\b/gi, "")
    .replace(/\b([a-z])-([a-z]{2,})\b/gi, "$1$2");
  let lowered = stripped.toLowerCase().replace(/&/g, " and ").replace(/['’`]/g, "");
  lowered = lowered.replace(/\bput(?=\s+(?:ltd|limited)\b)/g, "pvt");
  const words = lowered
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  while (words[0] === "the") words.shift();
  if (words.length >= 3) {
    const initials = words
      .slice(0, -1)
      .map((word) => word[0])
      .join("");
    const last = words[words.length - 1] ?? "";
    if (last === initials && last.length >= 2 && last.length <= 6) words.pop();
  }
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

function noteKind(note: string): "role" | "acronym" | "phrase" {
  if (ROLE_NOTES.has(normalizeEmployer(note))) return "role";
  if (/^[A-Za-z]{1,6}$/.test(note.trim())) return "acronym";
  return "phrase";
}

/** Canonical chart key. Parenthetical roles and unused acronyms drop off. */
export function canonicalEmployer(company: string | null | undefined): string {
  const raw = (company ?? "").trim();
  if (!raw) return "";
  const notes = [...raw.matchAll(/\(([^)]*)\)/g)].map((match) => match[1] ?? "");
  const main = raw.replace(/\([^)]*\)/g, " ");
  const phrases: string[] = [];
  for (const note of notes) {
    const kind = noteKind(note);
    if (kind === "role") continue;
    if (kind === "acronym") {
      const alias = ALIASES.get(normalizeEmployer(note));
      if (alias) return alias;
      continue;
    }
    phrases.push(note);
  }
  const mainKey = normalizeEmployer(main);
  if (ALIASES.has(mainKey)) return ALIASES.get(mainKey) ?? mainKey;
  if (phrases.length === 1 && /^[A-Za-z]{2,5}$/.test(main.trim())) {
    const phrase = normalizeEmployer(phrases[0] ?? "");
    if (phrase) return ALIASES.get(phrase) ?? phrase;
  }
  if (mainKey) return parentLine(ALIASES.get(mainKey) ?? mainKey);
  const key = normalizeEmployer(raw);
  return parentLine(ALIASES.get(key) ?? key);
}

export function prestigeKey(company: string | null | undefined, major: string): string | null {
  const name = canonicalEmployer(company);
  if (!name || !major) return null;
  return `${name}|${major}`;
}

function asPrestige(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isInteger(value)) return null;
  if (value < PRESTIGE_MIN || value > PRESTIGE_MAX) return null;
  return value;
}

/** Cached prestige for this company in `major`, or null when it is not on the axis. */
export function jobPrestige(
  company: string | null | undefined,
  major: string,
  extra: Readonly<Record<string, number>> = {},
): number | null {
  const key = prestigeKey(company, major);
  if (!key) return null;
  return asPrestige(extra[key]) ?? asPrestige(BUNDLED[key]);
}

export function bundledPrestige(): Readonly<Record<string, number>> {
  return BUNDLED;
}

/** Fit the axis to the scores on the chart, still inside 1 to 100. */
export function prestigeDomain(scores: readonly number[]): [number, number] {
  if (scores.length === 0) return [PRESTIGE_MIN, PRESTIGE_MAX];
  const lo = Math.min(...scores);
  const hi = Math.max(...scores);
  const pad = Math.max(6, Math.round((hi - lo) * 0.2));
  let min = Math.max(PRESTIGE_MIN, Math.floor(lo - pad));
  let max = Math.min(PRESTIGE_MAX, Math.ceil(hi + pad));
  if (max - min < 12) {
    const mid = (min + max) / 2;
    min = Math.max(PRESTIGE_MIN, Math.floor(mid - 6));
    max = Math.min(PRESTIGE_MAX, Math.ceil(mid + 6));
    if (max - min < 12) {
      if (min === PRESTIGE_MIN) max = Math.min(PRESTIGE_MAX, min + 12);
      else min = Math.max(PRESTIGE_MIN, max - 12);
    }
  }
  return [min, max];
}
