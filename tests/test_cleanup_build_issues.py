import unittest
from datetime import datetime, timedelta, timezone

from pystructor_app.cleanup_build_issues import (
    BUILD_REQUEST_MARKER,
    CLEANED_BODY,
    CLEANED_MARKER,
    CLEANED_TITLE,
    PAYLOAD_MARKER_PREFIX,
    cleanup_update_for_issue,
)


class BuildIssueCleanupTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
        self.issue = {
            "number": 42,
            "title": "[Pystructor Build] private app name",
            "body": (
                f"{BUILD_REQUEST_MARKER}\n"
                f"{PAYLOAD_MARKER_PREFIX}gzip:ENCODED_CANVAS_DATA -->"
            ),
            "created_at": (self.now - timedelta(hours=1, minutes=1)).isoformat(),
            "state": "open",
        }

    def test_expired_build_issue_is_closed_and_payload_is_scrubbed(self):
        patch = cleanup_update_for_issue(self.issue, now=self.now)
        self.assertEqual(
            patch,
            {"title": CLEANED_TITLE, "body": CLEANED_BODY, "state": "closed"},
        )
        self.assertNotIn("ENCODED_CANVAS_DATA", patch["body"])
        self.assertIn("ссылкой на artifact сохранены", patch["body"])

    def test_request_is_not_cleaned_before_one_hour(self):
        self.issue["created_at"] = (self.now - timedelta(minutes=59, seconds=59)).isoformat()
        self.assertIsNone(cleanup_update_for_issue(self.issue, now=self.now))

    def test_issue_created_exactly_one_hour_ago_is_eligible(self):
        self.issue["created_at"] = (self.now - timedelta(hours=1)).isoformat()
        self.assertIsNotNone(cleanup_update_for_issue(self.issue, now=self.now))

    def test_unrelated_issues_and_pull_requests_are_ignored(self):
        unrelated = {**self.issue, "body": "ordinary issue"}
        pull_request = {**self.issue, "pull_request": {"url": "https://api.github.com/pulls/42"}}
        self.assertIsNone(cleanup_update_for_issue(unrelated, now=self.now))
        self.assertIsNone(cleanup_update_for_issue(pull_request, now=self.now))

    def test_already_scrubbed_and_invalid_timestamps_are_ignored(self):
        scrubbed = {**self.issue, "body": CLEANED_BODY}
        invalid_date = {**self.issue, "created_at": "not-a-date"}
        self.assertIsNone(cleanup_update_for_issue(scrubbed, now=self.now))
        self.assertIsNone(cleanup_update_for_issue(invalid_date, now=self.now))

    def test_closed_requests_are_still_scrubbed(self):
        closed_issue = {**self.issue, "state": "closed"}
        self.assertIsNotNone(cleanup_update_for_issue(closed_issue, now=self.now))


if __name__ == "__main__":
    unittest.main()
