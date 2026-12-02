"use client";

import { AnimatePresence, motion } from "motion/react";
import { useLenis } from "lenis/react";
import { useRef, useState } from "react";
import { compareVersions, isSupportedResume, uploadResume } from "@/lib/api";
import {
  AI_ML_RESUME,
  CLOUD_OPS_RESUME,
  compareSampleVersions,
  compareStoredScores,
} from "@/lib/sampleHistory";
import { ACCEPTED_FORMATS } from "@/lib/brand";
import { cn } from "@/lib/cn";
import { trackVerdict } from "@/lib/elo";
import { LABEL_MAX, labelFromFileName } from "@/lib/labels";
import { placedRoleScore, placedTrackDelta } from "@/lib/ratings";
import { ROLE_BY_ID, labRoleIds, stripTrackIds, type RoleId, type TrackId } from "@/lib/roles";
import type { CompareResult, ResumeVersion } from "@/lib/types";
import { Balance } from "../Balance";
import { useLadder } from "../LadderProvider";
import { ResumeNameForm } from "../ResumeNameForm";
import { Duels, PositionCheck, Verdict } from "../Results";
import { Button, Magnetic } from "../ui/Button";
import { DeltaChip } from "../ui/DeltaChip";
import { EASE, Reveal } from "../ui/Reveal";
import { SectionHeader } from "../ui/SectionHeader";
import { Segmented } from "../ui/Segmented";
import { StepTicker } from "../ui/StepTicker";

type Phase = "setup" | "running" | "result";

/** A challenger stays on the scale only while it is still in the history, or it is the unsaved lab draft. */
function visibleChallenger(
  candidate: ResumeVersion | null,
  history: ResumeVersion[],
  draftId: string | null,
  demo: boolean,
): ResumeVersion | null {
  if (!candidate) return null;
  const listed = history.find((version) => version.id === candidate.id);
  if (listed) return listed;
  if (!demo && candidate.id === draftId) return candidate;
  return null;
}

const RUN_STEPS = [
  "Reading both resumes",
  "A on the left, B on the right",
  "Swapping sides to check for bias",
  "Weighing six qualities",
];

const SECTION = "mx-auto max-w-[1180px] scroll-mt-28 px-5 pb-24 sm:px-8 md:pb-32";

const UNRATED_ROLE = "This role has not been rated on both resumes.";

interface StripRow {
  id: TrackId;
  pB: number;
  delta: number | null;
}

interface TrackStripState {
  aId: string;
  bId: string;
  rows: StripRow[];
}

function demoChallenger(a: ResumeVersion): ResumeVersion {
  return a.id === CLOUD_OPS_RESUME.id ? AI_ML_RESUME : CLOUD_OPS_RESUME;
}

function matchingResult(
  result: CompareResult | null,
  a: ResumeVersion,
  b: ResumeVersion | null,
  role: RoleId,
): CompareResult | null {
  if (!result || !b) return null;
  if (result.a.id !== a.id || result.b.id !== b.id || result.role !== role) return null;
  return result;
}

function viewPhase(stored: CompareResult | null, phase: Phase, live: CompareResult | null): Phase {
  if (stored) return "result";
  if (phase === "running") return "running";
  return live ? "result" : "setup";
}

function viewScores(
  stored: CompareResult | null,
  phase: Phase,
  pending: CompareResult | null,
  live: CompareResult | null,
): CompareResult | null {
  if (stored) return stored;
  if (phase === "running") return pending;
  return live;
}

function stripRow(id: TrackId, pB: number, a: ResumeVersion, b: ResumeVersion): StripRow {
  return { id, pB, delta: placedTrackDelta(a, b, id) };
}

function storedStripRows(
  ids: TrackId[],
  a: ResumeVersion,
  b: ResumeVersion,
  libraryIds: ReadonlySet<string>,
): StripRow[] {
  return ids.flatMap((id) => {
    const stored = compareStoredScores(a, b, id, libraryIds);
    return stored ? [stripRow(id, stored.pB, a, b)] : [];
  });
}

function labHint(input: {
  drafting: boolean;
  challenger: ResumeVersion | null;
  sameVersion: boolean;
  demo: boolean;
  roleUnrated: boolean;
}): string {
  if (input.drafting) return "Rating your edit…";
  if (!input.challenger) {
    return input.demo
      ? "Sample history. Choose two versions. The comparison stays on this page."
      : "Choose a baseline, then add the version you changed.";
  }
  if (input.sameVersion) return "Pick two different versions to compare.";
  if (input.roleUnrated && input.demo) return UNRATED_ROLE;
  if (input.demo) return "Ready. This uses the saved scores, not a live rating.";
  return "Ready. Weigh A against B.";
}

