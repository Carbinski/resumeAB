"use client";

import { useEffect } from "react";

const SECTIONS = ["top", "account", "how", "rating", "people", "lab"] as const;
const SECTION_IDS = new Set<string>(SECTIONS);

// Survives the development double-mount so one page load is one page view.
const sent = new Set<string>();

function trackingOptOut(): boolean {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  if (nav.globalPrivacyControl) return true;
  const dnt = navigator.doNotTrack ?? (window as Window & { doNotTrack?: string }).doNotTrack;
  return dnt === "1" || dnt === "yes";
}

function send(name: "page.view" | "section.view", section?: string): void {
  const key = section ? `${name}:${section}` : name;
  if (sent.has(key)) return;
  if (section && !SECTION_IDS.has(section)) return;
  sent.add(key);
  const body = JSON.stringify(section ? { name, section } : { name });
  void fetch("/api/ladder/events", {
    method: "POST",
    credentials: "include",
    cache: "no-store",
    keepalive: true,
    headers: { "Content-Type": "application/json" },
    body,
  }).catch(() => {
    // The page works without the beacon.
  });
}

/** Records a page view and which sections actually reached the screen. First-party only. */
export function SiteAnalytics() {
  useEffect(() => {
    if (trackingOptOut()) return;
    send("page.view");
    if (typeof IntersectionObserver !== "function") return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const visible = entry.intersectionRect.height >= 80 || entry.intersectionRatio >= 0.2;
          if (!entry.isIntersecting || !visible) continue;
          send("section.view", entry.target.id);
        }
      },
      { threshold: [0, 0.2] },
    );
    for (const id of SECTIONS) {
      const node = document.getElementById(id);
      if (node) observer.observe(node);
    }
    return () => observer.disconnect();
  }, []);

  return null;
}
