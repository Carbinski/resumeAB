import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { companyMatchesQuery } from "../web/lib/companySearch.ts";

describe("company search", () => {
  test("an empty query matches every company", () => {
    assert.equal(companyMatchesQuery("Google", ""), true);
    assert.equal(companyMatchesQuery("Google", "   "), true);
  });

  test("a blank company stays unmatched once a query is typed", () => {
    assert.equal(companyMatchesQuery(null, "google"), false);
    assert.equal(companyMatchesQuery("  ", "google"), false);
  });

  test("a partial name matches the company", () => {
    assert.equal(companyMatchesQuery("Google", "goo"), true);
    assert.equal(companyMatchesQuery("Goldman Sachs", "goldman"), true);
    assert.equal(companyMatchesQuery("Texas Instruments India", "texas"), true);
  });

  test("a misspelling still finds the company", () => {
    assert.equal(companyMatchesQuery("Google", "gogle"), true);
    assert.equal(companyMatchesQuery("NVIDIA", "nvida"), true);
    assert.equal(companyMatchesQuery("Amazon", "amazn"), true);
  });

  test("an alias finds the canonical company", () => {
    assert.equal(companyMatchesQuery("Meta", "facebook"), true);
    assert.equal(companyMatchesQuery("Amazon", "aws"), true);
    assert.equal(companyMatchesQuery("Google", "alphabet"), true);
  });

  test("an unrelated name stays unmatched", () => {
    assert.equal(companyMatchesQuery("Google", "mcdonald"), false);
    assert.equal(companyMatchesQuery("SpaceX", "nvidia"), false);
  });
});
