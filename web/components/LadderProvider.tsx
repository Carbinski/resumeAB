"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useLenis } from "lenis/react";
import { useReducedMotion } from "motion/react";
import {
  deleteVersion,
  getHistory,
  isSupportedResume,
  publishVersion,
  rateField,
  renameVersion,
  uploadResume,
} from "@/lib/api";
import { ACCEPTED_FORMATS } from "@/lib/brand";
import { isFieldId, type FieldId } from "@/lib/fields";
import { labelFromFileName } from "@/lib/labels";
import { type ScoreView } from "@/lib/ratings";
import { SAMPLE_HISTORY } from "@/lib/sampleHistory";
import type { Account, ResumeVersion } from "@/lib/types";

export type UploadStatus =
  | { phase: "idle" }
  | { phase: "naming"; fileName: string; suggested: string }
  | { phase: "processing"; fileName: string; label: string }
  | { phase: "done"; version: ResumeVersion; delta: number }
  | { phase: "error"; message: string };

interface LadderState {
  history: ResumeVersion[];
  current: ResumeVersion | null;
  user: Account | null;
  offline: boolean;
  /** Overall, or the account's major. */
  scoreView: ScoreView;
  setScoreView: (view: ScoreView) => void;
  /** The account major, or the sample résumé's major when nobody is signed in. */
  major: FieldId;
  setUser: (user: Account | null) => void;
  upload: UploadStatus;
  proposeFile: (file: File) => void;
  confirmName: (label: string) => Promise<ResumeVersion | null>;
  cancelNaming: () => void;
  removeVersion: (id: string) => Promise<void>;
  /** Changes the name shown for one uploaded résumé. The score stays put. */
  renameResume: (id: string, label: string) => Promise<void>;
  /** Publishes a stored draft onto the ladder. */
  addVersion: (version: ResumeVersion) => Promise<ResumeVersion | null>;
  resetUpload: () => void;
  pickFile: () => void;
  refresh: () => Promise<void>;
  /** Restarts overall, or the account major, on the latest résumé. */
  retryScore: () => Promise<void>;
  scoreRun: boolean;
  signOut: () => void;
  hasLiveVersion: boolean;
  /** Sample history is the page while nobody is signed in. */
  demo: boolean;
}

const Ctx = createContext<LadderState | null>(null);

export function useLadder(): LadderState {
  const value = useContext(Ctx);
  if (!value) throw new Error("useLadder must be used inside <LadderProvider>");
  return value;
}

const KEEP_HASH = new Set(["#people", "#lab", "#rating"]);

function needsPoll(version: ResumeVersion): boolean {
  const runs = [version.standing, version.overallStanding];
  if (runs.some((run) => run?.status === "placing" || run?.status === "provisional")) return true;
  return Object.values(version.fields).some(
    (run) => run?.status === "placing" || run?.status === "provisional",
  );
}

function useOpenOnTimeline(email: string | undefined) {
  const lenis = useLenis();
  const reduce = useReducedMotion();
  const doneFor = useRef<string | null>(null);

  useEffect(() => {
    if (!email) {
      doneFor.current = null;
      return;
    }
    if (doneFor.current === email) return;
    if (KEEP_HASH.has(window.location.hash)) {
      doneFor.current = email;
      return;
    }
    if (reduce == null) return;
    const node = document.getElementById("rating");
    if (!node) return;
    if (reduce) {
      doneFor.current = email;
      node.scrollIntoView({ behavior: "smooth" });
      return;
    }
    if (!lenis) return;
    doneFor.current = email;
    lenis.scrollTo("#rating");
  }, [email, lenis, reduce]);
}

