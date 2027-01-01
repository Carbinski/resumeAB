import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  PRESTIGE_MAX,
  PRESTIGE_MIN,
  bundledPrestige,
  jobPrestige,
  canonicalEmployer,
  normalizeEmployer,
  prestigeDomain,
  prestigeKey,
} from "../web/lib/employers.ts";
import { EXAMPLE_RESUMES, SAMPLE_FRIENDS, SAMPLE_PRESTIGE } from "../web/lib/sampleFriends.ts";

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

  test("an accented company folds to the ASCII chart key", () => {
    assert.equal(normalizeEmployer("Nestlé"), "nestle");
    assert.equal(canonicalEmployer("Société Générale"), "societe generale");
    assert.equal(prestigeKey("Nestlé", "software"), "nestle|software");
  });

  test("a legal suffix does not eat the name", () => {
    assert.equal(normalizeEmployer("McKinsey & Company"), "mckinsey");
    assert.equal(normalizeEmployer("Johnson & Johnson"), "johnson and johnson");
    assert.equal(normalizeEmployer("AT&T Inc."), "at and t");
    assert.equal(normalizeEmployer("Google, L.L.C."), "google");
    assert.equal(normalizeEmployer("  The Boeing Company  "), "boeing");
    assert.equal(canonicalEmployer("Xopuntech India Pvt. Ltd."), "xopuntech india");
    assert.equal(canonicalEmployer("BMO (Bank of Montreal)"), "bank of montreal");
    assert.equal(canonicalEmployer("RxBB.io"), "rxbb");
    assert.equal(canonicalEmployer("PerfectMatch.ai"), "perfectmatch");
    assert.equal(canonicalEmployer("Intune AI"), "intune ai");
    assert.equal(canonicalEmployer("Amazon Web Services (AWS)"), "amazon");
    assert.equal(canonicalEmployer("Amazon Alexa"), "amazon");
    assert.equal(canonicalEmployer("PlayStation Sony Interactive Entertainment"), "playstation");
    assert.equal(canonicalEmployer("Intune AI"), "intune ai");
    assert.equal(canonicalEmployer("Tata Consultancy Services TCS"), "tcs");
    assert.equal(normalizeEmployer("C-DOT"), "cdot");
  });

  test("example friends are labeled and carry example prestige", () => {
    assert.ok(SAMPLE_FRIENDS.length >= 40);
    for (const person of SAMPLE_FRIENDS) {
      assert.match(person.name, /^Example · /);
      assert.equal(person.company?.includes("http"), false);
      assert.ok(person.company);
      const key = prestigeKey(person.company, person.discipline);
      assert.ok(key);
      assert.equal(typeof SAMPLE_PRESTIGE[key], "number");
    }
    const blob = JSON.stringify(SAMPLE_FRIENDS);
    assert.equal(blob.includes("reddit.com"), false);
    assert.equal(blob.includes("@"), false);
  });

  test("example elo stays loosely tied to prestige", () => {
    for (const row of EXAMPLE_RESUMES) {
      assert.ok(row.elo >= 900 && row.elo <= 1350, row.id);
      assert.ok(row.prestige >= 10 && row.prestige <= 90, row.id);
    }
    const elo = EXAMPLE_RESUMES.map((row) => row.elo);
    const prestige = EXAMPLE_RESUMES.map((row) => row.prestige);
    const mean = (values: number[]) => values.reduce((sum, value) => sum + value, 0) / values.length;
    const eloMean = mean(elo);
    const prestigeMean = mean(prestige);
    let numerator = 0;
    let eloSquare = 0;
    let prestigeSquare = 0;
    for (let index = 0; index < elo.length; index += 1) {
      const eloDelta = elo[index] - eloMean;
      const prestigeDelta = prestige[index] - prestigeMean;
      numerator += eloDelta * prestigeDelta;
      eloSquare += eloDelta * eloDelta;
      prestigeSquare += prestigeDelta * prestigeDelta;
    }
    const correlation = numerator / Math.sqrt(eloSquare * prestigeSquare);
    assert.ok(correlation < 0.42, `correlation ${correlation}`);
    assert.ok(correlation > 0.2, `correlation ${correlation}`);
    const software = EXAMPLE_RESUMES.filter((row) => row.company && row.discipline === "software");
    const softwareElo = software.map((row) => row.elo);
    const softwarePrestige = software.map((row) => row.prestige);
    const softwareEloMean = mean(softwareElo);
    const softwarePrestigeMean = mean(softwarePrestige);
    let softwareNumerator = 0;
    let softwareEloSquare = 0;
    let softwarePrestigeSquare = 0;
    for (let index = 0; index < software.length; index += 1) {
      const eloDelta = softwareElo[index] - softwareEloMean;
      const prestigeDelta = softwarePrestige[index] - softwarePrestigeMean;
      softwareNumerator += eloDelta * prestigeDelta;
      softwareEloSquare += eloDelta * eloDelta;
      softwarePrestigeSquare += prestigeDelta * prestigeDelta;
    }
    const softwareCorrelation =
      softwareNumerator / Math.sqrt(softwareEloSquare * softwarePrestigeSquare);
    assert.ok(softwareCorrelation < 0.45, `software correlation ${softwareCorrelation}`);
    assert.ok(
      EXAMPLE_RESUMES.some((row) => row.elo >= 1200 && row.prestige <= 40),
      "a high Elo example sits at a lower prestige",
    );
    assert.ok(
      EXAMPLE_RESUMES.some((row) => row.elo <= 1050 && row.prestige >= 70),
      "a lower Elo example sits at a higher prestige",
    );
  });
});
