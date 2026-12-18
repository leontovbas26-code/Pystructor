"""Close expired online-build issues and scrub their current canvas payload.

GitHub still retains comments (including the result/artifact link), while the
issue title/body are replaced after one hour. This cannot erase GitHub edit
history or Actions logs; it only removes the payload from the current issue.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from typing import Any, Iterator

BUILD_REQUEST_MARKER = "<!-- pystructor-online-build:v1 -->"
PAYLOAD_MARKER_PREFIX = "<!-- pystructor-online-build-payload:v1:"
CLEANED_MARKER = "<!-- pystructor-online-build-cleaned:v1 -->"
CLEANUP_AGE = timedelta(hours=1)
CLEANED_TITLE = "[Pystructor Build] Request closed"
CLEANED_BODY = "\n".join(
    (
        CLEANED_MARKER,
        "Эта заявка автоматически закрыта примерно через час после создания.",
        "Текущее описание с данными холста очищено. Комментарии с результатом и ссылкой на artifact сохранены; artifact хранится 7 дней.",
        "GitHub может сохранять историю изменений issue и журналы GitHub Actions.",
    )
)
PAGE_SIZE = 100


def cleanup_update_for_issue(
    issue: dict[str, Any], *, now: datetime | None = None
) -> dict[str, str] | None:
    """Return the title/body/state patch for an expired Pystructor build issue."""
    if not isinstance(issue, dict) or "pull_request" in issue:
        return None

    body = issue.get("body")
    if (
        not isinstance(body, str)
        or BUILD_REQUEST_MARKER not in body
        or PAYLOAD_MARKER_PREFIX not in body
        or CLEANED_MARKER in body
    ):
        return None

    created_at_value = issue.get("created_at")
    if not isinstance(created_at_value, str):
        return None
    try:
        created_at = datetime.fromisoformat(created_at_value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)
    created_at = created_at.astimezone(timezone.utc)

    if now - created_at < CLEANUP_AGE:
        return None

    return {
        "title": CLEANED_TITLE,
        "body": CLEANED_BODY,
        "state": "closed",
    }


class GitHubIssuesClient:
    """Small standard-library client for listing and updating repository issues."""

    def __init__(self, token: str, repository: str, api_url: str | None = None) -> None:
        parts = repository.split("/", maxsplit=1)
        if len(parts) != 2 or not all(parts):
            raise ValueError("GITHUB_REPOSITORY must have the form owner/repository.")
        self.owner, self.repository = parts
        self.token = token
        self.api_url = (api_url or "https://api.github.com").rstrip("/")
        self.repo_path = f"/repos/{quote(self.owner, safe='')}/{quote(self.repository, safe='')}"

    def _request(self, method: str, path: str, payload: dict[str, str] | None = None) -> Any:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.api_url}{self.repo_path}/{path.lstrip('/')}",
            data=data,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "User-Agent": "Pystructor-build-issue-cleanup",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Content-Type": "application/json; charset=utf-8"} if data is not None else {}),
            },
            method=method,
        )
        try:
            with urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise RuntimeError(f"GitHub API {method} request failed with HTTP {exc.code}.") from exc
        except URLError as exc:
            raise RuntimeError(f"Could not reach the GitHub API: {exc.reason}.") from exc

    def list_issues(self) -> Iterator[dict[str, Any]]:
        page = 1
        while True:
            query = urlencode(
                {
                    "state": "all",
                    "sort": "created",
                    "direction": "desc",
                    "per_page": PAGE_SIZE,
                    "page": page,
                }
            )
            issues = self._request("GET", f"issues?{query}")
            if not isinstance(issues, list):
                raise RuntimeError("GitHub returned an invalid issues list.")
            yield from issues
            if len(issues) < PAGE_SIZE:
                return
            page += 1

    def update_issue(self, issue_number: int, payload: dict[str, str]) -> None:
        self._request("PATCH", f"issues/{issue_number}", payload)


def cleanup_expired_issues(client: GitHubIssuesClient, *, now: datetime | None = None) -> tuple[int, int]:
    """Scan the repository and close/scrub expired requests; return scanned/updated counts."""
    scanned = 0
    updated = 0
    for issue in client.list_issues():
        scanned += 1
        patch = cleanup_update_for_issue(issue, now=now)
        if patch is None:
            continue
        issue_number = issue.get("number")
        if not isinstance(issue_number, int):
            continue
        client.update_issue(issue_number, patch)
        updated += 1
        print(f"Closed and scrubbed expired Pystructor build issue #{issue_number}.")
    return scanned, updated


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repository:
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are required.", file=sys.stderr)
        return 2

    try:
        client = GitHubIssuesClient(
            token,
            repository,
            api_url=os.environ.get("GITHUB_API_URL") or "https://api.github.com",
        )
        scanned, updated = cleanup_expired_issues(client)
    except (ValueError, RuntimeError) as exc:
        print(f"Issue cleanup failed: {exc}", file=sys.stderr)
        return 1

    print(f"Scanned {scanned} issue(s); cleaned {updated} expired build request(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
