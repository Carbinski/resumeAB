"use client";

import { useState } from "react";
import { deleteAccount, logout, setScoresPublic, updateProfile } from "@/lib/api";
import { isFieldId, type FieldId } from "@/lib/fields";
import type { Account } from "@/lib/types";
import { ProfileFields } from "./Account";
import { useLadder } from "./LadderProvider";
import { Button } from "./ui/Button";

function profileFrom(user: Account | null): {
  nameOnResume: string;
  company: string;
  discipline: FieldId | "";
  scoresPublic: boolean;
} {
  return {
    nameOnResume: user?.nameOnResume ?? "",
    company: user?.company ?? "",
    discipline: isFieldId(user?.discipline) ? user.discipline : "",
    scoresPublic: user?.scoresPublic ?? false,
  };
}

export function ProfileMenu({ id, onClose }: { id: string; onClose: () => void }) {
  const { user, setUser, signOut, demo } = useLadder();
  const initial = profileFrom(user);
  const [nameOnResume, setNameOnResume] = useState(initial.nameOnResume);
  const [company, setCompany] = useState(initial.company);
  const [discipline, setDiscipline] = useState<FieldId | "">(initial.discipline);
  const [scoresPublic, setScoresPublicState] = useState(initial.scoresPublic);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [logoutFailed, setLogoutFailed] = useState(false);
  const [loadedUser, setLoadedUser] = useState(user);
  if (loadedUser !== user) {
    const next = profileFrom(user);
    setLoadedUser(user);
    setNameOnResume(next.nameOnResume);
    setCompany(next.company);
    setDiscipline(next.discipline);
    setScoresPublicState(next.scoresPublic);
    setConfirmDelete(false);
    setLogoutFailed(false);
  }

  if (!user) return null;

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

  const saveProfile = async () => {
    if (blockDemo("Leave sample history before changing your account.")) return;
    if (!isFieldId(discipline)) {
      setError("Pick a major from the list.");
      return;
    }
    await run(async () => {
      setUser(await updateProfile({ nameOnResume, company, discipline }));
    }, "Could not update your profile.");
  };

  const toggleScores = async () => {
    if (blockDemo("Leave sample history before changing your account.")) return;
    const next = !scoresPublic;
    await run(async () => {
      const account = await setScoresPublic(next);
      setUser(account);
      setScoresPublicState(account.scoresPublic);
    }, "Could not update who can see your scores.");
  };

  const leave = async () => {
    if (busy) return;
    if (blockDemo("Leave sample history before logging out.")) return;
    setBusy(true);
    setError(null);
    setLogoutFailed(false);
    try {
      await logout();
      signOut();
      onClose();
    } catch {
      setLogoutFailed(true);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (blockDemo("Leave sample history before deleting an account.")) return;
    await run(async () => {
      await deleteAccount();
      signOut();
      onClose();
    }, "Could not delete the account.");
  };

  return (
    <div
      id={id}
      className="absolute top-[calc(100%+0.5rem)] right-0 z-50 max-h-[min(34rem,calc(100vh-5.5rem))] w-full overflow-y-auto rounded-[28px] border border-bark/10 bg-cream p-5 shadow-[0_24px_60px_-28px_rgba(42,34,28,0.45)]"
    >
      <p className="text-[0.72rem] font-medium uppercase tracking-[0.18em] text-olive">Profile</p>
      <h2 className="font-display mt-2 text-[1.8rem] leading-none text-ink">{user.nameOnResume}</h2>
      <p className="mt-2 font-mono text-[0.72rem] text-taupe">{user.email}</p>
      <p className="mt-3 text-[0.86rem] leading-relaxed text-olive">
        Company and major are copied onto the next upload. A résumé already stored keeps the
        major it was placed with.
      </p>
      {demo ? (
        <p className="mt-3 text-[0.86rem] text-olive" role="status">
          Sample history. Saving, logging out, and deleting stay off until you leave it.
        </p>
      ) : null}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void saveProfile();
        }}
      >
        <ProfileFields
          idPrefix="profile-"
          nameOnResume={nameOnResume}
          setNameOnResume={setNameOnResume}
          company={company}
          setCompany={setCompany}
          discipline={discipline}
          setDiscipline={setDiscipline}
        />
        {error ? (
          <p role="alert" className="mt-3 text-[0.86rem] text-clay">
            {error}
          </p>
        ) : null}
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={busy}>
            Save
          </Button>
          <button
            type="button"
            className="text-[0.85rem] text-olive underline decoration-bark/25 underline-offset-4"
            disabled={busy}
            onClick={() => void leave()}
          >
            {logoutFailed ? "Try again" : "Log out"}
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
        </div>
        <label className="mt-4 flex items-center gap-2 text-[0.85rem] text-olive">
          <input
            type="checkbox"
            checked={scoresPublic}
            onChange={() => void toggleScores()}
            disabled={busy}
          />
          Make my scores public
        </label>
      </form>
    </div>
  );
}