function messageFrom(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function appendIfNew(items: ResumeVersion[], version: ResumeVersion): ResumeVersion[] {
  return items.some((item) => item.id === version.id) ? items : [...items, version];
}

function replaceVersion(items: ResumeVersion[], version: ResumeVersion): ResumeVersion[] {
  return items.map((item) => (item.id === version.id ? version : item));
}

/** Keep a name that was just saved when an older history response arrives. */
function withPendingNames(next: ResumeVersion[], pending: Map<string, string>): ResumeVersion[] {
  if (pending.size === 0) return next;
  const ids = new Set(next.map((version) => version.id));
  for (const id of pending.keys()) {
    if (!ids.has(id)) pending.delete(id);
  }
  return next.map((version) => {
    const label = pending.get(version.id);
    if (label == null) return version;
    if (version.label === label) {
      pending.delete(version.id);
      return version;
    }
    return { ...version, label };
  });
}

function upsertVersion(items: ResumeVersion[], version: ResumeVersion): ResumeVersion[] {
  return items.some((item) => item.id === version.id) ? replaceVersion(items, version) : [...items, version];
}

function refreshedUpload(state: UploadStatus, next: ResumeVersion[]): UploadStatus {
  if (state.phase !== "done") return state;
  const updated = next.find((version) => version.id === state.version.id);
  if (!updated) return state;
  const index = next.findIndex((version) => version.id === updated.id);
  const previous = index > 0 ? next[index - 1] : undefined;
  return {
    phase: "done",
    version: updated,
    delta: previous ? updated.ratings.overall - previous.ratings.overall : state.delta,
  };
}

export function LadderProvider({
  initialHistory,
  initialUser,
  offline,
  children,
}: {
  initialHistory: ResumeVersion[];
  initialUser: Account | null;
  offline: boolean;
  children: ReactNode;
}) {
  const [liveHistory, setLiveHistory] = useState(initialHistory);
  const [user, setUser] = useState(initialUser);
  const [scoreView, setScoreView] = useState<ScoreView>("overall");
  const [upload, setUpload] = useState<UploadStatus>({ phase: "idle" });
  const [scoreRun, setScoreRun] = useState(false);
  useOpenOnTimeline(user?.email);
  const pendingFile = useRef<File | null>(null);
  const confirming = useRef(false);
  const removedIds = useRef(new Set<string>());
  const pendingNames = useRef(new Map<string, string>());

  const withoutRemoved = useCallback((next: ResumeVersion[]) => {
    const hidden = removedIds.current;
    if (hidden.size === 0) return next;
    return next.filter((version) => !hidden.has(version.id));
  }, []);

  const applyServerHistory = useCallback(
    (next: ResumeVersion[]) => withPendingNames(withoutRemoved(next), pendingNames.current),
    [withoutRemoved],
  );

  const hasLiveVersion = liveHistory.length > 0;
  const demo = user == null;
  const history = demo ? SAMPLE_HISTORY : liveHistory;
  const current = history.length > 0 ? history[history.length - 1] : null;
  const major: FieldId = isFieldId(user?.discipline)
    ? user.discipline
    : isFieldId(current?.discipline)
      ? current.discipline
      : "software";

  const refresh = useCallback(async () => {
    setLiveHistory(applyServerHistory(await getHistory()));
  }, [applyServerHistory]);

  useEffect(() => {
    if (demo || !liveHistory.some(needsPoll)) return;
    const timer = setInterval(() => {
      void getHistory()
        .then((next) => {
          const visible = applyServerHistory(next);
          setLiveHistory(visible);
          setUpload((state) => refreshedUpload(state, visible));
        })
        .catch(() => undefined);
    }, 2000);
    return () => clearInterval(timer);
  }, [demo, liveHistory, applyServerHistory]);

  const requireAccount = useCallback(() => {
    if (user) return true;
    setUpload({ phase: "error", message: "Create an account before uploading." });
    document.getElementById("account")?.scrollIntoView({ behavior: "smooth" });
    return false;
  }, [user]);

  const proposeFile = useCallback(
    (file: File) => {
      if (!requireAccount()) return;
      if (upload.phase === "processing") return;
      if (!isSupportedResume(file.name)) {
        pendingFile.current = null;
        setUpload({
          phase: "error",
          message: `Unsupported file type. Use ${ACCEPTED_FORMATS.join(", ")}.`,
        });
        return;
      }
      pendingFile.current = file;
      setUpload({
        phase: "naming",
        fileName: file.name,
        suggested: labelFromFileName(file.name),
      });
    },
    [requireAccount, upload.phase],
  );

  const confirmName = useCallback(
    async (label: string) => {
      const file = pendingFile.current;
      const name = label.trim();
      if (!file || !name || confirming.current) return null;
      if (!requireAccount()) return null;
      confirming.current = true;
      setUpload({ phase: "processing", fileName: file.name, label: name });
      const baseline = current;
      try {
        const version = await uploadResume(file, { label: name });
        pendingFile.current = null;
        setLiveHistory((items) => appendIfNew(items, version));
        setUpload({
          phase: "done",
          version,
          delta: baseline ? version.ratings.overall - baseline.ratings.overall : 0,
        });
        return version;
      } catch (error) {
        pendingFile.current = null;
        setUpload({ phase: "error", message: messageFrom(error, "Something went wrong.") });
        try {
          setLiveHistory(applyServerHistory(await getHistory()));
        } catch {
          // The dropzone already shows the upload error.
        }
        return null;
      } finally {
        confirming.current = false;
      }
    },
    [applyServerHistory, current, requireAccount],
  );

  const cancelNaming = useCallback(() => {
    pendingFile.current = null;
    setUpload({ phase: "idle" });
  }, []);

  const removeVersion = useCallback(async (id: string) => {
    await deleteVersion(id);
    removedIds.current.add(id);
    pendingNames.current.delete(id);
    setLiveHistory((items) => items.filter((item) => item.id !== id));
    setUpload((state) =>
      state.phase === "done" && state.version.id === id ? { phase: "idle" } : state,
    );
  }, []);

  const renameResume = useCallback(async (id: string, label: string) => {
    const version = await renameVersion(id, label);
    pendingNames.current.set(id, version.label);
    setLiveHistory((items) => replaceVersion(items, version));
    setUpload((state) =>
      state.phase === "done" && state.version.id === id ? { ...state, version } : state,
    );
  }, []);

  const addVersion = useCallback(async (version: ResumeVersion) => {
    const published = await publishVersion(version.id);
    setLiveHistory((items) => upsertVersion(items, published));
    return published;
  }, []);

  const retryScore = useCallback(async () => {
    const latest = current;
    if (!latest) return;
    const target = scoreView === "overall" ? "overall" : major;
    setScoreRun(true);
    try {
      const version = await rateField(latest.id, target);
      setLiveHistory((items) => replaceVersion(items, version));
    } catch (error) {
      setUpload({ phase: "error", message: messageFrom(error, "Could not rate this resume.") });
    } finally {
      setScoreRun(false);
    }
  }, [current, major, scoreView]);

  const resetUpload = useCallback(() => {
    pendingFile.current = null;
    setUpload({ phase: "idle" });
  }, []);
  const signOut = useCallback(() => {
    pendingFile.current = null;
    removedIds.current.clear();
    pendingNames.current.clear();
    setUser(null);
    setLiveHistory([]);
    setUpload({ phase: "idle" });
  }, []);

  const inputRef = useRef<HTMLInputElement>(null);
  const pickFile = useCallback(() => {
    if (!requireAccount()) return;
    inputRef.current?.click();
  }, [requireAccount]);

  const value = useMemo(
    () => ({
      history,
      current,
      user,
      offline,
      scoreView,
      setScoreView,
      major,
      setUser,
      upload,
      proposeFile,
      confirmName,
      cancelNaming,
      removeVersion,
      renameResume,
      addVersion,
      resetUpload,
      pickFile,
      refresh,
      retryScore,
      scoreRun,
      signOut,
      hasLiveVersion,
      demo,
    }),
    [
      history,
      current,
      user,
      offline,
      scoreView,
      major,
      upload,
      proposeFile,
      confirmName,
      cancelNaming,
      removeVersion,
      renameResume,
      addVersion,
      resetUpload,
      pickFile,
      refresh,
      retryScore,
      scoreRun,
      signOut,
      hasLiveVersion,
      demo,
    ],
  );

  return (
    <Ctx.Provider value={value}>
      {children}
      <input
        ref={inputRef}
        type="file"
        name="resume"
        hidden
        accept={ACCEPTED_FORMATS.join(",")}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) proposeFile(file);
        }}
      />
    </Ctx.Provider>
  );
}
