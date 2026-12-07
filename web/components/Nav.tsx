"use client";

import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { BRAND } from "@/lib/brand";
import { useLadder } from "./LadderProvider";
import { ProfileMenu } from "./ProfileMenu";

const LINKS = [
  { href: "#top", label: "About" },
  { href: "#rating", label: "Rating" },
  { href: "#people", label: "People" },
  { href: "#lab", label: "A/B lab" },
];

const itemClass =
  "flex min-h-11 w-full items-center justify-center whitespace-nowrap rounded-full px-1 text-center text-[0.72rem] text-olive transition-colors hover:bg-white/70 hover:text-ink min-[400px]:text-[0.78rem] sm:px-2 sm:text-[0.84rem] md:text-[0.88rem]";

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={`font-display uppercase tracking-[0.22em] ${className ?? ""}`}>
      {BRAND.name}
    </span>
  );
}

export function Nav() {
  const { user, hasLiveVersion } = useLadder();
  const links =
    user && !hasLiveVersion ? LINKS.filter((link) => link.href === "#top" || link.href === "#people") : LINKS;
  const [open, setOpen] = useState(false);
  const signedIn = !!user;
  const [trackedSignIn, setTrackedSignIn] = useState(signedIn);
  if (trackedSignIn !== signedIn) {
    setTrackedSignIn(signedIn);
    if (!signedIn) setOpen(false);
  }
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!wrapRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <motion.nav
      aria-label="Primary"
      className="fixed inset-x-0 top-3 z-50 flex justify-center px-3 md:top-5"
      initial={{ y: -40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1], delay: 0.2 }}
    >
      <div ref={wrapRef} className="relative w-full max-w-[38rem]">
        <div className="glass rounded-full px-1.5 py-1.5 sm:px-2">
          <ul className="flex items-center gap-0.5 sm:gap-1">
            {links.map((l) => (
              <li key={l.href} className="flex min-w-0 flex-1">
                <a href={l.href} className={itemClass}>
                  {l.label}
                </a>
              </li>
            ))}
            <li className="flex min-w-0 flex-1">
              {user ? (
                <button
                  type="button"
                  className={itemClass}
                  aria-expanded={open}
                  aria-controls="profile-panel"
                  onClick={() => setOpen((value) => !value)}
                >
                  Profile
                </button>
              ) : (
                <a href="#account" className={itemClass}>
                  Sign in
                </a>
              )}
            </li>
          </ul>
        </div>
        {user && open ? <ProfileMenu id="profile-panel" onClose={() => setOpen(false)} /> : null}
      </div>
    </motion.nav>
  );
}
