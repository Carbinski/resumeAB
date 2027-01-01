import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  COLLEGE_ALIASES,
  COLLEGE_MAX,
  COLLEGE_MIN,
  COLLEGE_OTHER,
  COLLEGE_AXIS_TICKS,
  collegeAxisScore,
  collegeBand,
  collegeRanking,
  normalizeSchool,
} from "../web/lib/colleges.ts";
import { EXAMPLE_RESUMES } from "../web/lib/sampleFriends.ts";

describe("college ranking scale", () => {
  test("the axis is the integers from 1 to 100", () => {
    assert.equal(COLLEGE_MIN, 1);
    assert.equal(COLLEGE_MAX, 100);
    assert.ok(COLLEGE_OTHER >= COLLEGE_MIN && COLLEGE_OTHER < COLLEGE_MAX);
    assert.equal(collegeAxisScore(1), 100);
    assert.ok(collegeAxisScore(5) > collegeAxisScore(20));
    assert.ok(collegeAxisScore(20) > collegeAxisScore(50));
    assert.ok(collegeAxisScore(50) > collegeAxisScore(100));
    assert.ok(collegeAxisScore(100) > COLLEGE_OTHER);
    assert.deepEqual(
      COLLEGE_AXIS_TICKS.map((tick) => tick.label),
      ["1", "20", "50", "100", "Other"],
    );
    assert.ok(COLLEGE_AXIS_TICKS[0].score > COLLEGE_AXIS_TICKS[3].score);
    assert.equal(COLLEGE_AXIS_TICKS[4].score, COLLEGE_OTHER);
  });

  test("bands follow T5, T20, and T50", () => {
    assert.equal(collegeBand(1), "T5");
    assert.equal(collegeBand(5), "T5");
    assert.equal(collegeBand(6), "T20");
    assert.equal(collegeBand(20), "T20");
    assert.equal(collegeBand(21), "T50");
    assert.equal(collegeBand(50), "T50");
    assert.equal(collegeBand(51), "Top 100");
    assert.equal(collegeBand(120), "Ranked");
    assert.equal(collegeBand(null), "Other");
  });

  test("a blank school stays off the axis", () => {
    assert.equal(collegeRanking(""), null);
    assert.equal(collegeRanking("   "), null);
    assert.equal(collegeRanking(null), null);
  });

  test("short names resolve to the hardcoded rank", () => {
    assert.equal(collegeRanking("MIT")?.band, "T5");
    assert.equal(collegeRanking("Cornell")?.band, "T20");
    assert.equal(collegeRanking("University of Michigan")?.band, "T50");
    assert.equal(collegeRanking("Georgia Tech")?.rank, 29);
    assert.equal(collegeRanking("Berkeley")?.name, "University of California, Berkeley");
    assert.equal(normalizeSchool("The University of Texas at Austin"), "university of texas at austin");
    assert.equal(collegeRanking("The University of Texas at Austin")?.rank, 34);
    assert.equal(collegeRanking("University of California, San Diego")?.rank, 29);
  });

  test("a named school outside the table still plots in Other", () => {
    const place = collegeRanking("Northwind College");
    assert.ok(place);
    assert.equal(place.band, "Other");
    assert.equal(place.rank, null);
    assert.equal(place.score, COLLEGE_OTHER);
  });

  test("every alias points at a ranked school", () => {
    const froms = new Set<string>();
    for (const alias of COLLEGE_ALIASES) {
      assert.equal(froms.has(alias.from), false, alias.from);
      froms.add(alias.from);
      const place = collegeRanking(alias.from);
      assert.ok(place?.rank, alias.from);
    }
  });

  test("example schools land on the ranking axis", () => {
    for (const row of EXAMPLE_RESUMES) {
      if (!row.school) continue;
      const place = collegeRanking(row.school);
      assert.ok(place, row.school);
      assert.ok(place.score >= COLLEGE_MIN && place.score <= COLLEGE_MAX, row.school);
    }
    assert.equal(collegeRanking("Michigan")?.band, "T50");
    assert.equal(collegeRanking("Cambridge")?.band, "T5");
    assert.equal(collegeRanking("Waterloo")?.band, "T20");
    assert.equal(collegeRanking("BITS Pilani")?.band, "T50");
  });
});
