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
  isSupportedResume,
  publishVersion,
  rateField,
  renameVersion,
  uploadResume,
} from "@/lib/api";
import { ACCEPTED_FORMATS } from "@/lib/brand";
import { isFieldId, type FieldId } from "@/lib/fields";
import { createHistoryReader } from "@/lib/history";
import { labelFromFileName } from "@/lib/labels";
import { applyRetry, needsPoll, type JudgeRole, type ScoreView } from "@/lib/ratings";
import { SAMPLE_HISTORY } from "@/lib/sampleHistory";
import type { Account, ResumeVersion } from "@/lib/types";

export type UploadStatus =
  | { phase: "idle" }
  | { phase: "naming"; fileName: string; suggested: string }
  | { phase: "processing"; fileName: string; label: string }
  | { phase: "saved"; id: string }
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
  major: FieldId | "";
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
  refresh: (account?: Account) => Promise<void>;
  retryScore: (id: string, role: JudgeRole) => Promise<void>;
  retries: Record<string, { busy: boolean; error?: string }>;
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

function upsertVersion(items: ResumeVersion[], version: ResumeVersion): ResumeVersion[] {
  if (!items.some((item) => item.id === version.id)) return [...items, version];
  return items.map((item) => (item.id === version.id ? version : item));
}

export function LadderProvider({
  initialHistory,
  initialUser,
  offline: initialOffline,
  children,
}: {
  initialHistory: ResumeVersion[];
  initialUser: Account | null;
  offline: boolean;
  children: ReactNode;
}) {
  const [liveHistory, setLiveHistory] = useState(initialHistory);
  const [user, setUser] = useState(initialUser);
  const [offline, setOffline] = useState(initialOffline);
  const [selectedView, setScoreView] = useState<ScoreView>("overall");
  const [upload, setUpload] = useState<UploadStatus>({ phase: "idle" });
  const [retries, setRetries] = useState<LadderState["retries"]>({});
  useOpenOnTimeline(offline && !liveHistory.length ? undefined : user?.email);
  const pendingFile = useRef<File | null>(null);
  const confirming = useRef(false);
  const session = useRef(0);
  const clearSession = useCallback(() => {
    session.current++;
    pendingFile.current = null;
    setUser(null);
    setLiveHistory([]);
    setUpload({ phase: "idle" });
    setScoreView("overall");
    setRetries({});
    setOffline(false);
  }, []);

  const [reader] = useState(createHistoryReader);
  useEffect(() => reader.invalidate, [reader]);
  const refresh = useCallback((account?: Account) => {
    return reader.refresh(account ?? user, (next) => {
      setOffline(next.offline);
      if (!next.offline && !next.user) {
        clearSession();
        return;
      }
      setUser((known) => known ?? next.user);
      // Keep the last good history through transient failures.
      if (next.offline) return;
      setLiveHistory(next.history);
      setUpload((state) =>
        state.phase === "saved" && !next.history.some((v) => v.id === state.id)
          ? { phase: "idle" }
          : state,
      );
    });
  }, [reader, user, clearSession]);

  const hasLiveVersion = liveHistory.length > 0;
  const demo = user == null && !offline;
  const history = demo ? SAMPLE_HISTORY : liveHistory;
  const current = history.length > 0 ? history[history.length - 1] : null;
  const major = isFieldId(user?.discipline)
    ? user.discipline
    : isFieldId(current?.discipline)
      ? current.discipline
      : "";
  const scoreView = major ? selectedView : "overall";
  const polling = offline || (!demo && liveHistory.some(needsPoll));
  useEffect(() => {
    if (!polling) return;
    let stopped = false;
    const delay = offline ? 5000 : 2000;
    async function poll() {
      await refresh();
      if (!stopped) timer = window.setTimeout(poll, delay);
    }
    let timer = window.setTimeout(poll, delay);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [polling, offline, refresh]);

  const requireAccount = useCallback(() => {
    if (user) return true;
    setUpload({
      phase: "error",
      message: offline ? "Could not load your account." : "Create an account before uploading.",
    });
    document.getElementById("account")?.scrollIntoView({ behavior: "smooth" });
    return false;
  }, [user, offline]);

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
      const started = session.current;
      try {
        const version = await uploadResume(file, { label: name });
        if (started !== session.current) return null;
        reader.invalidate();
        pendingFile.current = null;
        setLiveHistory((items) => upsertVersion(items, version));
        setUpload({ phase: "saved", id: version.id });
        return version;
      } catch (error) {
        if (started !== session.current) return null;
        pendingFile.current = null;
        setUpload({ phase: "error", message: messageFrom(error, "Something went wrong.") });
        await refresh();
        return null;
      } finally {
        confirming.current = false;
      }
    },
    [reader, refresh, requireAccount],
  );

  const cancelNaming = useCallback(() => {
    pendingFile.current = null;
    setUpload({ phase: "idle" });
  }, []);

  const removeVersion = useCallback(async (id: string) => {
    const started = session.current;
    await deleteVersion(id);
    if (started !== session.current) return;
    reader.invalidate();
    setLiveHistory((items) => items.filter((item) => item.id !== id));
    setUpload((state) =>
      state.phase === "saved" && state.id === id ? { phase: "idle" } : state,
    );
  }, [reader]);

  const renameResume = useCallback(async (id: string, label: string) => {
    const started = session.current;
    const version = await renameVersion(id, label);
    if (started !== session.current) return;
    reader.invalidate();
    setLiveHistory((items) =>
      items.map((item) => (item.id === id ? { ...item, label: version.label } : item)),
    );
  }, [reader]);

  const addVersion = useCallback(async (version: ResumeVersion) => {
    const started = session.current;
    const published = await publishVersion(version.id);
    if (started !== session.current) return null;
    reader.invalidate();
    setLiveHistory((items) => upsertVersion(items, published));
    return published;
  }, [reader]);

  const retryScore = useCallback(async (id: string, role: JudgeRole) => {
    const key = `${id}:${role}`;
    if (!user || retries[key]?.busy) return;
    const started = session.current;
    setRetries((runs) => ({ ...runs, [key]: { busy: true } }));
    try {
      const version = await rateField(id, role);
      if (started !== session.current) return;
      reader.invalidate();
      setLiveHistory((items) => items.map((item) => applyRetry(item, version, role)));
      setRetries((runs) => ({ ...runs, [key]: { busy: false } }));
    } catch (error) {
      if (started !== session.current) return;
      const message = messageFrom(error, "Could not rate this resume.");
      setRetries((runs) => ({ ...runs, [key]: { busy: false, error: message } }));
      await refresh();
    }
  }, [reader, refresh, retries, user]);

  const resetUpload = useCallback(() => {
    pendingFile.current = null;
    setUpload({ phase: "idle" });
  }, []);
  const signOut = useCallback(() => {
    reader.invalidate();
    clearSession();
  }, [reader, clearSession]);

  const inputRef = useRef<HTMLInputElement>(null);
  const pickFile = useCallback(() => {
    if (!requireAccount()) return;
    inputRef.current?.click();
  }, [requireAccount]);

  const value = useMemo<LadderState>(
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
      retries,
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
      retries,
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
        aria-label="Resume file"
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
