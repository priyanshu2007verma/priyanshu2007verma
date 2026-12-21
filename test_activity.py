from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from generate_activity import select_events, render_svg


class ActivityTests(unittest.TestCase):
    def event(self, name, public=True, kind="PushEvent", date="2026-12-19T10:00:00Z"):
        return {"public":public, "repo":{"name":name}, "type":kind, "created_at":date}

    def test_public_rows_and_profile_exclusion(self):
        owner = "sample-user"
        events = [
            self.event("sample-user/sample-user"),
            self.event("sample-user/private-project", False),
            self.event("sample-user/public-project"),
            self.event("sample-user/public-project"),
            self.event("sample-user/other-project", kind="PullRequestEvent"),
            self.event("sample-user/a<&b"),
            self.event("sample-user/invalid-date", date="nonsense"),
            None,
        ]
        self.assertEqual(select_events(events, owner), [
            ("2026-12-19", "push", "sample-user/public-project"),
            ("2026-12-19", "pull request", "sample-user/other-project"),
        ])

    def test_svg_valid_and_escaped(self):
        svg = render_svg([("2026-12-19", "issue", "example/<unsafe>&")])
        ET.fromstring(svg)
        self.assertIn("&lt;unsafe&gt;&amp;", svg)
        self.assertNotIn("<script", svg)

    def test_empty_states(self):
        for initialized in (True, False):
            svg = render_svg([], not_initialized=initialized)
            ET.fromstring(svg)
            self.assertIn("No events have been fetched" if initialized else "No matching public", svg)

    def test_only_public_event_types(self):
        result = select_events([self.event("a/b", kind="UnknownEvent"), self.event("a/b", kind="ReleaseEvent")], "owner")
        self.assertEqual(result, [("2026-12-19", "release", "a/b")])


if __name__ == "__main__":
    unittest.main()
