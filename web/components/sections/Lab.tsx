"use client";

import { AnimatePresence, motion } from "motion/react";
import { useLenis } from "lenis/react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { compareVersions, isSupportedResume, loadDrafts, uploadResume } from "@/lib/api";
import { ACCEPTED_FORMATS } from "@/lib/brand";
import { compareSampleVersions, compareStoredScores, tiedComparison } from "@/lib/sampleHistory";
import { cn } from "@/lib/cn";
import { labelFromFileName } from "@/lib/labels";
import { formatDate, placedRoleScore, roleStatus, STATUS_LABELS, viewTitle, type JudgeRole } from "@/lib/ratings";
import type { CompareResult, ResumeVersion } from "@/lib/types";
import { Balance } from "../Balance";
import { useLadder } from "../LadderProvider";
import { ResumeNameForm } from "../ResumeNameForm";
import { Duels, Verdict } from "../Results";
import { Button, Magnetic } from "../ui/Button";
import { EASE, Reveal } from "../ui/Reveal";
import { SectionHeader } from "../ui/SectionHeader";
import { useSectionIndex } from "./sectionIndex";
import { Segmented } from "../ui/Segmented";
import { StepTicker } from "../ui/StepTicker";

type Phase = "setup" | "running" | "result";

const RUN_STEPS = [
  "Reading both resumes",
  "A on the left, B on the right",
  "Weighing six qualities",
];

const SECTION = "mx-auto max-w-[1180px] scroll-mt-28 px-5 pb-24 sm:px-8 md:pb-32";

const UNRATED_SCORE = "This score has not been rated on both resumes.";

