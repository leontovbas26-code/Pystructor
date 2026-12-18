"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {
  BUILD_REQUEST_LABEL,
  BUILD_REQUEST_MARKER,
  MAX_BUILD_REQUESTS_PER_ACCOUNT_PER_HOUR,
  countRecentBuildRequests,
  scanRecentBuildRequests,
  runPerAccountBuildQuotaCheck,
} = require("../scripts/online-build-quota.js");

const NOW = Date.parse("2026-12-18T12:00:00.000Z");
const CUTOFF = NOW - 60 * 60 * 1000;

function makeIssue(number, {
  createdAt = new Date(NOW - 30 * 60 * 1000).toISOString(),
  body = BUILD_REQUEST_MARKER,
  labels = [],
  pullRequest = false,
  user = `person-${number}`,
  userId = number,
} = {}) {
  const author = { login: user };
  if (userId !== null) author.id = userId;
  const issue = { number, created_at: createdAt, body, labels, user: author };
  if (pullRequest) issue.pull_request = { url: "https://api.github.com/repos/example/project/pulls/1" };
  return issue;
}

function makeContext(issue) {
  return {
    actor: issue.user.login,
    repo: { owner: "example", repo: "project" },
    payload: { issue },
  };
}

function makeMock({ pages = [[]], addLabels, createLabel, createComment } = {}) {
  const calls = { list: [], labels: [], createdLabels: [], comments: [] };
  const github = {
    rest: {
      issues: {
        addLabels: async (args) => {
          calls.labels.push(args);
          if (addLabels) return addLabels(args, calls);
          return { data: [] };
        },
        createLabel: async (args) => {
          calls.createdLabels.push(args);
          if (createLabel) return createLabel(args, calls);
          return { data: args };
        },
        listForRepo: async (args) => {
          calls.list.push(args);
          return { data: pages[args.page - 1] || [] };
        },
        createComment: async (args) => {
          calls.comments.push(args);
          if (createComment) return createComment(args, calls);
          return { data: args };
        },
      },
    },
  };
  const outputs = {};
  const warnings = [];
  const core = {
    setOutput: (key, value) => { outputs[key] = value; },
    warning: (message) => warnings.push(message),
  };
  return { github, core, calls, outputs, warnings };
}

test("the hourly quota is ten requests per GitHub account", () => {
  assert.equal(MAX_BUILD_REQUESTS_PER_ACCOUNT_PER_HOUR, 10);
  const requests = Array.from({ length: 9 }, (_, index) =>
    makeIssue(index + 1, { user: index % 2 ? "alice" : "ALICE", userId: 42 })
  );
  const requestsFromOtherAccounts = Array.from({ length: 8 }, (_, index) =>
    makeIssue(index + 10, { user: `other-${index}`, userId: 100 + index })
  );
  const current = makeIssue(18, { user: "alice", userId: 42 });
  assert.equal(countRecentBuildRequests([...requests, ...requestsFromOtherAccounts], current, CUTOFF), 10);
});

test("counts labeled requests for this account after cleanup and ignores other accounts, PRs, old issues, and newer issue numbers", () => {
  const recentLabeled = makeIssue(3, {
    body: "Payload replaced during cleanup.",
    labels: [{ name: BUILD_REQUEST_LABEL }],
    user: "alice",
    userId: 42,
  });
  const current = makeIssue(8, { user: "alice", userId: 42 });
  const issues = [
    recentLabeled,
    makeIssue(4, { body: "ordinary issue", user: "alice", userId: 42 }),
    makeIssue(5, { pullRequest: true, user: "alice", userId: 42 }),
    makeIssue(6, { createdAt: new Date(CUTOFF - 1).toISOString(), user: "alice", userId: 42 }),
    makeIssue(7, { user: "bob", userId: 99 }),
    makeIssue(8, { user: "alice", userId: 999 }),
    makeIssue(9, { user: "alice", userId: 42 }),
    current,
    current,
  ];
  assert.equal(countRecentBuildRequests(issues, current, CUTOFF), 2);
});

test("falls back to a case-insensitive login when account IDs are absent", () => {
  const earlier = makeIssue(1, { user: "Alice", userId: null });
  const current = makeIssue(2, { user: "ALICE", userId: null });
  assert.equal(countRecentBuildRequests([earlier], current, CUTOFF), 2);
});

test("uses the current issue event as a fallback when the issue list is stale", () => {
  const current = makeIssue(7, { user: "alice", userId: 42 });
  assert.equal(countRecentBuildRequests([], current, CUTOFF), 1);
});

