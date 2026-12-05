"use client";

import { useState, type ReactNode } from "react";
import { deleteAccount, login, logout, signup, updateProfile } from "@/lib/api";
import { FOCUSES, INDUSTRIES, LEVELS, suggestedFocus, type FocusId, type LevelId } from "@/lib/cohort";
import type { Account as Profile } from "@/lib/types";
import { useLadder } from "./LadderProvider";
import { Button } from "./ui/Button";

const fieldClass =
  "w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.92rem] text-ink outline-none transition-colors placeholder:text-taupe focus:border-clay";

const selectClass = `${fieldClass} appearance-none pr-11 [-webkit-appearance:none] [color-scheme:light]`;

const optionClass = "bg-cream text-ink";

function isCurrentIndustry(id: string): boolean {
  return INDUSTRIES.some((item) => item.id === id);
}

function retiredIndustryLabel(id: string): string {
  if (!id) return "Choose an industry";
  return id.charAt(0).toUpperCase() + id.slice(1);
}

function profileFrom(user: Profile | null) {
  const industry = user?.industry ?? "software";
  return {
    nameOnResume: user?.nameOnResume ?? "",
    level: user?.level ?? "intern",
    industry,
    company: user?.company ?? "",
    focus: user?.focus ?? suggestedFocus(industry),
    focusTouched: user != null,
  };
}

function Chevron() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      className="pointer-events-none absolute top-1/2 right-4 size-4 -translate-y-1/2 text-olive"
      fill="none"
    >
      <path
        d="M5 7.5 10 12.5 15 7.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function SelectField({
  label,
  name,
  hint,
  value,
  onChange,
  children,
}: {
  label: string;
  name: string;
  hint?: string;
  value: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <label className="grid gap-1.5 text-[0.78rem] text-olive">
      {label}
      {hint ? <span className="text-[0.86rem] leading-relaxed">{hint}</span> : null}
      <span className="relative block">
        <select name={name} className={selectClass} value={value} onChange={(event) => onChange(event.target.value)}>
          {children}
        </select>
        <Chevron />
      </span>
    </label>
  );
}

