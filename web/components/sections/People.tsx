"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import {
  acceptConnection,
  declineConnection,
  loadConnections,
  loadPrestige,
  removeConnection,
  requestConnection,
  searchPeople,
} from "@/lib/api";
import { jobPrestige, prestigeKey } from "@/lib/employers";
import { FIELD_IDS, fieldLabel, isFieldId, type FieldId } from "@/lib/fields";
import { SAMPLE_FRIENDS, SAMPLE_PRESTIGE, isExamplePerson } from "@/lib/sampleFriends";
import type { Account, ConnectionLists, DisciplineScore, PersonCard, ResumeVersion } from "@/lib/types";
import { cn } from "@/lib/cn";
import { useLadder } from "../LadderProvider";
import { Button } from "../ui/Button";
import { SectionHeader } from "../ui/SectionHeader";
import { FriendsPlot, type PlotPoint } from "./FriendsPlot";
import { useSectionIndex } from "./sectionIndex";

const emptyLists: ConnectionLists = { incoming: [], outgoing: [], connected: [] };

function matchingExamples(query: string): PersonCard[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return [...SAMPLE_FRIENDS];
  return SAMPLE_FRIENDS.filter((person) => {
    const company = person.company?.toLowerCase() ?? "";
    const school = person.school?.toLowerCase() ?? "";
    return (
      person.name.toLowerCase().includes(needle) || company.includes(needle) || school.includes(needle)
    );
  });
}

type PeopleView = "overall" | FieldId;

const PAGE_SIZE = 5;

/** A placed Elo. Missing, unrated, and unavailable scores do not count. */
function placedScore(person: PersonCard, id: FieldId): DisciplineScore | null {
  const score = person.scores?.find((item) => item.id === id);
  if (!score || score.elo == null) return null;
  if (score.status !== "rated" && score.status !== "provisional") return null;
  return score;
}

/** Their major uses the major on that account. A chosen major uses that ladder. */
function majorScore(person: PersonCard, view: PeopleView): DisciplineScore | null {
  if (view === "overall") {
    return isFieldId(person.discipline) ? placedScore(person, person.discipline) : null;
  }
  return placedScore(person, view);
}

function scoreLine(person: PersonCard, view: PeopleView): string {
  if (!person.scores) return "Scores stay private until you connect";
  const score = majorScore(person, view);
  const label = score
    ? score.label
    : view === "overall"
      ? fieldLabel(person.discipline)
      : fieldLabel(view);
  if (!score || score.elo == null) return `${label}: Not rated`;
  const value = score.status === "provisional" ? `${score.elo} · provisional` : String(score.elo);
  return `${label}: ${value}`;
}

function placedCount(people: readonly PersonCard[], view: PeopleView): number {
  return people.reduce((count, person) => count + (majorScore(person, view) ? 1 : 0), 0);
}

/** The signed-in major once, then the rest in field order. */
function majorChoices(userMajor: FieldId | ""): FieldId[] {
  if (!isFieldId(userMajor)) return [...FIELD_IDS];
  return [userMajor, ...FIELD_IDS.filter((id) => id !== userMajor)];
}

