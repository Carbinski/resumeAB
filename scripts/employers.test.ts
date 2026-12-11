import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  EMPLOYER_BANDS,
  employerBand,
  normalizeEmployer,
} from "../web/lib/employers.ts";

describe("employer bands", () => {
  test("ten rows, each one step below the last", () => {
    assert.deepEqual(
      EMPLOYER_BANDS.map((band) => band.id),
      [
        "defines",
        "extreme",
        "high",
        "selective",
        "competitive",
        "established",
        "known",
        "broad",
        "unlisted",
        "none",
      ],
    );
    assert.equal(new Set(EMPLOYER_BANDS.map((band) => band.label)).size, 10);
  });

  test("fame is not the top, and a major can move the row", () => {
    assert.equal(employerBand("Coca-Cola").id, "established");
    assert.equal(employerBand("Coke", "software").id, "established");
    assert.equal(employerBand("Coca-Cola", "chemical").id, "competitive");
    assert.equal(employerBand("NVIDIA Corporation", "software").id, "defines");
    assert.equal(employerBand("NVIDIA", "aerospace").id, "extreme");
    assert.equal(employerBand("NASA", "aerospace").id, "defines");
    assert.equal(employerBand("NASA", "software").id, "high");
    assert.equal(employerBand("The Boeing Company", "software").id, "selective");
    assert.equal(employerBand("Boeing", "aerospace").id, "extreme");
    assert.equal(employerBand("ExxonMobil", "chemical").id, "defines");
    assert.equal(employerBand("Exxon Mobil").id, "competitive");
  });

  test("punctuation, suffixes, and aliases resolve to a listed band", () => {
    const cases: ReadonlyArray<readonly [string | null, string]> = [
      ["Alphabet", "high"],
      ["Meta Platforms, Inc.", "high"],
      ["McDonald's", "broad"],
      ["J.P. Morgan Chase & Co.", "high"],
      ["McKinsey & Company", "high"],
      ["Pratt & Whitney", "selective"],
      ["AT&T", "broad"],
      ["T-Mobile", "broad"],
      ["GE Aerospace", "selective"],
      ["UnitedHealth Group", "selective"],
      ["Thermo Fisher Scientific", "selective"],
      ["Fieldnote", "unlisted"],
      ["Northwind", "unlisted"],
      ["", "none"],
      ["   ", "none"],
      [null, "none"],
    ];
    for (const [company, band] of cases) {
      assert.equal(employerBand(company).id, band, JSON.stringify(company));
    }
  });

  test("a legal suffix does not eat the name", () => {
    assert.equal(normalizeEmployer("McKinsey & Company"), "mckinsey");
    assert.equal(normalizeEmployer("Johnson & Johnson"), "johnson and johnson");
    assert.equal(normalizeEmployer("AT&T Inc."), "at and t");
    assert.equal(normalizeEmployer("Google, L.L.C."), "google");
    assert.equal(normalizeEmployer("  The Boeing Company  "), "boeing");
  });
});
