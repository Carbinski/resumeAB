/**
 * The seam between the UI and the rating service.
 * Calls go to `/api/ladder`, which proxies the Python service.
 */
import { ACCEPTED_FORMATS, MAX_UPLOAD_BYTES, TOO_BIG_MESSAGE } from "./brand.ts";
import { LABEL_MAX } from "./labels.ts";
import type { FieldId } from "./fields";
import type { Account, CompareResult, ConnectionLists, PersonCard, ResumeVersion } from "./types";

type RateTarget = FieldId | "overall";

export function isSupportedResume(fileName: string): boolean {
  const lower = fileName.toLowerCase();
  return ACCEPTED_FORMATS.some((ext) => lower.endsWith(ext));
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/ladder${path}`, {
      ...init,
      credentials: "include",
      headers: {
        ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error("Could not reach Ladder. Check your connection and try again.");
  }
  if (!response.ok) {
    let detail = "Something went wrong.";
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // Keep the fallback.
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export interface SignupInput {
  email: string;
  password: string;
  nameOnResume: string;
  company: string;
  school: string;
  discipline: string;
}

export function signup(input: SignupInput): Promise<Account> {
  return request("/auth/signup", { method: "POST", body: JSON.stringify(input) });
}

export function login(email: string, password: string): Promise<Account> {
  return request("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
}

export function logout(): Promise<{ ok: boolean }> {
  return request("/auth/logout", { method: "POST" });
}

export function updateProfile(input: Omit<SignupInput, "email" | "password">): Promise<Account> {
  return request("/me", { method: "PATCH", body: JSON.stringify(input) });
}

export function deleteAccount(): Promise<{ ok: boolean }> {
  return request("/me", { method: "DELETE" });
}

export function setScoresPublic(publicScores: boolean): Promise<Account> {
  return request("/me/scores", { method: "PATCH", body: JSON.stringify({ public: publicScores }) });
}

export function loadPrestige(
  items: readonly { company: string; major: string }[],
): Promise<Record<string, number>> {
  return request<{ scores: Record<string, number> }>("/prestige", {
    method: "POST",
    body: JSON.stringify({ items }),
  }).then((body) => body.scores ?? {});
}

export function searchPeople(query: string): Promise<PersonCard[]> {
  const params = new URLSearchParams({ q: query });
  return request(`/people?${params.toString()}`);
}

export function loadConnections(): Promise<ConnectionLists> {
  return request("/people/connections");
}

export function loadPerson(id: string): Promise<PersonCard> {
  return request(`/people/${id}`);
}

export function requestConnection(id: string): Promise<PersonCard> {
  return request(`/people/${id}/request`, { method: "POST" });
}

export function acceptConnection(id: string): Promise<PersonCard> {
  return request(`/people/${id}/accept`, { method: "POST" });
}

export function declineConnection(id: string): Promise<PersonCard> {
  return request(`/people/${id}/decline`, { method: "POST" });
}

export function removeConnection(id: string): Promise<PersonCard> {
  return request(`/people/${id}`, { method: "DELETE" });
}

export function deleteVersion(id: string): Promise<{ ok: boolean }> {
  return request(`/versions/${id}`, { method: "DELETE" });
}

export function loadDrafts(): Promise<ResumeVersion[]> {
  return request("/drafts");
}

export function renameVersion(id: string, label: string): Promise<ResumeVersion> {
  const name = label.trim().slice(0, LABEL_MAX);
  return request(`/versions/${id}`, { method: "PATCH", body: JSON.stringify({ label: name }) });
}

export interface UploadOptions {
  label?: string;
  note?: string;
  /** A lab draft is stored but not placed on the ladder until it is kept. */
  draft?: boolean;
}

/** Mutations return their snapshot immediately. The provider follows placement. */
export async function uploadResume(file: File, options: UploadOptions = {}): Promise<ResumeVersion> {
  if (!isSupportedResume(file.name)) {
    throw new Error(`Unsupported file type. Use ${ACCEPTED_FORMATS.join(", ")}.`);
  }
  if (file.size > MAX_UPLOAD_BYTES) throw new Error(TOO_BIG_MESSAGE);
  const body = new FormData();
  body.append("file", file);
  body.append("note", options.note ?? "");
  body.append("draft", options.draft ? "true" : "false");
  const label = options.label?.trim().slice(0, LABEL_MAX) ?? "";
  if (label) body.append("label", label);
  return request<ResumeVersion>("/versions", { method: "POST", body });
}

export async function publishVersion(id: string): Promise<ResumeVersion> {
  return request<ResumeVersion>(`/versions/${id}/publish`, { method: "POST" });
}

export async function rateField(id: string, field: RateTarget): Promise<ResumeVersion> {
  return request<ResumeVersion>(`/versions/${id}/fields/${field}`, { method: "POST" });
}

/** Head-to-head between two versions, overall or for one major, in both reading orders. */
export async function compareVersions(
  a: ResumeVersion,
  b: ResumeVersion,
  role: RateTarget,
  jd?: string,
): Promise<CompareResult> {
  return request("/compare", {
    method: "POST",
    body: JSON.stringify({ aId: a.id, bId: b.id, role, jd: jd ?? null }),
  });
}