test("allows the tenth request for an account and persists the quota label", async () => {
  const prior = Array.from({ length: 9 }, (_, index) =>
    makeIssue(index + 1, { user: "alice", userId: 42 })
  );
  const current = makeIssue(10, { user: "alice", userId: 42 });
  const mock = makeMock({ pages: [[...prior, current]] });
  const result = await runPerAccountBuildQuotaCheck({
    github: mock.github,
    context: makeContext(current),
    core: mock.core,
    now: NOW,
  });

  assert.equal(result.allowed, true);
  assert.equal(result.count, 10);
  assert.equal(mock.outputs.allowed, "true");
  assert.equal(mock.calls.labels.length, 1);
  assert.equal(mock.calls.labels[0].labels[0], BUILD_REQUEST_LABEL);
  assert.equal(mock.calls.comments.length, 0);
});

test("denies the eleventh request for the same account without starting the Windows runner", async () => {
  const prior = Array.from({ length: 10 }, (_, index) =>
    makeIssue(index + 1, { user: "alice", userId: 42 })
  );
  const current = makeIssue(11, { user: "alice", userId: 42 });
  const mock = makeMock({ pages: [[...prior, current]] });
  const result = await runPerAccountBuildQuotaCheck({
    github: mock.github,
    context: makeContext(current),
    core: mock.core,
    now: NOW,
  });

  assert.equal(result.allowed, false);
  assert.equal(result.count, 11);
  assert.equal(mock.outputs.allowed, "false");
  assert.match(mock.calls.comments[0].body, /10 заявок.*аккаунт GitHub/);
  assert.match(mock.calls.comments[0].body, /Windows runner не запускался/);
});

test("another account keeps its own quota while one account submits a simultaneous burst", async () => {
  const requests = Array.from({ length: 11 }, (_, index) =>
    makeIssue(index + 1, { user: "alice", userId: 42 })
  );
  const otherAccount = makeIssue(12, { user: "bob", userId: 73 });
  const mock = makeMock({ pages: [[...requests, otherAccount]] });
  const results = await Promise.all(requests.map((issue) => runPerAccountBuildQuotaCheck({
    github: mock.github,
    context: makeContext(issue),
    core: mock.core,
    now: NOW,
  })));
  const otherResult = await runPerAccountBuildQuotaCheck({
    github: mock.github,
    context: makeContext(otherAccount),
    core: mock.core,
    now: NOW,
  });

  assert.equal(results.filter((result) => result.allowed).length, 10);
  assert.equal(results.filter((result) => !result.allowed).length, 1);
  assert.equal(otherResult.allowed, true);
  assert.equal(otherResult.count, 1);
  assert.equal(mock.calls.comments.length, 1);
});

test("fails closed when the full rolling window cannot be scanned", async () => {
  const current = makeIssue(5, { user: "alice", userId: 42 });
  const mock = makeMock({ pages: [
    [makeIssue(4, { body: "ordinary", user: "alice", userId: 42 }), makeIssue(3, { body: "ordinary", user: "alice", userId: 42 })],
    [makeIssue(2, { body: "ordinary", user: "alice", userId: 42 }), makeIssue(1, { body: "ordinary", user: "alice", userId: 42 })],
  ] });
  const result = await scanRecentBuildRequests({
    github: mock.github,
    owner: "example",
    repo: "project",
    currentIssue: current,
    cutoff: CUTOFF,
    pageSize: 2,
    maxPages: 2,
  });
  assert.deepEqual(result, { count: 1, complete: false, exceeded: false });
});

test("handles two workflows racing to create the repository label", async () => {
  let addAttempts = 0;
  const mock = makeMock({
    addLabels: async () => {
      addAttempts += 1;
      if (addAttempts === 1) throw Object.assign(new Error("label missing"), { status: 404 });
      return { data: [] };
    },
    createLabel: async () => { throw Object.assign(new Error("label already exists"), { status: 422 }); },
  });
  const current = makeIssue(1, { user: "alice", userId: 42 });
  const result = await runPerAccountBuildQuotaCheck({
    github: mock.github,
    context: makeContext(current),
    core: mock.core,
    now: NOW,
  });

  assert.equal(result.allowed, true);
  assert.equal(addAttempts, 2);
  assert.equal(mock.calls.createdLabels[0].name, BUILD_REQUEST_LABEL);
});