export function Account() {
  const { user, setUser, offline, refresh, signOut, demo } = useLadder();
  const [mode, setMode] = useState<"signup" | "login">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const initial = profileFrom(user);
  const [nameOnResume, setNameOnResume] = useState(initial.nameOnResume);
  const [level, setLevel] = useState<LevelId>(initial.level);
  const [industry, setIndustry] = useState(initial.industry);
  const [company, setCompany] = useState(initial.company);
  const [focus, setFocus] = useState<FocusId | "">(initial.focus);
  const [focusTouched, setFocusTouched] = useState(initial.focusTouched);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [loadedUser, setLoadedUser] = useState(user);
  if (loadedUser !== user) {
    const next = profileFrom(user);
    setLoadedUser(user);
    setNameOnResume(next.nameOnResume);
    setLevel(next.level);
    setIndustry(next.industry);
    setCompany(next.company);
    setFocus(next.focus);
    setFocusTouched(next.focusTouched);
    setConfirmDelete(false);
  }

  const blockDemo = (message: string) => {
    if (!demo) return false;
    setError(message);
    return true;
  };

  const run = async (action: () => Promise<void>, fallback: string) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : fallback);
    } finally {
      setBusy(false);
    }
  };

  const submit = async () => {
    if (
      blockDemo(
        mode === "login"
          ? "Leave sample history before logging in."
          : "Leave sample history before creating an account.",
      )
    ) {
      return;
    }
    if (password.length < 8) {
      setError("Use at least 8 characters.");
      return;
    }
    if (mode === "signup" && nameOnResume.trim().length < 2) {
      setError("Enter the name as it appears on your resume.");
      return;
    }
    if (mode === "signup" && !isCurrentIndustry(industry)) {
      setError("Pick an industry from the list.");
      return;
    }
    await run(async () => {
      const account =
        mode === "login"
          ? await login(email, password)
          : await signup({ email, password, nameOnResume, level, industry, company, focus });
      setUser(account);
      setPassword("");
      await refresh();
    }, "Could not save that account.");
  };

  const saveProfile = async () => {
    if (blockDemo("Leave sample history before changing your account.")) return;
    if (!isCurrentIndustry(industry)) {
      setError("Pick an industry from the list.");
      return;
    }
    await run(async () => {
      setUser(await updateProfile({ nameOnResume, level, industry, company, focus }));
    }, "Could not update your profile.");
  };

  const remove = async () => {
    if (blockDemo("Leave sample history before deleting an account.")) return;
    await run(async () => {
      await deleteAccount();
      signOut();
      setConfirmDelete(false);
    }, "Could not delete the account.");
  };

  const profileFields = {
    nameOnResume,
    setNameOnResume,
    level,
    setLevel,
    industry,
    setIndustry,
    company,
    setCompany,
    focus,
    setFocus,
    chooseFocus: (value: FocusId | "") => {
      setFocusTouched(true);
      setFocus(value);
    },
    suggestFocus: !focusTouched,
  };

  return (
    <section id="account" className="mx-auto max-w-[720px] scroll-mt-28 px-5 pb-8 sm:px-8">
      <div className="rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-7">
        <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">Account</p>
        <h2 className="font-display mt-2 text-[2rem] leading-none text-ink">
          {user ? "Your profile" : "Create an account"}
        </h2>
        {user ? (
          <p className="mt-3 text-[0.9rem] leading-relaxed text-olive">
            Level, industry, and company are copied onto the next upload. A résumé
            already stored keeps the profile it was placed with. Focus is your degree
            family and chooses the tracks you see.
          </p>
        ) : null}
        {offline ? (
          <p className="mt-3 text-[0.86rem] text-clay" role="status">
            The rating service is not running.
          </p>
        ) : null}
        {demo ? (
          <p className="mt-3 text-[0.86rem] text-olive" role="status">
            Sample history. Creating an account, logging in, and deleting stay off until you leave it.
          </p>
        ) : null}

        <form
          className="mt-1"
          onSubmit={(event) => {
            event.preventDefault();
            if (user) void saveProfile();
            else void submit();
          }}
        >
        {user ? (
          <ProfileFields {...profileFields} />
        ) : (
          <>
            <div className="mt-5 flex gap-2">
              {(["signup", "login"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setMode(item)}
                  className={`inline-flex min-h-11 items-center rounded-full px-4 text-[0.85rem] ${
                    mode === item ? "bg-ink text-cream" : "text-olive"
                  }`}
                >
                  {item === "signup" ? "Sign up" : "Log in"}
                </button>
              ))}
            </div>
            <div className="mt-4 grid gap-3">
              <label className="grid gap-1.5 text-[0.78rem] text-olive">
                Email
                <input
                  className={fieldClass}
                  type="email"
                  name="email"
                  required
                  maxLength={254}
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </label>
              <label className="grid gap-1.5 text-[0.78rem] text-olive">
                Password
                <input
                  className={fieldClass}
                  type="password"
                  name="password"
                  required
                  minLength={8}
                  maxLength={200}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  placeholder={mode === "signup" ? "At least 8 characters" : undefined}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
              </label>
            </div>
            {mode === "signup" ? (
              <ProfileFields {...profileFields} />
            ) : null}
          </>
        )}

        {error ? (
          <p role="alert" className="mt-3 text-[0.86rem] text-clay">
            {error}
          </p>
        ) : null}

        <div className="mt-5 flex flex-wrap items-center gap-3">
          {user ? (
            <>
              <Button type="submit" disabled={busy}>
                Save profile
              </Button>
              <button
                type="button"
                className="text-[0.85rem] text-olive underline decoration-bark/25 underline-offset-4"
                disabled={busy}
                onClick={() => {
                  if (blockDemo("Leave sample history before logging out.")) return;
                  void run(async () => {
                    await logout();
                    signOut();
                  }, "Could not log out.");
                }}
              >
                Log out
              </button>
              {confirmDelete ? (
                <Button type="button" variant="outline" disabled={busy} onClick={() => void remove()}>
                  Confirm delete
                </Button>
              ) : (
                <button
                  type="button"
                  className="text-[0.85rem] text-taupe"
                  onClick={() => setConfirmDelete(true)}
                >
                  Delete account
                </button>
              )}
            </>
          ) : (
            <Button type="submit" disabled={busy}>
              {mode === "login" ? "Log in" : "Create account"}
            </Button>
          )}
          {user ? <span className="font-mono text-[0.72rem] text-taupe">{user.email}</span> : null}
        </div>
        </form>
      </div>
    </section>
  );
}

