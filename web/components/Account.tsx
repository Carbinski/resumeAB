"use client";

import { useState, type ReactNode } from "react";
import { login, signup } from "@/lib/api";
import { FIELDS, isFieldId, type FieldId } from "@/lib/fields";
import { useLadder } from "./LadderProvider";
import { Button } from "./ui/Button";

export const fieldClass =
  "w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.92rem] text-ink outline-none transition-colors placeholder:text-taupe focus:border-clay";

const selectClass = `${fieldClass} appearance-none pr-11 [-webkit-appearance:none] [color-scheme:light]`;

const optionClass = "bg-cream text-ink";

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
  hint,
  name,
  value,
  onChange,
  children,
}: {
  label: string;
  hint?: string;
  name: string;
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

export function ProfileFields({
  nameOnResume,
  setNameOnResume,
  company,
  setCompany,
  school,
  setSchool,
  discipline,
  setDiscipline,
  idPrefix = "",
}: {
  nameOnResume: string;
  setNameOnResume: (value: string) => void;
  company: string;
  setCompany: (value: string) => void;
  school: string;
  setSchool: (value: string) => void;
  discipline: FieldId | "";
  setDiscipline: (value: FieldId | "") => void;
  idPrefix?: string;
}) {
  const nameId = `${idPrefix}name-on-resume`;
  return (
    <div className="mt-4 grid gap-3">
      <div className="grid gap-1.5">
        <label htmlFor={nameId} className="text-[0.78rem] text-olive">
          Name as it appears on your resume
        </label>
        <p id={`${nameId}-hint`} className="text-[0.86rem] leading-relaxed text-olive">
          This name is removed from the file before scoring so the rating is about the work.
          Other people can also find you by it.
        </p>
        <input
          id={nameId}
          name="nameOnResume"
          className={fieldClass}
          value={nameOnResume}
          onChange={(event) => setNameOnResume(event.target.value)}
          autoComplete="name"
          aria-describedby={`${nameId}-hint`}
        />
      </div>
      <SelectField
        label="Major"
        name="discipline"
        hint="Required. Publishing a résumé rates it overall and on this major."
        value={discipline}
        onChange={(value) => setDiscipline(isFieldId(value) ? value : "")}
      >
        <option value="" className={optionClass}>
          Choose a major
        </option>
        {FIELDS.map((item) => (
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
          value={company}
          placeholder="Optional"
          onChange={(event) => setCompany(event.target.value)}
        />
      </label>
      <label className="grid gap-1.5 text-[0.78rem] text-olive">
        School
        <input
          className={fieldClass}
          name="school"
          value={school}
          placeholder="Optional"
          onChange={(event) => setSchool(event.target.value)}
        />
      </label>
    </div>
  );
}

export function Account() {
  const { user, offline, refresh } = useLadder();
  if (offline) {
    return (
      <section id="account" className="mx-auto max-w-[720px] scroll-mt-28 px-5 pb-8 sm:px-8">
        <p role="status" className="rounded-[32px] border border-bark/10 bg-white/40 p-5 text-clay">
          Could not load your {user ? "resumes" : "account"}. Retrying automatically.{" "}
          <button type="button" className="underline" onClick={() => void refresh()}>
            Try now
          </button>
        </p>
      </section>
    );
  }
  if (user) return null;
  return <SignupCard />;
}

function SignupCard() {
  const { refresh } = useLadder();
  const [mode, setMode] = useState<"signup" | "login">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [nameOnResume, setNameOnResume] = useState("");
  const [company, setCompany] = useState("");
  const [school, setSchool] = useState("");
  const [discipline, setDiscipline] = useState<FieldId | "">("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    if (password.length < 8) {
      setError("Use at least 8 characters.");
      return;
    }
    if (mode === "signup" && nameOnResume.trim().length < 2) {
      setError("Enter the name as it appears on your resume.");
      return;
    }
    if (mode === "signup" && !isFieldId(discipline)) {
      setError("Pick a major from the list.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const account =
        mode === "login"
          ? await login(email, password)
          : await signup({ email, password, nameOnResume, company, school, discipline });
      await refresh(account);
      setPassword("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save that account.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section id="account" className="mx-auto max-w-[720px] scroll-mt-28 px-5 pb-8 sm:px-8">
      <div className="rounded-[32px] border border-bark/10 bg-white/40 p-5 sm:p-7">
        <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">Account</p>
        <h2 className="font-display mt-2 text-[2rem] leading-none text-ink">Create an account</h2>
        <form
          className="mt-1"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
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
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
          </div>
          {mode === "signup" ? (
            <ProfileFields
              nameOnResume={nameOnResume}
              setNameOnResume={setNameOnResume}
              company={company}
              setCompany={setCompany}
              school={school}
              setSchool={setSchool}
              discipline={discipline}
              setDiscipline={setDiscipline}
            />
          ) : null}

          {error ? (
            <p role="alert" className="mt-3 text-[0.86rem] text-clay">
              {error}
            </p>
          ) : null}

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={busy}>
              {mode === "login" ? "Log in" : "Create account"}
            </Button>
          </div>
        </form>
      </div>
    </section>
  );
}
