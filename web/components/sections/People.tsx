"use client";

import { useEffect, useState } from "react";
import {
  acceptConnection,
  declineConnection,
  loadConnections,
  removeConnection,
  requestConnection,
  searchPeople,
} from "@/lib/api";
import { FIELDS, fieldLabel, isFieldId, type FieldId } from "@/lib/fields";
import type { ConnectionLists, DisciplineScore, PersonCard } from "@/lib/types";
import { useLadder } from "../LadderProvider";
import { Button } from "../ui/Button";
import { SectionHeader } from "../ui/SectionHeader";
import { useSectionIndex } from "./sectionIndex";
import { Segmented } from "../ui/Segmented";

const emptyLists: ConnectionLists = { incoming: [], outgoing: [], connected: [] };

const SAMPLE_PEOPLE: PersonCard[] = [
  {
    id: "sample-maya-chen",
    name: "Maya Chen",
    company: "Northwind",
    discipline: "software",
    connection: "connected",
    scoresPublic: false,
    scores: [
      { id: "overall", label: "Overall", elo: 1184, status: "rated" },
      { id: "software", label: fieldLabel("software"), elo: 1144, status: "rated" },
    ],
  },
  {
    id: "sample-luis-ortega",
    name: "Luis Ortega",
    company: "Harbor Labs",
    discipline: "software",
    connection: "none",
    scoresPublic: true,
    scores: [
      { id: "overall", label: "Overall", elo: 1096, status: "rated" },
      { id: "software", label: fieldLabel("software"), elo: 1056, status: "rated" },
    ],
  },
  {
    id: "sample-priya-shah",
    name: "Priya Shah",
    company: "Fieldnote",
    discipline: "software",
    connection: "none",
    scoresPublic: false,
  },
];

function sampleStanding(person: PersonCard): string {
  if (person.connection === "connected") return "Connected";
  if (person.scoresPublic) return "Public";
  return "Private";
}

type PeopleView = "overall" | FieldId;

const PAGE_SIZE = 5;

const SCORE_VIEWS: { id: PeopleView; label: string }[] = [
  { id: "overall", label: "All majors" },
  ...FIELDS.map((field) => ({ id: field.id, label: field.label })),
];

/** A placed Elo. Missing, unrated, and unavailable scores do not count. */
function placedScore(person: PersonCard, id: FieldId): DisciplineScore | null {
  const score = person.scores?.find((item) => item.id === id);
  if (!score || score.elo == null) return null;
  if (score.status !== "rated" && score.status !== "provisional") return null;
  return score;
}

/** All majors uses the major on that account. A chosen major uses that ladder. */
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
          <Button type="button" variant="outline" disabled={busy} onClick={() => onRemove(person.id)}>
            Remove
          </Button>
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