function matchingResult(
  result: CompareResult | null,
  a: ResumeVersion,
  b: ResumeVersion | null,
  role: JudgeRole,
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

function labHint(input: {
  challenger: ResumeVersion | null;
  demo: boolean;
  scoreUnrated: boolean;
  draft: boolean;
}): string {
  if (!input.challenger) {
    return input.demo
      ? "Upload another résumé from the top of the page, then pick it here."
      : "Upload a draft rewrite, then pick it here.";
  }
  if (input.scoreUnrated && input.demo) return UNRATED_SCORE;
  if (input.demo) return "Ready. This uses the saved scores, not a live rating.";
  if (input.draft) return "Ready. This draft stays off the ladder until you keep it.";
  return "Ready. Weigh A against B.";
}

/** A is the current ladder résumé. B is the newest draft, or the previous published version. */
function defaultPair(
  history: ResumeVersion[],
  drafts: ResumeVersion[],
): { a: ResumeVersion | null; b: ResumeVersion | null } {
  const newest = history[history.length - 1] ?? null;
  const latestDraft = drafts[drafts.length - 1] ?? null;
  if (latestDraft) return { a: newest, b: latestDraft };
  const earlier = history.length > 1 ? history[history.length - 2] : null;
  return { a: earlier ?? newest, b: earlier ? newest : null };
}

function scoreMissing(a: ResumeVersion, b: ResumeVersion, role: JudgeRole): boolean {
  return placedRoleScore(a, role) == null || placedRoleScore(b, role) == null;
}

function LabHeader({ index, children }: { index: string; children: React.ReactNode }) {
  return (
    <SectionHeader
      index={index}
      label="A/B lab"
      title={<>Change one thing. <em className="text-clay">See if it worked.</em></>}
    >
      {children}
    </SectionHeader>
  );
}

function VersionList({
  versions,
  selectedId,
  onSelect,
  label,
  role,
  draftIds,
}: {
  versions: ResumeVersion[];
  selectedId?: string;
  onSelect: (v: ResumeVersion) => void;
  label: string;
  role: JudgeRole;
  draftIds?: ReadonlySet<string>;
}) {
  const rows = [...versions].reverse();
  const buttons = useRef<Array<HTMLButtonElement | null>>([]);
  const selectedIndex = Math.max(
    0,
    rows.findIndex((version) => version.id === selectedId),
  );
  const move = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const last = rows.length - 1;
    let next = index;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") next = index === last ? 0 : index + 1;
    else if (event.key === "ArrowUp" || event.key === "ArrowLeft") next = index === 0 ? last : index - 1;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = last;
    else return;
    event.preventDefault();
    const version = rows[next];
    if (!version) return;
    onSelect(version);
    buttons.current[next]?.focus();
  };
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="max-h-64 overflow-y-auto rounded-2xl border border-bark/15 bg-cream/40"
    >
      {rows.map((version, index) => {
        const selected = version.id === selectedId;
        const draft = draftIds?.has(version.id) ?? false;
        const score = placedRoleScore(version, role);
        const status = roleStatus(version, role);
        return (
          <button
            key={version.id}
            ref={(node) => {
              buttons.current[index] = node;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={index === selectedIndex ? 0 : -1}
            onClick={() => onSelect(version)}
            onKeyDown={(event) => move(event, index)}
            className={cn(
              "flex w-full items-center justify-between gap-3 border-b border-bark/10 px-3.5 py-2.5 text-left last:border-b-0",
              selected ? "bg-ink text-cream" : "text-ink hover:bg-white/70",
            )}
          >
            <span className="min-w-0">
              <span className="block truncate text-[0.92rem]">{version.label}</span>
              <span className={cn("font-mono text-[0.72rem]", selected ? "text-rose" : "text-taupe")}>
                {draft ? "Draft · off the ladder" : formatDate(version.uploadedAt, "long")}
              </span>
            </span>
            <span className={cn("shrink-0 font-mono text-[0.78rem]", selected ? "text-rose" : "text-olive")}>
              {draft ? "Draft" : (score ?? STATUS_LABELS[status])}
              {!draft && status === "provisional" ? " · Provisional" : null}
            </span>
          </button>
        );
      })}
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

function DraftUpload({
  busy,
  onDraft,
}: {
  busy: boolean;
  onDraft: (version: ResumeVersion) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [pending, setPending] = useState<{ file: File; suggested: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const choose = (file: File | undefined) => {
    if (!file || busy || saving) return;
    if (!isSupportedResume(file.name)) {
      setMessage(`Unsupported file type. Use ${ACCEPTED_FORMATS.join(", ")}.`);
      return;
    }
    setMessage(null);
    setPending({ file, suggested: labelFromFileName(file.name) });
  };

  const save = async (label: string) => {
    if (!pending || saving) return;
    setSaving(true);
    setMessage(null);
    try {
      const version = await uploadResume(pending.file, { label, draft: true });
      setPending(null);
      onDraft(version);
    } catch (caught) {
      setMessage(caught instanceof Error ? caught.message : "Could not save that draft.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mt-3" data-local-drop>
      <input
        ref={inputRef}
        type="file"
        name="draft"
        hidden
        accept={ACCEPTED_FORMATS.join(",")}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          choose(file);
        }}
      />
      {pending ? (
        <ResumeNameForm
          key={`${pending.file.name}:${pending.suggested}`}
          fileName={pending.file.name}
          suggested={pending.suggested}
          heading="Name this draft"
          submitLabel={saving ? "Saving…" : "Save draft"}
          busy={saving}
          onConfirm={(label) => void save(label)}
          onCancel={() => {
            if (!saving) setPending(null);
          }}
        />
      ) : (
        <button
          type="button"
          disabled={busy}
          onClick={() => inputRef.current?.click()}
          className="inline-flex min-h-11 items-center rounded-full border border-bark/20 px-4 text-[0.85rem] text-ink transition-colors hover:bg-white/70 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Upload a draft
        </button>
      )}
      {message ? (
        <p role="alert" className="mt-2 text-[0.82rem] text-clay">
          {message}
        </p>
      ) : (
        <p className="mt-2 text-[0.78rem] leading-snug text-olive">
          A draft is judged here and stays off the ladder until you keep it. The lab holds five drafts.
        </p>
      )}
    </div>
  );
}

export function Lab() {
  const { history, current, scoreView, setScoreView, major, demo, user, addVersion, removeVersion } =
    useLadder();
  const role: JudgeRole = scoreView === "major" && major ? major : "overall";
  const lenis = useLenis();
  const stageRef = useRef<HTMLDivElement>(null);

  const [aId, setAId] = useState<string | null>(null);
  const [bId, setBId] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>("setup");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<ResumeVersion[]>([]);
  const [draftBusy, setDraftBusy] = useState(false);
  const sectionIndex = useSectionIndex("lab");
  const account = user?.email ?? "";
  const [draftAccount, setDraftAccount] = useState(account);
  if (draftAccount !== account) {
    setDraftAccount(account);
    setDrafts([]);
  }

  useEffect(() => {
    if (!account || demo) return;
    let cancelled = false;
    loadDrafts()
      .then((next) => {
        if (!cancelled) setDrafts(next);
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setError(caught instanceof Error ? caught.message : "Could not load drafts.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [account, demo]);

  if (!current) return null;

  const labVersions = history;
  const draftIds = new Set(drafts.map((version) => version.id));
  const challengers = [...labVersions, ...drafts];
  const libraryIds = new Set(labVersions.map((version) => version.id));
  const fallback = defaultPair(labVersions, drafts);
  const a = labVersions.find((version) => version.id === aId) ?? fallback.a ?? current;
  const challenger =
    challengers.find((version) => version.id === bId) ?? fallback.b;
  const draftChallenger = !!challenger && draftIds.has(challenger.id);
  const sameVersion = !!challenger && challenger.id === a.id;
  const ready = !!challenger && !sameVersion;
  const scoreUnrated = !!challenger && !sameVersion && scoreMissing(a, challenger, role);
  const tieResult = sameVersion && challenger ? tiedComparison(a, challenger, role) : null;
  const storedResult =
    tieResult ??
    (demo && ready && challenger ? compareStoredScores(a, challenger, role, libraryIds) : null);
  const liveResult = matchingResult(result, a, challenger, role);
  const shownPhase = viewPhase(storedResult, phase, liveResult);
  const displayResult = viewScores(storedResult, phase, result, liveResult);

  const reset = () => {
    setPhase("setup");
    setResult(null);
    setError(null);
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
    setError(null);
    frameStage();
    if (demo) {
      const outcome = compareSampleVersions(a, challenger, role);
      if (!outcome) {
        setError(UNRATED_SCORE);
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

  const backToStage = () => {
    frameStage();
    reset();
  };

  const hint = labHint({ challenger, demo, scoreUnrated, draft: draftChallenger });

  const rememberDraft = (version: ResumeVersion) => {
    if (labVersions.some((item) => item.id === version.id)) {
      setBId(version.id);
      reset();
      return;
    }
    setDrafts((items) => (items.some((item) => item.id === version.id) ? items : [...items, version]));
    setBId(version.id);
    reset();
  };

  const keepDraft = async () => {
    if (!challenger || !draftChallenger || draftBusy) return;
    setDraftBusy(true);
    setError(null);
    try {
      const published = await addVersion(challenger);
      if (!published) return;
      setDrafts((items) => items.filter((item) => item.id !== challenger.id));
      setBId(published.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not keep that draft.");
    } finally {
      setDraftBusy(false);
    }
  };

  const discardDraft = async () => {
    if (!challenger || !draftChallenger || draftBusy) return;
    setDraftBusy(true);
    setError(null);
    try {
      await removeVersion(challenger.id);
      setDrafts((items) => items.filter((item) => item.id !== challenger.id));
      setBId(null);
      reset();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not discard that draft.");
    } finally {
      setDraftBusy(false);
    }
  };

  return (
    <section id="lab" className={SECTION}>
      <LabHeader index={sectionIndex}>
        {demo
          ? "Put your current resume on one side and the edited version on the other. Ladder weighs them head to head, on six qualities."
          : "Try a rewrite as a draft. A run judges this pair overall or for your major, without moving the ladder. Keep the draft to place it."}
      </LabHeader>

      <Reveal className="relative mt-12 overflow-hidden rounded-[36px] border border-bark/10 bg-gradient-to-b from-white/60 to-peach/40 p-5 sm:p-8 md:mt-16 md:p-10">
        <div className="grid gap-6 md:grid-cols-2 md:gap-8">
          <div className="min-w-0">
            <p className="mb-3 text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">
              A · Baseline
            </p>
            <VersionList
              label="Baseline version"
              versions={labVersions}
              role={role}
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
            <VersionList
              label="Challenger version"
              versions={challengers}
              role={role}
              selectedId={challenger?.id}
              draftIds={draftIds}
              onSelect={(v) => {
                setBId(v.id);
                reset();
              }}
            />
            {demo ? null : <DraftUpload busy={draftBusy || phase === "running"} onDraft={rememberDraft} />}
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
            pendingB={false}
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
            {storedResult || (demo && scoreUnrated) ? null : (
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
            {!demo && draftChallenger ? (
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Button type="button" disabled={draftBusy || shownPhase === "running"} onClick={() => void keepDraft()}>
                  {draftBusy ? "Saving…" : "Keep this draft"}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  disabled={draftBusy || shownPhase === "running"}
                  onClick={() => void discardDraft()}
                >
                  Discard draft
                </Button>
              </div>
            ) : null}
            {error && shownPhase !== "setup" ? (
              <p role="alert" className="max-w-md text-center text-[0.85rem] text-clay">
                {error}
              </p>
            ) : null}
            {major ? (
              <div className="flex flex-wrap items-center justify-center gap-3">
                <span className="text-[0.85rem] text-olive">Judge for</span>
                <Segmented
                  label="Score to judge"
                  size="sm"
                  options={[
                    { id: "overall" as const, label: "Overall" },
                    { id: "major" as const, label: viewTitle("major", major) },
                  ]}
                  value={scoreView}
                  onChange={(next) => {
                    setScoreView(next);
                    reset();
                  }}
                />
              </div>
            ) : null}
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
            <div className="pt-6">
              <div className="glass rounded-[32px] p-5 sm:p-8">
                <Duels result={displayResult} />
              </div>
            </div>

            {storedResult ? null : (
              <div className="mt-8 flex flex-wrap items-center justify-center gap-3 pb-1">
                <Button variant="outline" onClick={backToStage}>
                  Compare something else
                </Button>
              </div>
            )}
          </motion.div>
        ) : null}
      </AnimatePresence>

    </section>
  );
}