function ProfileFields({
  nameOnResume,
  setNameOnResume,
  level,
  setLevel,
  industry,
  setIndustry,
  company,
  setCompany,
  focus,
  setFocus,
  chooseFocus,
  suggestFocus,
}: {
  nameOnResume: string;
  setNameOnResume: (value: string) => void;
  level: LevelId;
  setLevel: (value: LevelId) => void;
  industry: string;
  setIndustry: (value: string) => void;
  company: string;
  setCompany: (value: string) => void;
  focus: FocusId | "";
  setFocus: (value: FocusId | "") => void;
  chooseFocus: (value: FocusId | "") => void;
  suggestFocus: boolean;
}) {
  return (
    <div className="mt-4 grid gap-3">
      <div className="grid gap-1.5">
        <label htmlFor="name-on-resume" className="text-[0.78rem] text-olive">
          Name as it appears on your resume
        </label>
        <p id="name-on-resume-hint" className="text-[0.86rem] leading-relaxed text-olive">
          This name is removed from the file before scoring so the rating is about the work.
        </p>
        <input
          id="name-on-resume"
          name="nameOnResume"
          className={fieldClass}
          value={nameOnResume}
          onChange={(event) => setNameOnResume(event.target.value)}
          autoComplete="name"
          aria-describedby="name-on-resume-hint"
        />
      </div>
      <div className="flex gap-2">
        {LEVELS.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={level === item.id}
            onClick={() => setLevel(item.id)}
            className={`inline-flex min-h-11 items-center rounded-full border px-4 text-[0.85rem] ${
              level === item.id ? "border-ink bg-ink text-cream" : "border-bark/20 text-olive"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>
      <SelectField
        label="Industry"
        name="industry"
        value={industry}
        onChange={(next) => {
          setIndustry(next);
          if (suggestFocus) setFocus(suggestedFocus(next));
        }}
      >
        {isCurrentIndustry(industry) ? null : (
          <option value={industry} disabled className={optionClass}>
            {retiredIndustryLabel(industry)}
          </option>
        )}
        {INDUSTRIES.map((item) => (
          <option key={item.id} value={item.id} className={optionClass}>
            {item.label}
          </option>
        ))}
      </SelectField>
      <SelectField
        label="Focus"
        name="focus"
        hint="Degree family. It chooses the tracks and can differ from the industry."
        value={focus}
        onChange={(value) => chooseFocus(value as FocusId | "")}
      >
        <option value="" className={optionClass}>
          Choose a focus
        </option>
        {FOCUSES.map((item) => (
          <option key={item.id} value={item.id} className={optionClass}>
            {item.label}
          </option>
        ))}
      </SelectField>
      <label className="grid gap-1.5 text-[0.78rem] text-olive">
        Most recent company
        <input
          className={fieldClass}
          name="company"
          autoComplete="organization"
          value={company}
          placeholder="Optional"
          onChange={(event) => setCompany(event.target.value)}
        />
      </label>
    </div>
  );
}
