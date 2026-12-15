import type { Account, ResumeVersion } from "./types";

export interface LadderSnapshot {
  user: Account | null;
  history: ResumeVersion[];
  offline: boolean;
}

/** Only a 401 from /me means guest. Never substitute sample data for a failed read. */
export async function readLadder({
  origin = "/api/ladder",
  cookie,
  user,
  signal,
}: {
  origin?: string;
  cookie?: string;
  user?: Account | null;
  signal?: AbortSignal;
} = {}): Promise<LadderSnapshot> {
  const timeout = AbortSignal.timeout(10_000);
  const options: RequestInit = {
    headers: cookie ? { cookie } : undefined,
    credentials: "include",
    cache: "no-store",
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  };
  async function account(): Promise<Account | null> {
    const response = await fetch(`${origin}/me`, options);
    if (response.status === 401) return null;
    if (!response.ok) throw new Error("Could not load your account.");
    const profile = await response.json();
    if (!profile?.email) throw new Error("Invalid account.");
    return profile;
  }
  async function versions(): Promise<ResumeVersion[] | null> {
    const response = await fetch(`${origin}/versions`, options);
    if (response.status === 401) return null;
    if (!response.ok) throw new Error("Could not load your resumes.");
    const items = await response.json();
    if (!Array.isArray(items)) throw new Error("Invalid history.");
    return items;
  }
  const [me, history] = await Promise.allSettled([user ?? account(), versions()]);
  if (me.status === "rejected") return { user: null, history: [], offline: true };
  if (history.status === "rejected") return { user: me.value, history: [], offline: true };
  // A guest normally receives 200 []. Check /me before clearing a live history.
  if (user && !history.value?.length) {
    try {
      const profile = await account();
      return { user: profile, history: [], offline: !!profile && history.value === null };
    } catch {
      return { user, history: [], offline: true };
    }
  }
  return {
    user: me.value,
    history: me.value && history.value ? history.value : [],
    offline: !!me.value && history.value === null,
  };
}

/** Manual refreshes and the poll timer share one request. A mutation invalidates
 * older reads so a late response cannot undo an upload, rename, retry or logout. */
export function createHistoryReader() {
  let pending: { controller: AbortController; promise: Promise<void> } | null = null;
  function invalidate() {
    pending?.controller.abort();
    pending = null;
  }
  function refresh(user: Account | null, apply: (snapshot: LadderSnapshot) => void) {
    if (pending) return pending.promise;
    const controller = new AbortController();
    const promise = readLadder({ user, signal: controller.signal }).then((snapshot) => {
      if (controller.signal.aborted) return;
      pending = null;
      apply(snapshot);
    });
    pending = { controller, promise };
    return promise;
  }
  return { refresh, invalidate };
}