function roleMissing(a: ResumeVersion, b: ResumeVersion, role: RoleId): boolean {
  return placedRoleScore(a, role) == null || placedRoleScore(b, role) == null;
}

function TrackStrip({ rows }: { rows: StripRow[] }) {
  return (
    <div className="w-full rounded-[28px] border border-bark/15 bg-cream px-4 py-4 text-left sm:px-6 sm:py-5">
      <ul className="grid gap-3">
        {rows.map((row) => (
          <li key={row.id} className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[1.05rem] leading-snug text-ink sm:text-[1.15rem]">
              {trackVerdict(ROLE_BY_ID[row.id].label, row.pB)}
            </span>
            {row.delta != null ? <DeltaChip delta={row.delta} className="text-[0.85rem]" /> : null}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[0.9rem] leading-snug text-olive">
        These calls do not move either ladder.
      </p>
    </div>
  );
}

function LabHeader({ children }: { children: React.ReactNode }) {
  return (
    <SectionHeader
      index="04"
      label="A/B lab"
      title={<>Change one thing. <em className="text-clay">See if it worked.</em></>}
    >
      {children}
    </SectionHeader>
  );
}

function VersionChips({
  versions,
  selectedId,
  onSelect,
  label,
}: {
  versions: ResumeVersion[];
  selectedId?: string;
  onSelect: (v: ResumeVersion) => void;
  label: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="flex min-w-0 flex-wrap gap-2"
    >
      {[...versions].reverse().map((v) => {
        const selected = v.id === selectedId;
        return (
          <button
            key={v.id}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onSelect(v)}
            className={cn(
              "shrink-0 rounded-full border px-3.5 py-1.5 font-mono text-[0.74rem] transition-colors duration-300",
              selected
                ? "border-ink bg-ink text-cream"
                : "border-bark/20 bg-cream/50 text-olive hover:border-bark/40 hover:text-ink",
            )}
          >
            {v.label}
            <span className={cn("ml-2", selected ? "text-rose" : "text-taupe")}>
              {v.ratings.overall}
            </span>
          </button>
        );
      })}
    </div>
  );
}

function DraftDrop({
  onDraft,
  onBusy,
}: {
  onDraft: (v: ResumeVersion) => void;
  onBusy: (busy: boolean) => void;
}) {
  const { demo } = useLadder();
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<{ file: File; suggested: string; token: number } | null>(null);

  const leaveDemo = () => {
    if (!demo) return false;
    setError("Leave sample history before uploading.");
    return true;
  };

  const stage = (file: File | undefined) => {
    if (!file || busy) return;
    if (leaveDemo()) return;
    if (!isSupportedResume(file.name)) {
      setError(`Use ${ACCEPTED_FORMATS.join(", ")}.`);
      return;
    }
    setError(null);
    setPending((current) => ({
      file,
      suggested: labelFromFileName(file.name),
      token: (current?.token ?? 0) + 1,
    }));
  };

  const confirm = async (label: string) => {
    if (!pending || busy) return;
    if (leaveDemo()) return;
    const name = label.trim();
    if (!name) return;
    setError(null);
    setBusy(true);
    onBusy(true);
    try {
      onDraft(
        await uploadResume(pending.file, {
          label: name.slice(0, LABEL_MAX),
          note: "Draft from the A/B lab.",
          draft: true,
        }),
      );
      setPending(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed.");
    } finally {
      setBusy(false);
      onBusy(false);
    }
  };

  return (
    <div
      data-local-drop
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        stage(e.dataTransfer.files?.[0]);
      }}
      className={cn(
        "rounded-[20px] border border-dashed px-5 transition-colors duration-300",
        pending ? "py-4" : "flex min-h-[76px] flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3",
        over && !pending ? "border-clay bg-blush/40" : "border-bark/25 bg-cream/50",
      )}
    >
      {pending ? (
        <div>
          <ResumeNameForm
            key={pending.token}
            fileName={pending.file.name}
            suggested={pending.suggested}
            submitLabel={busy ? "Adding…" : "Add draft"}
            busy={busy}
            onConfirm={(label) => void confirm(label)}
            onCancel={() => {
              if (!busy) setPending(null);
            }}
          />
          {error ? (
            <p role="alert" className="mt-2 truncate text-[0.74rem] text-clay">
              {error}
            </p>
          ) : null}
        </div>
      ) : (
        <>
          <div className="min-w-0">
            <p className="text-[0.95rem] leading-snug text-ink">
              {over ? "Release to add as B" : "Drop the edited version"}
            </p>
            {error ? (
              <p role="alert" className="truncate text-[0.74rem] text-clay">
                {error}
              </p>
            ) : (
              <p className="truncate font-mono text-[0.66rem] uppercase tracking-[0.14em] text-olive">
                {ACCEPTED_FORMATS.map((f) => f.slice(1)).join(" · ")}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="inline-flex min-h-11 shrink-0 items-center rounded-full border border-bark/20 px-4 text-[0.82rem] text-ink transition-colors hover:bg-white/70"
          >
            Browse
          </button>
        </>
      )}
      <input
        ref={inputRef}
        type="file"
        name="draft"
        hidden
        accept={ACCEPTED_FORMATS.join(",")}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          stage(file);
        }}
      />
    </div>
  );
}

/** Keeps one slot of the status area mounted so the layout never changes height. */
function Slot({ active, children }: { active: boolean; children: React.ReactNode }) {
  return (
    <motion.div
      className="col-start-1 row-start-1 flex flex-col items-center justify-center"
      initial={false}
      animate={{ opacity: active ? 1 : 0, y: active ? 0 : 10 }}
      transition={{ duration: 0.5, ease: EASE }}
      style={{ pointerEvents: active ? "auto" : "none" }}
      aria-hidden={!active}
      inert={!active}
    >
      {children}
    </motion.div>
  );
}

export function Lab() {
  const { history, current, role, setRole, addVersion, demo, user } = useLadder();
  const lenis = useLenis();
  const stageRef = useRef<HTMLDivElement>(null);

  const [aId, setAId] = useState<string | null>(null);
  const [b, setB] = useState<ResumeVersion | null>(null);
  const [draftId, setDraftId] = useState<string | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [phase, setPhase] = useState<Phase>("setup");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [savedAs, setSavedAs] = useState<string | null>(null);
  const [keeping, setKeeping] = useState(false);
  const [keepError, setKeepError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [strip, setStrip] = useState<TrackStripState | null>(null);
  const [stripBusy, setStripBusy] = useState(false);
  const [stripError, setStripError] = useState<string | null>(null);

  if (!current) {
    return (
      <section id="lab" className={SECTION}>
        <LabHeader>Upload two versions and Ladder weighs them head to head, in both orders.</LabHeader>
      </section>
    );
  }

  const labVersions = demo ? [...history, CLOUD_OPS_RESUME, AI_ML_RESUME] : history;
  const libraryIds = new Set(labVersions.map((version) => version.id));
  const a = labVersions.find((version) => version.id === aId) ?? (demo ? AI_ML_RESUME : current);
  const challenger =
    visibleChallenger(b, labVersions, draftId, demo) ?? (demo ? demoChallenger(a) : null);
  const sameVersion = !!challenger && challenger.id === a.id;
  const ready = !!challenger && !sameVersion && !drafting;
  const bIsDraft = !!challenger && !libraryIds.has(challenger.id);
  const roleUnrated = !!challenger && !sameVersion && roleMissing(a, challenger, role);
  const storedResult =
    ready && challenger ? compareStoredScores(a, challenger, role, libraryIds) : null;
  const liveResult = matchingResult(result, a, challenger, role);
  const shownPhase = viewPhase(storedResult, phase, liveResult);
  const displayResult = viewScores(storedResult, phase, result, liveResult);

  const reset = () => {
    setPhase("setup");
    setResult(null);
    setSavedAs(null);
    setKeepError(null);
    setError(null);
    setStripError(null);
  };

  const stripIds =
    challenger && !sameVersion
      ? stripTrackIds(demo, user?.focus, a.ratings, challenger.ratings)
      : [];
  const shownStrip =
    strip && challenger && strip.aId === a.id && strip.bId === challenger.id ? strip : null;

  const runStrip = async () => {
    if (!challenger || stripBusy || stripIds.length === 0) return;
    setStripError(null);
    if (demo) {
      setStrip({
        aId: a.id,
        bId: challenger.id,
        rows: storedStripRows(stripIds, a, challenger, libraryIds),
      });
      return;
    }
    setStripBusy(true);
    try {
      const rows: StripRow[] = [];
      for (const id of stripIds) {
        const outcome = await compareVersions(a, challenger, id);
        rows.push(stripRow(id, outcome.pB, a, challenger));
      }
      setStrip({ aId: a.id, bId: challenger.id, rows });
    } catch (caught) {
      setStripError(caught instanceof Error ? caught.message : "Could not compare those tracks.");
    } finally {
      setStripBusy(false);
    }
  };

  const frameStage = () => {
    const node = stageRef.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    const top = 104;
    if (rect.top >= top - 8 && rect.bottom <= window.innerHeight - 8) return;
    const y = rect.top + window.scrollY - top;
    if (lenis) lenis.scrollTo(y, { duration: 0.9 });
    else window.scrollTo({ top: y, behavior: "smooth" });
  };

  const run = async () => {
    if (!challenger || !ready || storedResult) return;
    setSavedAs(null);
    setError(null);
    frameStage();
    if (demo) {
      const outcome = compareSampleVersions(a, challenger, role);
      if (!outcome) {
        setError(UNRATED_ROLE);
        setPhase("setup");
        return;
      }
      setResult(outcome);
      setPhase("result");
      return;
    }
    setPhase("running");
    try {
      const outcome = await compareVersions(a, challenger, role);
      setResult(outcome);
      setPhase("result");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not compare those versions.");
      setPhase("setup");
    }
  };

  const keep = async () => {
    if (demo || !result || keeping) return;
    // Publishing makes the draft the current version, which an unpinned A follows.
    setAId(a.id);
    setKeeping(true);
    setKeepError(null);
    try {
      const published = await addVersion(result.b);
      if (!published) return;
      setDraftId(null);
      setB(published);
      setSavedAs(published.label);
    } catch (caught) {
      setKeepError(caught instanceof Error ? caught.message : "Could not keep that version.");
    } finally {
      setKeeping(false);
    }
  };

  const backToStage = () => {
    frameStage();
    reset();
  };

  const hint = labHint({ drafting, challenger, sameVersion, demo, roleUnrated });

  return (
    <section id="lab" className={SECTION}>
      <LabHeader>
        {user && !demo
          ? `Two ${current.level === "newgrad" ? "new-grad" : "intern"} resumes. A run judges this pair without moving the ladder. ELO changes when you keep a draft.`
          : "Put your current resume on one side and the edited version on the other. Ladder weighs them head to head, in both orders, on six qualities."}
      </LabHeader>

      <Reveal className="relative mt-12 overflow-hidden rounded-[36px] border border-bark/10 bg-gradient-to-b from-white/60 to-peach/40 p-5 sm:p-8 md:mt-16 md:p-10">
        <div className="grid gap-6 md:grid-cols-2 md:gap-8">
          <div className="min-w-0">
            <p className="mb-3 text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
              A · Baseline
            </p>
            <VersionChips
              label="Baseline version"
              versions={labVersions}
              selectedId={a.id}
              onSelect={(v) => {
                setAId(v.id);
                reset();
              }}
            />
          </div>
          <div className="min-w-0">
            <p className="mb-3 text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
              B · Challenger
            </p>
            <div className="space-y-3">
              <DraftDrop
                onBusy={setDrafting}
                onDraft={(v) => {
                  setDraftId(v.id);
                  setB(v);
                  reset();
                }}
              />
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <span className="shrink-0 text-[0.78rem] text-taupe">or</span>
                <VersionChips
                  label="Challenger version"
                  versions={labVersions.filter((v) => v.id !== a.id)}
                  selectedId={challenger?.id}
                  onSelect={(v) => {
                    setDraftId(null);
                    setB(v);
                    reset();
                  }}
                />
              </div>
            </div>
          </div>
        </div>

        <div ref={stageRef} className="mt-8 md:mt-10">
          <Balance
            a={a}
            b={challenger}
            role={role}
            phase={shownPhase}
            pB={displayResult ? displayResult.pB : null}
            eloA={displayResult ? displayResult.eloA : null}
            eloB={displayResult ? displayResult.eloB : null}
            pendingB={drafting}
          />

          <div className="mt-2 grid min-h-[15rem] sm:min-h-[12.75rem]">
            <Slot active={shownPhase === "setup"}>
              <p className="max-w-sm text-center text-[1.05rem] leading-snug text-olive">
                {error ?? hint}
              </p>
            </Slot>
            <Slot active={shownPhase === "running"}>
              <div className="w-full max-w-md">
                <StepTicker steps={RUN_STEPS} intervalMs={750} className="justify-center text-center" />
                <div className="mt-3 h-[3px] overflow-hidden rounded-full bg-bark/10">
                  <motion.div
                    className="h-full rounded-full bg-clay"
                    initial={{ width: "4%" }}
                    animate={{ width: "100%" }}
                    transition={{ duration: 3.2, ease: [0.4, 0, 0.2, 1] }}
                  />
                </div>
              </div>
            </Slot>
            <Slot active={shownPhase === "result"}>
              {displayResult ? (
                <Verdict
                  key={`${displayResult.a.id}-${displayResult.b.id}-${displayResult.role}`}
                  result={displayResult}
                />
              ) : null}
            </Slot>
          </div>

          <div className="mt-4 flex flex-col items-center gap-5">
            {shownPhase === "result" && displayResult && stripIds.length > 0 ? (
              <div className="flex w-full max-w-xl flex-col items-center gap-3">
                <Button
                  className="h-14 w-full px-8 text-[1.08rem] sm:h-16 sm:text-[1.2rem]"
                  disabled={stripBusy}
                  onClick={() => void runStrip()}
                >
                  {stripBusy ? "Comparing…" : "Compare each track"}
                </Button>
                <p className="max-w-md text-center text-[0.95rem] leading-snug text-olive">
                  One verdict for every track on this pair. The ladders stay put.
                </p>
                {stripError ? (
                  <p role="alert" className="text-center text-[0.95rem] text-clay">
                    {stripError}
                  </p>
                ) : null}
                {shownStrip && shownStrip.rows.length > 0 ? <TrackStrip rows={shownStrip.rows} /> : null}
              </div>
            ) : null}
            {storedResult || (demo && roleUnrated) ? null : (
              <Magnetic>
                <Button className="h-12 min-w-[12rem] px-8" disabled={!ready || shownPhase === "running"} onClick={run}>
                  {shownPhase === "running" ? "Weighing…" : shownPhase === "result" ? "Run it again" : "Run comparison"}
                </Button>
              </Magnetic>
            )}
            {demo ? (
              <p className="max-w-md text-center text-[0.85rem] leading-snug text-olive">
                Sample history. Scored from the Elo gap on this page, not a live rating.
              </p>
            ) : null}
            <div className="flex flex-wrap items-center justify-center gap-3">
              <span className="text-[0.85rem] text-olive">Judge for</span>
              <Segmented
                label="Role to judge for"
                size="sm"
                options={labRoleIds(demo, user?.focus).map((id) => ({
                  id,
                  label: ROLE_BY_ID[id].label,
                }))}
                value={role}
                onChange={(r) => {
                  setRole(r);
                  reset();
                }}
              />
            </div>
          </div>
        </div>
      </Reveal>

      {shownPhase === "result" && displayResult ? (
        <div className="mt-5 flex justify-center">
          <a
            href="#lab-result"
            className="text-[0.85rem] text-olive underline decoration-bark/25 underline-offset-4 transition-colors hover:text-ink"
          >
            See the quality-by-quality breakdown ↓
          </a>
        </div>
      ) : null}

      <AnimatePresence initial={false}>
        {shownPhase === "result" && displayResult ? (
          <motion.div
            key="details"
            id="lab-result"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.9, ease: EASE }}
            className="overflow-hidden"
          >
            <div className="grid gap-5 pt-6 lg:grid-cols-12">
              <div className="glass rounded-[32px] p-5 sm:p-8 lg:col-span-8">
                <Duels result={displayResult} />
              </div>
              <div className="rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-8 lg:col-span-4">
                <PositionCheck result={displayResult} />
              </div>
            </div>

            {savedAs || keeping || keepError || (challenger && bIsDraft) || !storedResult ? (
              <div className="mt-8 flex flex-wrap items-center justify-center gap-3 pb-1">
                {savedAs ? (
                  <p role="status" className="rounded-full bg-peach px-5 py-3 text-[0.9rem] text-bark">
                    Saved as {savedAs}. It now counts toward your ELO history.
                  </p>
                ) : challenger && (bIsDraft || keeping) ? (
                  <Button variant="ink" disabled={keeping} onClick={() => void keep()} className="max-w-full">
                    <span className="max-w-[18rem] truncate">
                      {keeping ? `Placing ${challenger.label}…` : `Keep ${challenger.label}`}
                    </span>
                  </Button>
                ) : null}
                {keepError ? (
                  <p role="alert" className="w-full text-center text-[0.9rem] text-clay">
                    {keepError}
                  </p>
                ) : null}
                {storedResult ? null : (
                  <Button variant="outline" onClick={backToStage}>
                    Compare something else
                  </Button>
                )}
              </div>
            ) : null}
          </motion.div>
        ) : null}
      </AnimatePresence>

    </section>
  );
}