export function People() {
  const { user } = useLadder();
  const sectionIndex = useSectionIndex("people");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PersonCard[]>([]);
  const [lists, setLists] = useState<ConnectionLists>(emptyLists);
  const [view, setView] = useState<PeopleView>("overall");
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [searched, setSearched] = useState(false);
  const account = user?.email ?? "";
  const [searchAccount, setSearchAccount] = useState(account);
  if (searchAccount !== account) {
    setSearchAccount(account);
    setResults([]);
    setSearched(false);
    setQuery("");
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
        if (!cancelled) setLists(next);
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(caught instanceof Error ? caught.message : "Could not load people.");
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
      if (query.trim()) setResults(await searchPeople(query.trim()));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update that connection.");
    } finally {
      setBusyId(null);
    }
  };

  useEffect(() => {
    if (!user) return;
    const q = query.trim();
    if (!q) {
      setResults([]);
      setSearched(false);
      return;
    }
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
  }, [query, user]);

  const connected = lists.connected
    .filter((person) => majorScore(person, view) != null)
    .sort(byElo(view));
  const visibleResults = results.filter(
    (person) => person.scores == null || majorScore(person, view) != null,
  );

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
        Search by the name on their résumé. A private account still appears, so you can
        connect, and their scores stay hidden. A connection shows the Elo for the major
        on their account. Choose a major to keep only people who have a score there.
        Quality scores stay private.
      </SectionHeader>

      {user ? (
        <div className="mt-10 grid gap-8">
          <label className="block text-[0.78rem] text-olive">
            Find by name
            <input
              className="mt-1.5 w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.95rem] text-ink outline-none placeholder:text-taupe focus:border-clay"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Name on their résumé"
              autoComplete="off"
            />
          </label>

          <Segmented
            className="w-full"
            label="Score to show"
            options={SCORE_VIEWS}
            value={view}
            onChange={setView}
          />

          {visibleResults.length > 0 ? (
            <ul className="grid gap-3">
              {visibleResults.map((person) => (
                <PersonRow key={person.id} person={person} {...rowProps} busy={busyId === person.id || busyId != null} />
              ))}
            </ul>
          ) : searched ? (
            <p className="text-[0.9rem] text-olive">
              {results.length > 0 ? `No one with a ${majorLabel(view)} score.` : "No one with that name."}
            </p>
          ) : null}

          <ConnectionGroup
            key={view}
            title="Connections"
            people={connected}
            empty={
              lists.connected.length === 0
                ? "No connections yet."
                : `No connections with a ${majorLabel(view)} score.`
            }
            pageSize={PAGE_SIZE}
            {...rowProps}
          />
          <ConnectionGroup title="Requests" people={lists.incoming} empty="No incoming requests." {...rowProps} />
          <ConnectionGroup title="Waiting" people={lists.outgoing} empty="No requests waiting on someone else." {...rowProps} />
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

function SamplePeople() {
  const [query, setQuery] = useState("");
  const [view, setView] = useState<PeopleView>("overall");
  const needle = query.trim().toLowerCase();
  const named = SAMPLE_PEOPLE.filter((person) => person.name.toLowerCase().includes(needle));
  const people =
    view === "overall" ? named : named.filter((person) => majorScore(person, view) != null);

  return (
    <div className="mt-10 grid gap-8">
      <form
        className="flex flex-wrap gap-3"
        onSubmit={(event) => {
          event.preventDefault();
        }}
      >
        <label className="min-w-[16rem] flex-1 text-[0.78rem] text-olive">
          Find by name
          <input
            className="mt-1.5 w-full rounded-2xl border border-bark/15 bg-cream/70 px-4 py-3 text-[0.95rem] text-ink outline-none placeholder:text-taupe focus:border-clay"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Name on their résumé"
          />
        </label>
      </form>

      <Segmented
        className="w-full"
        label="Score to show"
        options={SCORE_VIEWS}
        value={view}
        onChange={setView}
      />

      {people.length === 0 ? (
        <p className="text-[0.9rem] text-olive">
          {named.length > 0 ? `No one with a ${majorLabel(view)} score.` : "No one with that name."}
        </p>
      ) : (
        <ul className="grid gap-3">
          {people.map((person) => (
            <li
              key={person.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-cream/70 px-4 py-3"
            >
              <div className="min-w-0">
                <p className="text-[0.98rem] text-ink">{person.name}</p>
                <p className="mt-1 text-[0.8rem] text-olive">{person.company || "No company listed"}</p>
                <p className="mt-1 font-mono text-[0.78rem] text-taupe">{scoreLine(person, view)}</p>
              </div>
              <p className="font-mono text-[0.72rem] uppercase tracking-[0.14em] text-taupe">
                {sampleStanding(person)}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function majorLabel(view: PeopleView): string {
  return view === "overall" ? "major" : fieldLabel(view).toLowerCase();
}

function ConnectionGroup({
  title,
  people,
  empty,
  pageSize,
  ...rowProps
}: {
  title: string;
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
      <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">{title}</p>
      {people.length === 0 ? (
        <p className="mt-3 text-[0.9rem] text-olive">{empty}</p>
      ) : (
        <>
          <ul className="mt-3 grid gap-3">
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
