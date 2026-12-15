import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { publishVersion, rateField, uploadResume } from "../web/lib/api.ts";
import { createHistoryReader, readLadder, type LadderSnapshot } from "../web/lib/history.ts";
import { accountPayload as user, versionPayload } from "../web/lib/payloads.ts";
import {
  applyRetry,
  needsPoll,
  placedRoleScore,
  publicationRoles,
  ratedDelta,
  roleStatus,
  STATUS_LABELS,
} from "../web/lib/ratings.ts";
import type { ResumeVersion, Standing } from "../web/lib/types.ts";

type Status = Exclude<Standing["status"], "unrated">;

function version(overall: Status, major: Status): ResumeVersion {
  const item: ResumeVersion = structuredClone(versionPayload);
  item.overallStanding.status = overall;
  item.ratings.overall = overall === "rated" || overall === "provisional" ? 1100 : 1000;
  item.standing.status = major;
  item.fields.software = {
    status: major,
    elo: major === "rated" || major === "provisional" ? 1170 : null,
    standing: item.standing,
    message: null,
  };
  return item;
}

const before = version("rated", "rated");
before.id = "earlier";
before.ratings.overall = 1021;
before.fields.software.elo = 1021;

describe("placement", () => {
  for (const first of ["overall", "software"] as const) {
    const second = first === "overall" ? "software" : "overall";
    test(`${first} finishes first; polling continues through provisional`, () => {
      const start = version("placing", "placing");
      const partial = first === "overall" ? version("rated", "placing") : version("placing", "rated");
      const provisional = first === "overall"
        ? version("rated", "provisional")
        : version("provisional", "rated");
      const final = version("rated", "rated");
      assert.deepEqual([start, partial, provisional, final].map(needsPoll), [true, true, true, false]);
      assert.equal(placedRoleScore(start, "overall"), null, "do not display the 1000 seed");
      assert.equal(placedRoleScore(partial, second), null);
      assert.equal(placedRoleScore(partial, first), first === "overall" ? 1100 : 1170);
      assert.equal(STATUS_LABELS[roleStatus(provisional, second)], "Provisional");
      assert.equal(placedRoleScore(provisional, second), second === "overall" ? 1100 : 1170);
      assert.equal(ratedDelta(provisional, before, second), null);
      assert.equal(ratedDelta(final, { ...provisional, id: "prev" }, second), null);
      assert.equal(ratedDelta(final, before, second), second === "overall" ? 79 : 149);
      assert.equal(ratedDelta(final, undefined, first), null);
      assert.equal(ratedDelta(final, final, first), null);
    });

    test(`${first} fails; ${second} survives the retry`, async (t) => {
      const failed = first === "overall" ? version("error", "rated") : version("rated", "error");
      assert.equal(needsPoll(failed), false);
      assert.equal(STATUS_LABELS[roleStatus(failed, first)], "Rating failed");
      assert.equal(placedRoleScore(failed, first), null);
      assert.equal(ratedDelta(failed, before, first), null);
      assert.notEqual(ratedDelta(failed, before, second), null);
      // A concurrent response for the other ladder may already be newer than this POST.
      const request = t.mock.method(globalThis, "fetch", async (path, options) => {
        assert.equal(path, `/api/ladder/versions/${failed.id}/fields/${first}`);
        assert.equal(options.method, "POST");
        return Response.json(version("placing", "placing"));
      });
      const response = await rateField(failed.id, first);
      assert.equal(request.mock.callCount(), 1);
      const retry = applyRetry(failed, response, first);
      assert.equal(roleStatus(retry, first), "placing");
      assert.equal(roleStatus(retry, second), "rated");
      assert.equal(needsPoll(retry), true);
      const recovered = applyRetry(retry, version("rated", "rated"), first);
      assert.equal(needsPoll(recovered), false);
      assert.equal(roleStatus(recovered, first), "rated");
    });
  }

  test("both ladders can fail and restart independently", () => {
    const partial = version("error", "provisional");
    assert.equal(needsPoll(partial), true);
    const failed = version("error", "error");
    const one = applyRetry(failed, version("placing", "error"), "overall");
    const both = applyRetry(one, version("error", "placing"), "software");
    assert.deepEqual(publicationRoles(both).map((role) => roleStatus(both, role)), ["placing", "placing"]);
  });

  test("a major retry that completes immediately also supplies quality scores", () => {
    const failed = version("error", "error");
    failed.categories = {};
    const response = version("error", "rated");
    response.categories = { impact: 1085 };
    const complete = applyRetry(failed, response, "software");
    assert.equal(needsPoll(complete), false);
    assert.deepEqual(complete.categories, response.categories);
    const newer = version("rated", "error");
    newer.categories = { impact: 1130 };
    assert.deepEqual(applyRetry(newer, response, "software").categories, newer.categories);
  });

  test("a legacy upload has no implicit major; an explicit additional ladder is still followed", () => {
    const legacy = version("rated", "rated");
    legacy.discipline = "";
    legacy.standing.status = "unrated";
    legacy.fields.software = { status: null, elo: null, message: null };
    assert.deepEqual(publicationRoles(legacy), ["overall"]);
    assert.equal(needsPoll(legacy), false);
    legacy.fields.civil.status = "placing";
    assert.equal(needsPoll(legacy), true);
  });

  test("upload and publish immediately return the saved snapshot, without polling", async (t) => {
    const snapshot = version("placing", "error");
    const paths: string[] = [];
    t.mock.method(globalThis, "fetch", async (path, options) => {
      paths.push(path);
      assert.equal(options.method, "POST");
      return Response.json(snapshot);
    });
    assert.deepEqual(await uploadResume(new File(["resume"], "sample.txt")), snapshot);
    assert.deepEqual(await publishVersion(snapshot.id), snapshot);
    assert.deepEqual(paths, ["/api/ladder/versions", `/api/ladder/versions/${snapshot.id}/publish`]);
  });
});