function MajorChevron({ open }: { open: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 20 20"
      className={cn("size-4 shrink-0 text-olive transition-transform duration-200", open && "rotate-180")}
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

function MajorFilter({
  view,
  onChange,
  people,
  userMajor = "",
}: {
  view: PeopleView;
  onChange: (view: PeopleView) => void;
  people: readonly PersonCard[];
  userMajor?: FieldId | "";
}) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const selectedRef = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const label = view === "overall" ? "Their major" : fieldLabel(view);

  useEffect(() => {
    if (!open) return;
    selectedRef.current?.focus();
    const close = (event: PointerEvent) => {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      triggerRef.current?.focus();
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const choose = (next: PeopleView) => {
    onChange(next);
    setOpen(false);
    triggerRef.current?.focus();
  };

  const move = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const buttons = [...event.currentTarget.querySelectorAll<HTMLButtonElement>("[role='menuitemradio']")];
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const step = event.key === "ArrowDown" ? 1 : -1;
    const next = index < 0 ? 0 : (index + step + buttons.length) % buttons.length;
    buttons[next]?.focus();
  };

  const options: { id: PeopleView; label: string; note?: string; yours?: boolean }[] = [
    {
      id: "overall",
      label: "Their major",
      note: "Score in the major on their account",
    },
    ...majorChoices(userMajor).map((id) => ({
      id,
      label: fieldLabel(id),
      yours: id === userMajor,
    })),
  ];

  return (
    <div ref={wrapRef} className="relative">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[0.78rem] text-olive">Major</span>
        {view === "overall" ? null : (
          <button
            type="button"
            className="text-[0.78rem] text-olive transition-colors hover:text-ink"
            onClick={() => {
              onChange("overall");
              setOpen(false);
            }}
          >
            Clear
          </button>
        )}
      </div>
      <button
        ref={triggerRef}
        type="button"
        className={cn(
          "mt-1.5 flex w-full items-center justify-between gap-3 rounded-2xl border bg-cream/70 px-4 py-3 text-left text-[0.95rem] text-ink outline-none",
          open ? "border-clay" : "border-bark/15",
        )}
        aria-label={`Major, ${label}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((value) => !value)}
      >
        <span className="min-w-0 truncate">{label}</span>
        <MajorChevron open={open} />
      </button>
      {open ? (
        <div
          id={menuId}
          role="menu"
          aria-label="Major"
          onKeyDown={move}
          className="absolute right-0 z-20 mt-2 max-h-[min(32rem,70vh)] w-full overflow-y-auto rounded-2xl border border-bark/10 bg-cream p-1.5 shadow-[0_16px_40px_-24px_rgba(42,34,28,0.45)]"
        >
          {options.map((option, index) => {
            const selected = option.id === view;
            const count = placedCount(people, option.id);
            const quiet = count === 0 && !selected;
            return (
              <div key={option.id}>
                {index === 1 ? <div className="my-1 h-px bg-bark/10" role="separator" /> : null}
                <button
                  ref={selected ? selectedRef : undefined}
                  type="button"
                  role="menuitemradio"
                  aria-checked={selected}
                  className={cn("w-full rounded-xl px-3 py-2 text-left hover:bg-white/70", selected && "bg-white/80")}
                  onClick={() => choose(option.id)}
                >
                  <span className="flex items-baseline justify-between gap-3">
                    <span className={cn("min-w-0", quiet ? "text-olive" : "text-ink")}>
                      <span className="text-[0.92rem]">{option.label}</span>
                      {option.yours ? (
                        <span className="ml-2 font-mono text-[0.68rem] uppercase tracking-[0.14em] text-taupe">
                          Yours
                        </span>
                      ) : null}
                    </span>
                    <span className={cn("shrink-0 font-mono text-[0.72rem]", quiet ? "text-olive" : "text-taupe")}>
                      {count}
                    </span>
                  </span>
                  {option.note ? (
                    <span className="mt-1 block text-[0.78rem] leading-snug text-olive">{option.note}</span>
                  ) : null}
                </button>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

function PeopleToolbar({
  query,
  onQuery,
  view,
  onView,
  people,
  userMajor = "",
  searchLabel = "Search connections",
  placeholder = "Name on their résumé",
}: {
  query: string;
  onQuery: (value: string) => void;
  view: PeopleView;
  onView: (view: PeopleView) => void;
  people: readonly PersonCard[];
  userMajor?: FieldId | "";
  searchLabel?: string;
  placeholder?: string;
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(16rem,20rem)] sm:items-end">
      <label className="block text-[0.78rem] text-olive">
        {searchLabel}
        <input
          className="mt-1.5 w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.95rem] text-ink outline-none placeholder:text-taupe focus:border-clay"
          value={query}
          onChange={(event) => onQuery(event.target.value)}
          placeholder={placeholder}
          autoComplete="off"
        />
      </label>
      <MajorFilter view={view} onChange={onView} people={people} userMajor={userMajor} />
    </div>
  );
}

function RemoveConnection({ busy, onRemove }: { busy: boolean; onRemove: () => void }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const removeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    removeRef.current?.focus();
    const close = (event: PointerEvent) => {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        className="px-1 text-[0.95rem] tracking-[0.2em] text-olive transition-colors hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
        aria-label="Connection actions"
        aria-expanded={open}
        aria-haspopup="menu"
        disabled={busy}
        onClick={() => setOpen((value) => !value)}
      >
        ...
      </button>
      {open ? (
        <div
          role="menu"
          className="absolute right-0 z-20 mt-2 min-w-44 rounded-2xl border border-bark/10 bg-cream p-1.5 shadow-[0_16px_40px_-24px_rgba(42,34,28,0.45)]"
        >
          <button
            ref={removeRef}
            type="button"
            role="menuitem"
            className="w-full rounded-xl px-3 py-2 text-left text-[0.92rem] text-ink hover:bg-white/70"
            onClick={() => {
              setOpen(false);
              onRemove();
            }}
          >
            Remove connection
          </button>
        </div>
      ) : null}
    </div>
  );
}

function PersonRow({
  person,
  view,
  busy,
  onConnect,
  onAccept,
  onDecline,
  onRemove,
}: {
  person: PersonCard;
  view: PeopleView;
  busy: boolean;
  onConnect: (id: string) => void;
  onAccept: (id: string) => void;
  onDecline: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-cream/70 px-4 py-3">
      <div className="min-w-0">
        <p className="text-[0.98rem] text-ink">{person.name}</p>
        <p className="mt-1 text-[0.8rem] text-olive">{person.company || "No company listed"}</p>
        {person.school ? <p className="mt-1 text-[0.8rem] text-olive">{person.school}</p> : null}
        <p className="mt-1 font-mono text-[0.78rem] text-taupe">
          {scoreLine(person, view)}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {person.connection === "none" ? (
          <Button type="button" disabled={busy} onClick={() => onConnect(person.id)}>
            Connect
          </Button>
        ) : null}
        {person.connection === "incoming" ? (
          <>
            <Button type="button" disabled={busy} onClick={() => onAccept(person.id)}>
              Accept
            </Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => onDecline(person.id)}>
              Decline
            </Button>
          </>
        ) : null}
        {person.connection === "outgoing" ? (
          <Button type="button" variant="outline" disabled={busy} onClick={() => onRemove(person.id)}>
            Withdraw
          </Button>
        ) : null}
        {person.connection === "connected" ? (
          <RemoveConnection busy={busy} onRemove={() => onRemove(person.id)} />
        ) : null}
      </div>
    </li>
  );
}

function byElo(view: PeopleView) {
  return (a: PersonCard, b: PersonCard) => {
    const left = majorScore(a, view)?.elo ?? 0;
    const right = majorScore(b, view)?.elo ?? 0;
    if (right !== left) return right - left;
    return a.name.localeCompare(b.name);
  };
}

function plottedMajor(person: PersonCard, view: PeopleView): FieldId | null {
  if (view === "overall") return isFieldId(person.discipline) ? person.discipline : null;
  return view;
}

function friendPoint(person: PersonCard, view: PeopleView): PlotPoint | null {
  const score = majorScore(person, view);
  const major = plottedMajor(person, view);
  if (!score || score.elo == null || !major) return null;
  return {
    id: person.id,
    name: person.name,
    company: person.company,
    school: person.school ?? null,
    elo: score.elo,
    provisional: score.status === "provisional",
    scoreLabel: score.label,
    major,
    example: isExamplePerson(person.id),
  };
}

function selfPlotPoint(user: Account, version: ResumeVersion, view: PeopleView): PlotPoint | null {
  const field = view === "overall" ? user.discipline : view;
  if (!isFieldId(field)) return null;
  const entry = version.fields[field];
  if (entry?.elo == null) return null;
  if (entry.status !== "rated" && entry.status !== "provisional") return null;
  return {
    id: "you",
    name: user.nameOnResume || "You",
    company: user.company,
    school: user.school,
    elo: entry.elo,
    provisional: entry.status === "provisional",
    scoreLabel: fieldLabel(field),
    major: field,
    self: true,
  };
}

function PeopleChart({
  people,
  view,
  empty,
  self = null,
  live = false,
  sample = false,
  seedPrestige,
}: {
  people: readonly PersonCard[];
  view: PeopleView;
  empty: string;
  self?: PlotPoint | null;
  live?: boolean;
  sample?: boolean;
  seedPrestige?: Readonly<Record<string, number>>;
}) {
  const points: PlotPoint[] = [];
  for (const person of people) {
    const point = friendPoint(person, view);
    if (point) points.push(point);
  }
  if (self) points.push(self);
  const [extraPrestige, setExtraPrestige] = useState<Record<string, number>>({});
  const [attemptedPrestige, setAttemptedPrestige] = useState<ReadonlySet<string>>(() => new Set());
  const missing: { company: string; major: string; key: string }[] = [];
  const seenMissing = new Set<string>();
  for (const point of points) {
    const company = point.company?.trim();
    const known = point.example
      ? { ...(seedPrestige ?? {}), ...extraPrestige }
      : extraPrestige;
    if (!company || jobPrestige(company, point.major, known) != null) continue;
    const key = prestigeKey(company, point.major);
    if (key == null || attemptedPrestige.has(key) || seenMissing.has(key)) continue;
    seenMissing.add(key);
    missing.push({ company, major: point.major, key });
  }
  const batch = missing.slice(0, 8);
  const missingKey = batch.map((item) => item.key).join(",");

  useEffect(() => {
    if (!live || batch.length === 0) return;
    let cancelled = false;
    const keys = batch.map((item) => item.key).filter((key): key is string => key != null);
    loadPrestige(batch.map((item) => ({ company: item.company, major: item.major })))
      .then((scores) => {
        if (cancelled) return;
        if (Object.keys(scores).length > 0) {
          setExtraPrestige((current) => ({ ...current, ...scores }));
        }
        setAttemptedPrestige((current) => {
          const next = new Set(current);
          for (const key of keys) next.add(key);
          return next;
        });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
    // missingKey changes when the visible companies or the cached scores change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live, missingKey]);

  const eloCaption = view === "overall" ? "Elo in their major" : fieldLabel(view);
  return (
    <FriendsPlot
      points={points}
      empty={empty}
      eloCaption={eloCaption}
      extraPrestige={extraPrestige}
      examplePrestige={seedPrestige}
      sample={sample}
    />
  );
}

export function People() {
  const { user, current } = useLadder();
  const sectionIndex = useSectionIndex("people");
  const [connectionQuery, setConnectionQuery] = useState("");
  const [addQuery, setAddQuery] = useState("");
  const [results, setResults] = useState<PersonCard[]>([]);
  const [lists, setLists] = useState<ConnectionLists>(emptyLists);
  const [listsState, setListsState] = useState<"loading" | "ready" | "error">("loading");
  const [view, setView] = useState<PeopleView>("overall");
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [searched, setSearched] = useState(false);
  const [trackedQuery, setTrackedQuery] = useState("");
  const account = user?.email ?? "";
  const [searchAccount, setSearchAccount] = useState(account);
  if (searchAccount !== account) {
    setSearchAccount(account);
    setResults([]);
    setSearched(false);
    setConnectionQuery("");
    setAddQuery("");
    setLists(emptyLists);
    setListsState("loading");
  }
  const addNeedle = addQuery.trim();
  if (user && !addNeedle && (results.length > 0 || searched)) {
    setResults([]);
    setSearched(false);
  }

  const refresh = async () => {
    if (!user) {
      setLists(emptyLists);
      return;
    }
    setLists(await loadConnections());
  };

  useEffect(() => {
    let cancelled = false;
    if (!user) return;
    loadConnections()
      .then((next) => {
        if (cancelled) return;
        setLists(next);
        setListsState("ready");
      })
      .catch((caught: unknown) => {
        if (cancelled) return;
        setListsState("error");
        setError(caught instanceof Error ? caught.message : "Could not load people.");
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  const run = async (id: string, action: () => Promise<void>) => {
    if (!user) return;
    setBusyId(id);
    setError(null);
    try {
      await action();
      await refresh();
      if (addQuery.trim()) setResults(await searchPeople(addQuery.trim()));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update that connection.");
    } finally {
      setBusyId(null);
    }
  };

  const query = addQuery.trim();
  if (trackedQuery !== query) {
    setTrackedQuery(query);
    if (!query) {
      setResults([]);
      setSearched(false);
    }
  }

  useEffect(() => {
    if (!user) return;
    const q = addQuery.trim();
    if (!q) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      searchPeople(q)
        .then((next) => {
          if (cancelled) return;
          setResults(next);
          setSearched(true);
        })
        .catch((caught: unknown) => {
          if (cancelled) return;
          setError(caught instanceof Error ? caught.message : "Could not search.");
        });
    }, 200);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [addQuery, user]);

  const connectionNeedle = connectionQuery.trim().toLowerCase();
  const scored = lists.connected.filter((person) => majorScore(person, view) != null).sort(byElo(view));
  const connected = connectionNeedle
    ? scored.filter((person) => person.name.toLowerCase().includes(connectionNeedle))
    : scored;
  const connectionEmpty =
    lists.connected.length === 0
      ? "No connections yet."
      : scored.length === 0
        ? `No connections with ${indefinite(majorLabel(view))} score.`
        : "No connections with that name.";

  const mine = user && current ? selfPlotPoint(user, current, view) : null;
  const examplesOnly = listsState === "ready" && lists.connected.length === 0;
  const examplePeople = examplesOnly ? matchingExamples(connectionQuery) : [...SAMPLE_FRIENDS];
  const exampleListed =
    view === "overall" ? examplePeople : examplePeople.filter((person) => majorScore(person, view));
  const chartPeople = examplesOnly ? exampleListed : [...connected, ...exampleListed];

  const rowProps = {
    view,
    busy: busyId != null,
    onConnect: (id: string) => void run(id, () => requestConnection(id).then(() => undefined)),
    onAccept: (id: string) => void run(id, () => acceptConnection(id).then(() => undefined)),
    onDecline: (id: string) => void run(id, () => declineConnection(id).then(() => undefined)),
    onRemove: (id: string) => void run(id, () => removeConnection(id).then(() => undefined)),
  };

  return (
    <section id="people" className="mx-auto max-w-[1180px] scroll-mt-28 px-5 pb-20 sm:px-8 md:pb-28">
      <SectionHeader
        index={sectionIndex}
        label="People"
        title={
          <>
            See a friend&apos;s <em className="text-clay">score.</em>
          </>
        }
      >
        Each connection shows the Elo for the major on their account. The chart places
        that Elo against a y-axis you can switch: job prestige of their company in that
        major, from 1 to 100, or a hardcoded college ranking with T5, T20, and T50 bands.
        Color is the major. The major menu narrows both. To add someone, search under
        requests and waiting. A private account still appears, so you can connect, and
        their scores stay hidden. Quality scores stay private.
      </SectionHeader>

      {user && listsState === "loading" ? (
        <p className="mt-10 text-[0.9rem] text-olive">Loading people…</p>
      ) : user ? (
        <div className="mt-10 grid gap-8">
          <PeopleToolbar
            query={connectionQuery}
            onQuery={setConnectionQuery}
            view={view}
            onView={setView}
            people={examplesOnly ? SAMPLE_FRIENDS : lists.connected}
            userMajor={user.discipline}
            searchLabel={examplesOnly ? "Search examples" : "Search connections"}
            placeholder={examplesOnly ? "Example or company" : "Name on their résumé"}
          />

          <ExampleNote onlyExamples={examplesOnly} />

          <PeopleChart
            key={examplesOnly ? "examples" : "live"}
            people={chartPeople}
            view={view}
            empty={
              examplesOnly
                ? connectionNeedle
                  ? "No example with that name."
                  : `No example with ${indefinite(majorLabel(view))} score.`
                : connectionNeedle
                  ? "No connections with that name."
                  : `No ${majorLabel(view)} scores to plot.`
            }
            self={mine}
            live={!examplesOnly}
            sample={examplesOnly}
            seedPrestige={SAMPLE_PRESTIGE}
          />

          {examplesOnly ? (
            <ExampleList key={`${view}:${connectionNeedle}`} people={exampleListed} view={view} />
          ) : (
            <>
              {connected.length > 0 || mine ? (
                <ConnectionGroup
                  key={`${view}:${connectionNeedle}`}
                  title="Connections"
                  people={connected}
                  empty={connectionEmpty}
                  pageSize={PAGE_SIZE}
                  {...rowProps}
                />
              ) : null}
              <ExampleList key={`examples:${view}:${connectionNeedle}`} people={exampleListed} view={view} />
            </>
          )}

          <div className="grid gap-8 border-t border-bark/10 pt-8">
            <label className="block text-[0.78rem] text-olive">
              Add a connection
              <input
                className="mt-1.5 w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.95rem] text-ink outline-none placeholder:text-taupe focus:border-clay"
                value={addQuery}
                onChange={(event) => setAddQuery(event.target.value)}
                placeholder="Name on their résumé"
                autoComplete="off"
              />
            </label>

            {searched ? (
              <ConnectionGroup
                key={addQuery.trim()}
                people={results}
                empty="No one with that name."
                pageSize={PAGE_SIZE}
                {...rowProps}
              />
            ) : null}

            <ConnectionGroup
              title="Requests"
              people={lists.incoming}
              empty="No incoming requests."
              pageSize={PAGE_SIZE}
              {...rowProps}
            />
            <ConnectionGroup
              title="Waiting"
              people={lists.outgoing}
              empty="No requests waiting on someone else."
              pageSize={PAGE_SIZE}
              {...rowProps}
            />
          </div>
        </div>
      ) : (
        <SamplePeople />
      )}

      {error ? (
        <p role="alert" className="mt-4 text-[0.9rem] text-clay">
          {error}
        </p>
      ) : null}
    </section>
  );
}

function ExampleNote({ onlyExamples = true }: { onlyExamples?: boolean }) {
  return (
    <p className="max-w-2xl text-[0.9rem] leading-relaxed text-olive">
      <span className="font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
        Example data.{" "}
      </span>
      {onlyExamples
        ? "These profiles are stand-ins from public résumés, shown until you add a friend. They are not people you know. The Elo and prestige numbers are examples, not ladder scores. College ranking uses the school on the résumé."
        : "Hollow diamonds are example profiles from public résumés, shown beside you and your friends. They are not people you know. The Elo and prestige numbers are examples, not ladder scores. College ranking uses the school on the résumé."}
    </p>
  );
}

function ExampleList({ people, view }: { people: readonly PersonCard[]; view: PeopleView }) {
  const [page, setPage] = useState(0);
  if (people.length === 0) return null;
  const pages = Math.max(1, Math.ceil(people.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const shown = people.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);
  return (
    <div>
      <ul className="grid gap-3">
        {shown.map((person) => (
          <li
            key={person.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-dashed border-bark/20 bg-cream/70 px-4 py-3"
          >
            <div className="min-w-0">
              <p className="text-[0.98rem] text-ink">{person.name}</p>
              <p className="mt-1 text-[0.8rem] text-olive">{person.company || "No company listed"}</p>
              {person.school ? <p className="mt-1 text-[0.8rem] text-olive">{person.school}</p> : null}
              <p className="mt-1 font-mono text-[0.78rem] text-taupe">{scoreLine(person, view)}</p>
            </div>
            <p className="font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">Example</p>
          </li>
        ))}
      </ul>
      {people.length > PAGE_SIZE ? (
        <div className="mt-4 flex items-center justify-between gap-3">
          <Button type="button" variant="outline" disabled={current === 0} onClick={() => setPage(current - 1)}>
            Previous
          </Button>
          <p className="font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
            {current + 1} / {pages}
          </p>
          <Button
            type="button"
            variant="outline"
            disabled={current >= pages - 1}
            onClick={() => setPage(current + 1)}
          >
            Next
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function SamplePeople() {
  const [query, setQuery] = useState("");
  const [view, setView] = useState<PeopleView>("overall");
  const named = matchingExamples(query);
  const people = view === "overall" ? named : named.filter((person) => majorScore(person, view) != null);

  return (
    <div className="mt-10 grid gap-8">
      <PeopleToolbar
        query={query}
        onQuery={setQuery}
        view={view}
        onView={setView}
        people={SAMPLE_FRIENDS}
        searchLabel="Search examples"
        placeholder="Example or company"
      />
      <ExampleNote />
      <PeopleChart
        people={people}
        view={view}
        sample
        seedPrestige={SAMPLE_PRESTIGE}
        empty={
          named.length > 0
            ? `No example with ${indefinite(majorLabel(view))} score.`
            : "No example with that name."
        }
      />
      <ExampleList key={`${view}:${query}`} people={people} view={view} />
    </div>
  );
}

function majorLabel(view: PeopleView): string {
  return view === "overall" ? "major" : fieldLabel(view).toLowerCase();
}

function indefinite(phrase: string): string {
  return `${/^[aeiou]/i.test(phrase) ? "an" : "a"} ${phrase}`;
}

function ConnectionGroup({
  title,
  people,
  empty,
  pageSize,
  ...rowProps
}: {
  title?: string;
  people: PersonCard[];
  empty: string;
  pageSize?: number;
  view: PeopleView;
  busy: boolean;
  onConnect: (id: string) => void;
  onAccept: (id: string) => void;
  onDecline: (id: string) => void;
  onRemove: (id: string) => void;
}) {
  const [page, setPage] = useState(0);
  const pages = pageSize ? Math.max(1, Math.ceil(people.length / pageSize)) : 1;
  const current = Math.min(page, pages - 1);
  if (current !== page) setPage(current);
  const shown = pageSize ? people.slice(current * pageSize, (current + 1) * pageSize) : people;

  return (
    <div>
      {title ? (
        <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">{title}</p>
      ) : null}
      {people.length === 0 ? (
        <p className={title ? "mt-3 text-[0.9rem] text-olive" : "text-[0.9rem] text-olive"}>{empty}</p>
      ) : (
        <>
          <ul className={title ? "mt-3 grid gap-3" : "grid gap-3"}>
            {shown.map((person) => (
              <PersonRow key={person.id} person={person} {...rowProps} />
            ))}
          </ul>
          {pageSize && people.length > pageSize ? (
            <div className="mt-4 flex items-center justify-between gap-3">
              <Button type="button" variant="outline" disabled={current === 0} onClick={() => setPage(current - 1)}>
                Previous
              </Button>
              <p className="font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
                {current + 1} / {pages}
              </p>
              <Button
                type="button"
                variant="outline"
                disabled={current >= pages - 1}
                onClick={() => setPage(current + 1)}
              >
                Next
              </Button>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
