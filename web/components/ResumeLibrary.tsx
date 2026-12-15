"use client";

import { useState } from "react";
import { formatDate, publicationRoles, roleStatus, type JudgeRole } from "@/lib/ratings";
import type { ResumeVersion } from "@/lib/types";
import { useLadder } from "./LadderProvider";
import { ResumeNameForm } from "./ResumeNameForm";
import { ScoreStatus } from "./ScoreStatus";

export function ResumeLibrary({
  versions,
  onRemove,
  onRename,
}: {
  versions: ResumeVersion[];
  onRemove: (id: string) => Promise<void>;
  onRename: (id: string, label: string) => Promise<void>;
}) {
  const { scoreView, major } = useLadder();
  const selected: JudgeRole = scoreView === "major" && major ? major : "overall";
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [renameId, setRenameId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (versions.length === 0) return null;

  const remove = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      await onRemove(id);
      setConfirmId((current) => (current === id ? null : current));
      setRenameId((current) => (current === id ? null : current));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not remove that resume.");
    } finally {
      setBusyId(null);
    }
  };

  const rename = async (id: string, label: string) => {
    setBusyId(id);
    setError(null);
    try {
      await onRename(id, label);
      setRenameId((current) => (current === id ? null : current));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not rename that resume.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="mt-8 rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-8">
      <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
        Your resumes
      </p>
      <h3 className="font-display mt-2 text-[2rem] leading-none text-ink">Earlier uploads</h3>
      <p className="mt-3 max-w-xl text-[0.9rem] leading-relaxed text-olive">
        Rename any of them. Removing one deletes that file and its text. Matchups already played
        stay on the ladder.
      </p>
      {error ? (
        <p role="alert" className="mt-3 text-[0.86rem] text-clay">
          {error}
        </p>
      ) : null}
      <ul className="mt-4 divide-y divide-bark/10">
        {[...versions].reverse().map((version) => {
          const confirming = confirmId === version.id;
          const renaming = renameId === version.id;
          const busy = busyId === version.id;
          const selectedRated = roleStatus(version, selected) === "rated";
          const otherRuns = publicationRoles(version).filter(
            (role) => role !== selected && (!selectedRated || roleStatus(version, role) !== "rated"),
          );
          return (
            <li key={version.id} id={`resume-${version.id}`} className="py-4">
              {renaming ? (
                <ResumeNameForm
                  key={version.id}
                  fileName={version.fileName}
                  suggested={version.label}
                  heading="Rename this resume"
                  submitLabel={busy ? "Saving…" : "Save"}
                  busy={busy}
                  onConfirm={(label) => void rename(version.id, label)}
                  onCancel={() => setRenameId(null)}
                />
              ) : (
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <p className="truncate text-[1.05rem] text-ink">{version.label}</p>
                    <p className="mt-1 flex flex-wrap gap-x-3 gap-y-1 font-mono text-[0.72rem] text-olive">
                      <span className="max-w-full truncate">{version.fileName}</span>
                      <span>{formatDate(version.uploadedAt, "long")}</span>
                    </p>
                    {[selected, ...otherRuns].map((role) => (
                      <ScoreStatus key={role} version={version} role={role} />
                    ))}
                  </div>
                  {confirming ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-[0.85rem] text-olive">Remove {version.label}?</p>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void remove(version.id)}
                        className="rounded-full bg-ink px-4 py-2 text-[0.82rem] text-cream transition-colors hover:bg-bark disabled:opacity-50"
                      >
                        {busy ? "Removing…" : "Remove"}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => setConfirmId(null)}
                        className="rounded-full px-3 py-2 text-[0.82rem] text-olive underline decoration-bark/25 underline-offset-4 hover:text-ink disabled:opacity-50"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2 self-start">
                      <button
                        type="button"
                        aria-label={`Rename ${version.label}`}
                        disabled={busyId !== null}
                        onClick={() => {
                          setError(null);
                          setConfirmId(null);
                          setRenameId(version.id);
                        }}
                        className="inline-flex min-h-11 items-center rounded-full border border-bark/20 px-4 text-[0.82rem] text-ink transition-colors hover:bg-white/70 disabled:opacity-50"
                      >
                        Rename
                      </button>
                      <button
                        type="button"
                        disabled={busyId !== null}
                        onClick={() => {
                          setError(null);
                          setRenameId(null);
                          setConfirmId(version.id);
                        }}
                        className="inline-flex min-h-11 items-center rounded-full border border-bark/20 px-4 text-[0.82rem] text-ink transition-colors hover:bg-white/70 disabled:opacity-50"
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