describe("history and recovery", () => {
  test("SSR distinguishes failed reads, signed out and an empty history", async (t) => {
    const options = { origin: "https://example.test", cookie: "test=fixture" };
    let accountStatus = 401;
    let historyStatus = 200;
    t.mock.method(globalThis, "fetch", async (path, init) => {
      assert.equal(init.headers.cookie, options.cookie);
      assert.equal(init.cache, "no-store");
      if (path === `${options.origin}/me`) return Response.json(user, { status: accountStatus });
      assert.equal(path, `${options.origin}/versions`);
      return Response.json([], { status: historyStatus });
    });
    assert.deepEqual(await readLadder(options), { user: null, history: [], offline: false });
    historyStatus = 500;
    assert.deepEqual(await readLadder(options), { user: null, history: [], offline: true });
    accountStatus = 200;
    assert.deepEqual(await readLadder(options), { user, history: [], offline: true });
    historyStatus = 200;
    assert.deepEqual(await readLadder(options), { user, history: [], offline: false });
    accountStatus = 503;
    assert.deepEqual(await readLadder(options), { user: null, history: [], offline: true });
  });

  test("recover a failed account read, then a transient history error", async (t) => {
    const snapshots: LadderSnapshot[] = [];
    const reader = createHistoryReader();
    const record = (next: LadderSnapshot) => snapshots.push(next);
    let broken = "/me";
    t.mock.method(globalThis, "fetch", async (path: string) => {
      if (path.endsWith(broken)) throw new Error("offline");
      return Response.json(path.endsWith("/me") ? user : [versionPayload]);
    });
    await reader.refresh(null, record);
    assert.deepEqual(snapshots[0], { user: null, history: [], offline: true });
    broken = "/versions";
    await reader.refresh(null, record);
    assert.deepEqual(snapshots[1], { user, history: [], offline: true });
    broken = "/none";
    await reader.refresh(user, record);
    assert.deepEqual(snapshots[2], { user, history: [versionPayload], offline: false });
  });

  test("an empty poll checks the session before treating history as empty", async (t) => {
    let signedIn = true;
    t.mock.method(globalThis, "fetch", async (path: string) =>
      path.endsWith("/me") ? Response.json(user, { status: signedIn ? 200 : 401 }) : Response.json([]),
    );
    assert.deepEqual(await readLadder({ user }), { user, history: [], offline: false });
    signedIn = false;
    assert.deepEqual(await readLadder({ user }), { user: null, history: [], offline: false });
  });

  test("coalesce slow polls and discard reads invalidated by mutations or logout", async (t) => {
    const snapshots: LadderSnapshot[] = [];
    const reader = createHistoryReader();
    const record = (next: LadderSnapshot) => snapshots.push(next);
    const pending = Promise.withResolvers<Response>();
    const request = t.mock.method(globalThis, "fetch", () => pending.promise);
    const slow = reader.refresh(user, record);
    assert.equal(reader.refresh(user, record), slow);
    assert.equal(request.mock.callCount(), 1);
    reader.invalidate();
    pending.resolve(Response.json([versionPayload]));
    await slow;
    assert.equal(snapshots.length, 0);
    request.mock.mockImplementation(async () => Response.json([versionPayload]));
    await reader.refresh(user, record);
    assert.equal(snapshots.length, 1);
  });
});
