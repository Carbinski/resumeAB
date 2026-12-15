"use client";

import { formatDelta } from "@/lib/elo";
import { fieldLabel } from "@/lib/fields";
import { placedRoleScore, ratedDelta, roleStatus, STATUS_LABELS, type JudgeRole } from "@/lib/ratings";
import type { ResumeVersion } from "@/lib/types";
import { useLadder } from "./LadderProvider";
import { DeltaChip } from "./ui/DeltaChip";

/** Each ladder can finish or be retried without waiting for the other one. */
export function ScoreStatus({
  version,
  role,
  before,
}: {
  version: ResumeVersion;
  role: JudgeRole;
  before?: ResumeVersion;
}) {
  const { retries, retryScore, demo } = useLadder();
  const title = role === "overall" ? "Overall" : fieldLabel(role);
  const status = roleStatus(version, role);
  const score = placedRoleScore(version, role);
  const delta = ratedDelta(version, before, role);
  const retry = retries[`${version.id}:${role}`];
  const actionable = !demo && (status === "error" || status === "unrated");
  const run = role === "overall" ? version.overallStanding : version.fields[role];
  const message = retry?.error || (status === "error" ? run?.message : null);
  const action = status === "error" ? "Retry" : "Rate";
  return (
    <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[0.85rem] text-ink">
      <span>{title} · {STATUS_LABELS[status]}</span>
      {score != null ? <span className="font-display text-[1.4rem] leading-none">{score}</span> : null}
      {delta != null ? (
        <>
          <DeltaChip delta={delta} />
          <span className="sr-only">{formatDelta(delta)} vs previous version</span>
        </>
      ) : null}
      {actionable ? (
        <>
          <button
            type="button"
            className="text-clay underline underline-offset-4 disabled:opacity-50"
            aria-label={`${action} ${title} for ${version.label}`}
            disabled={retry?.busy}
            onClick={() => void retryScore(version.id, role)}
          >
            {retry?.busy ? "Starting…" : action}
          </button>
          {message ? <span role="alert" className="text-clay">{message}</span> : null}
        </>
      ) : null}
    </div>
  );
}
