"use strict";

const BUILD_REQUEST_MARKER = "<!-- pystructor-online-build:v1 -->";
const BUILD_REQUEST_LABEL = "pystructor-online-build";
const MAX_BUILD_REQUESTS_PER_ACCOUNT_PER_HOUR = 10;
const PAGE_SIZE = 100;
const MAX_PAGES = 20;
const HOUR_MS = 60 * 60 * 1000;

function issueHasBuildMarker(issue) {
  return typeof issue?.body === "string" && issue.body.includes(BUILD_REQUEST_MARKER);
}

function issueHasBuildLabel(issue) {
  return Array.isArray(issue?.labels) && issue.labels.some((label) =>
    (typeof label === "string" ? label : label?.name) === BUILD_REQUEST_LABEL
  );
}

function normalizeLogin(login) {
  return typeof login === "string" ? login.trim().toLowerCase() : "";
}

function normalizeUserId(id) {
  if (Number.isSafeInteger(id) && id >= 0) return String(id);
  if (typeof id === "string" && /^\d+$/.test(id)) return id;
  return null;
}

function accountIdentityFor(issue, fallbackLogin = "") {
  const userId = normalizeUserId(issue?.user?.id);
  const login = normalizeLogin(issue?.user?.login) || normalizeLogin(fallbackLogin);
  if (userId === null && !login) throw new TypeError("The GitHub account could not be identified.");
  return { userId, login };
}

function belongsToAccount(issue, identity) {
  const issueUserId = normalizeUserId(issue?.user?.id);
  if (identity.userId !== null && issueUserId !== null) {
    return identity.userId === issueUserId;
  }
  return Boolean(identity.login && normalizeLogin(issue?.user?.login) === identity.login);
}

function isRecentBuildRequest(issue, cutoff, currentIssueNumber, identity) {
  // The body marker covers requests whose workflow has not labeled them yet;
  // the repository label survives payload scrubbing and later body edits.
  if (!issue || issue.pull_request || !Number.isInteger(issue.number) || issue.number > currentIssueNumber) {
    return false;
  }
  if (!belongsToAccount(issue, identity)) return false;
  if (!issueHasBuildMarker(issue) && !issueHasBuildLabel(issue)) return false;
  const createdAt = Date.parse(issue.created_at);
  return Number.isFinite(createdAt) && createdAt >= cutoff;
}

function countRecentBuildRequests(issues, currentIssue, cutoff, actorLogin = "") {
  if (!Array.isArray(issues)) throw new TypeError("Issues must be an array.");
  const currentIssueNumber = currentIssue?.number;
  if (!Number.isInteger(currentIssueNumber)) throw new TypeError("The current issue number is invalid.");
  if (!Number.isFinite(cutoff)) throw new TypeError("The build quota cutoff must be a timestamp.");
  const identity = accountIdentityFor(currentIssue, actorLogin);

  const requestNumbers = new Set();
  for (const issue of issues) {
    if (isRecentBuildRequest(issue, cutoff, currentIssueNumber, identity)) requestNumbers.add(issue.number);
  }
  // Use the event snapshot as a fallback if GitHub's issue listing has not
  // surfaced this just-opened issue yet, or its body was edited before labeling.
  if (isRecentBuildRequest(currentIssue, cutoff, currentIssueNumber, identity)) {
    requestNumbers.add(currentIssueNumber);
  }
  return requestNumbers.size;
}

async function ensureBuildRequestLabel(github, owner, repo, issueNumber) {
  const addLabel = () => github.rest.issues.addLabels({
    owner,
    repo,
    issue_number: issueNumber,
    labels: [BUILD_REQUEST_LABEL],
  });

  try {
    await addLabel();
    return;
  } catch (error) {
    if (![404, 422].includes(error?.status)) throw error;
  }

  try {
    await github.rest.issues.createLabel({
      owner,
      repo,
      name: BUILD_REQUEST_LABEL,
      color: "1d76db",
      description: "Pystructor online-build request; retained for hourly quota checks.",
    });
  } catch (error) {
    // Two first-time requests can race to create the same repository label.
    if (error?.status !== 422) throw error;
  }
  await addLabel();
}

