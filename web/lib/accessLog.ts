/** Page path safe to log. A query string or an unexpected character becomes `/`. */
export function publicPagePath(pathname: string): string {
  const path = pathname.split("?")[0] || "/";
  if (!/^\/[A-Za-z0-9._/-]*$/.test(path)) return "/";
  return path.slice(0, 180);
}

/** One stdout line for a page or proxied API call. The path has no query string. */
export function logAccess(method: string, path: string, status?: number, elapsedMs?: number): void {
  const timing = elapsedMs === undefined ? "" : ` ${Math.max(0, Math.round(elapsedMs))}ms`;
  const tail = status === undefined ? "" : ` ${status}${timing}`;
  console.info(`[site] ${method} ${path}${tail}`);
}

/**
 * Path under `/api/ladder` with ids folded.
 * A segment that is not a short token becomes `:id`, so the log cannot carry a résumé id.
 */
export function publicApiPath(segments: string[]): string {
  const safe = segments.map((segment) =>
    /^[0-9a-f]{16,}$/i.test(segment) || !/^[A-Za-z0-9._-]{1,40}$/.test(segment) ? ":id" : segment,
  );
  return `/api/ladder/${safe.join("/")}`.slice(0, 180);
}
