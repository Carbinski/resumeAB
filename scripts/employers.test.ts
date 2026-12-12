import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  PRESTIGE_MAX,
  PRESTIGE_MIN,
  bundledPrestige,
  jobPrestige,
  normalizeEmployer,
  prestigeDomain,
  prestigeKey,
} from "../web/lib/employers.ts";

describe("job prestige scale", () => {
  test("the scale is the integers from 1 to 100", () => {
    assert.equal(PRESTIGE_MIN, 1);
    assert.equal(PRESTIGE_MAX, 100);
    for (const [key, score] of Object.entries(bundledPrestige())) {
      assert.match(key, /^[a-z0-9]+(?: [a-z0-9]+)*\|[a-z]+$/);
      assert.equal(Number.isInteger(score), true, key);
      assert.ok(score >= PRESTIGE_MIN && score <= PRESTIGE_MAX, key);
    }
  });

  test("a blank company stays off the scale", () => {
    assert.equal(jobPrestige("", "software"), null);
    assert.equal(jobPrestige("   ", "software"), null);
    assert.equal(jobPrestige(null, "software"), null);
    assert.equal(prestigeKey("", "software"), null);
  });

  test("a company with no cached score stays off the axis", () => {
    assert.equal(jobPrestige("Northwind Unscored LLC", "software"), null);
  });

  test("a cached score is the prestige for that company and major", () => {
    const scores = bundledPrestige();
    const nvidia = scores["nvidia|software"];
    const boeing = scores["boeing|software"];
    if (nvidia != null) {
      assert.equal(jobPrestige("NVIDIA Corporation", "software"), nvidia);
      assert.equal(jobPrestige("NVIDIA", "software"), nvidia);
    }
    if (boeing != null) {
      assert.equal(jobPrestige("The Boeing Company", "software"), boeing);
    }
    const coke = scores["coca cola|software"];
    if (coke != null) {
      assert.equal(jobPrestige("Coke", "software"), coke);
      assert.equal(jobPrestige("Coca-Cola", "software"), coke);
    }
  });

  test("the axis is fitted to the scores and stays inside 1 to 100", () => {
    assert.deepEqual(prestigeDomain([]), [1, 100]);
    const [lo, hi] = prestigeDomain([48, 90]);
    assert.ok(lo >= 1 && hi <= 100);
    assert.ok(lo <= 48 && hi >= 90);
    const [oneLo, oneHi] = prestigeDomain([12]);
    assert.ok(oneLo >= 1 && oneHi <= 100);
    assert.ok(oneLo <= 12 && oneHi >= 12);
  });

  test("a legal suffix does not eat the name", () => {
    assert.equal(normalizeEmployer("McKinsey & Company"), "mckinsey");
    assert.equal(normalizeEmployer("Johnson & Johnson"), "johnson and johnson");
    assert.equal(normalizeEmployer("AT&T Inc."), "at and t");
    assert.equal(normalizeEmployer("Google, L.L.C."), "google");
    assert.equal(normalizeEmployer("  The Boeing Company  "), "boeing");
  });
});