async function scanRecentBuildRequests({
  github,
  owner,
  repo,
  currentIssue,
  actorLogin = "",
  cutoff,
  pageSize = PAGE_SIZE,
  maxPages = MAX_PAGES,
  maxRequests = MAX_BUILD_REQUESTS_PER_ACCOUNT_PER_HOUR,
}) {
  const currentIssueNumber = currentIssue?.number;
  if (!Number.isInteger(currentIssueNumber)) throw new TypeError("The current issue number is invalid.");
  if (!Number.isFinite(cutoff)) throw new TypeError("The build quota cutoff must be a timestamp.");
  const identity = accountIdentityFor(currentIssue, actorLogin);

  // Issue numbers provide a stable tie-breaker for simultaneous submissions:
  // each run counts its account's own request and earlier ones, never later ones.
  const requestNumbers = new Set();
  if (isRecentBuildRequest(currentIssue, cutoff, currentIssueNumber, identity)) {
    requestNumbers.add(currentIssueNumber);
  }

  for (let page = 1; page <= maxPages; page += 1) {
    const response = await github.rest.issues.listForRepo({
      owner,
      repo,
      state: "all",
      sort: "created",
      direction: "desc",
      per_page: pageSize,
      page,
    });
    const issues = response?.data;
    if (!Array.isArray(issues)) throw new Error("GitHub returned an invalid issues list.");

    for (const issue of issues) {
      if (isRecentBuildRequest(issue, cutoff, currentIssueNumber, identity)) requestNumbers.add(issue.number);
    }

    const count = requestNumbers.size;
    if (count > maxRequests) return { count, complete: false, exceeded: true };

    const oldestCreatedAt = issues.length ? Date.parse(issues[issues.length - 1].created_at) : NaN;
    if (issues.length < pageSize || (Number.isFinite(oldestCreatedAt) && oldestCreatedAt < cutoff)) {
      return { count, complete: true, exceeded: false };
    }
  }

  return { count: requestNumbers.size, complete: false, exceeded: requestNumbers.size > maxRequests };
}

async function runPerAccountBuildQuotaCheck({ github, context, core, now = Date.now() }) {
  const issue = context.payload.issue;
  const { owner, repo } = context.repo;
  const cutoff = now - HOUR_MS;
  let allowed = false;
  let result;
  let failureReason = "incomplete";

  try {
    await ensureBuildRequestLabel(github, owner, repo, issue.number);
    result = await scanRecentBuildRequests({
      github,
      owner,
      repo,
      currentIssue: issue,
      actorLogin: context.actor,
      cutoff,
    });
    allowed = result.complete && !result.exceeded;
    failureReason = result.exceeded ? "limit" : "incomplete";
  } catch (error) {
    core.warning(`Could not safely check the per-account online-build quota: ${error?.message || error}`);
    failureReason = "unavailable";
  }

  core.setOutput("allowed", String(allowed));
  if (!allowed) {
    const body = failureReason === "limit"
      ? "⏳ Достигнут лимит Pystructor: не более 10 заявок на онлайн-сборку за скользящий час на аккаунт GitHub. Windows runner не запускался; попробуйте позже."
      : "⏳ Не удалось безопасно проверить лимит онлайн-сборки для аккаунта GitHub. Windows runner не запускался; попробуйте позже.";
    await github.rest.issues.createComment({
      owner,
      repo,
      issue_number: issue.number,
      body,
    });
  }

  return { allowed, count: result?.count ?? null, failureReason };
}

module.exports = {
  BUILD_REQUEST_MARKER,
  BUILD_REQUEST_LABEL,
  MAX_BUILD_REQUESTS_PER_ACCOUNT_PER_HOUR,
  countRecentBuildRequests,
  scanRecentBuildRequests,
  runPerAccountBuildQuotaCheck,
};
