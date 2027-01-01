/**
 * Fuzzy company match for the friends chart. Aliases such as Facebook and AWS
 * resolve to the same employer the prestige cache uses.
 */

import { EMPLOYER_ALIASES, canonicalEmployer, normalizeEmployer } from "./employers.ts";

function editDistance(left: string, right: string): number {
  if (left === right) return 0;
  if (!left.length) return right.length;
  if (!right.length) return left.length;
  const prev = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let i = 1; i <= left.length; i += 1) {
    let diagonal = prev[0] ?? 0;
    prev[0] = i;
    for (let j = 1; j <= right.length; j += 1) {
      const nextDiagonal = prev[j] ?? 0;
      const cost = left[i - 1] === right[j - 1] ? 0 : 1;
      prev[j] = Math.min((prev[j] ?? 0) + 1, (prev[j - 1] ?? 0) + 1, diagonal + cost);
      diagonal = nextDiagonal;
    }
  }
  return prev[right.length] ?? right.length;
}

function closeEnough(left: string, right: string): boolean {
  if (!left || !right) return false;
  if (left === right) return true;
  const longest = Math.max(left.length, right.length);
  if (longest < 4) return false;
  const distance = editDistance(left, right);
  if (longest <= 5) return distance <= 1;
  if (longest <= 9) return distance <= 2;
  return distance <= 2 || distance / longest <= 0.28;
}

function tokens(value: string): string[] {
  return value.split(" ").filter(Boolean);
}

function tokenHit(needle: string, haystack: readonly string[]): boolean {
  return haystack.some((token) => token === needle || token.startsWith(needle) || closeEnough(needle, token));
}

function queryKeys(query: string): string[] {
  const keys = new Set<string>();
  const normalized = normalizeEmployer(query);
  const canonical = canonicalEmployer(query);
  if (normalized) keys.add(normalized);
  if (canonical) keys.add(canonical);
  for (const alias of EMPLOYER_ALIASES) {
    if (
      alias.from === normalized ||
      alias.to === normalized ||
      alias.from === canonical ||
      closeEnough(normalized, alias.from) ||
      closeEnough(canonical, alias.from)
    ) {
      keys.add(alias.to);
      keys.add(alias.from);
    }
  }
  return [...keys];
}

function keyHitsCompany(key: string, companyName: string, companyCanonical: string): boolean {
  if (!key) return false;
  if (companyCanonical === key || companyName === key) return true;
  if (key.length >= 2 && (companyCanonical.includes(key) || companyName.includes(key))) return true;
  if (companyCanonical.length >= 4 && key.includes(companyCanonical)) return true;
  if (closeEnough(key, companyCanonical) || closeEnough(key, companyName)) return true;
  const companyTokens = tokens(companyName);
  const keyTokens = tokens(key);
  if (keyTokens.length > 0 && keyTokens.every((token) => tokenHit(token, companyTokens) || companyCanonical.includes(token))) {
    return keyTokens.some((token) => token.length >= 2);
  }
  return false;
}

/** True when `company` is a fuzzy match for `query`. An empty query matches every company. */
export function companyMatchesQuery(company: string | null | undefined, query: string): boolean {
  const needle = query.trim();
  if (!needle) return true;
  const raw = company?.trim() ?? "";
  if (!raw) return false;
  const companyName = normalizeEmployer(raw);
  const companyCanonical = canonicalEmployer(raw);
  if (!companyName && !companyCanonical) return false;
  return queryKeys(needle).some((key) => keyHitsCompany(key, companyName, companyCanonical));
}
