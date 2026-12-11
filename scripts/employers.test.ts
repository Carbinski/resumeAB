import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  EMPLOYER_BANDS,
  employerBand,
  normalizeEmployer,
} from "../web/lib/employers.ts";

describe("employer bands", () => {
  test("ten rows, from a household name down to no company", () => {
    assert.deepEqual(
      EMPLOYER_BANDS.map((band) => band.id),
      [
        "household",
        "defining",
        "major",
        "national",
        "established",
        "recognized",
        "known",
        "specialized",
        "unlisted",
        "none",
      ],
    );
    assert.equal(new Set(EMPLOYER_BANDS.map((band) => band.label)).size, 10);
  });

  test("punctuation, suffixes, and aliases resolve to a listed band", () => {
    const cases: ReadonlyArray<readonly [string | null, string]> = [
      ["NVIDIA Corporation", "household"],
      ["Alphabet", "household"],
      ["Meta Platforms, Inc.", "household"],
      ["McDonald's", "household"],
      ["J.P. Morgan Chase & Co.", "major"],
      ["McKinsey & Company", "major"],
      ["The Boeing Company", "major"],
      ["Pratt & Whitney", "major"],
      ["AT&T", "national"],
      ["T-Mobile", "national"],
      ["GE Aerospace", "national"],
      ["UnitedHealth Group", "major"],
      ["Thermo Fisher Scientific", "major"],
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
