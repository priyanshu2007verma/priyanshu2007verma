"""Render a compact, privacy-conscious terminal feed from PUBLIC GitHub events.

The workflow requests only the public events endpoint; it does not read private
repositories, issue text, user profiles, commit messages, or credentials.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

EVENT_LABELS = {
    "PushEvent": "push",
    "PullRequestEvent": "pull request",
    "IssuesEvent": "issue",
    "CreateEvent": "created",
    "ReleaseEvent": "release",
    "ForkEvent": "fork",
}
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
USER_RE = re.compile(r"^[A-Za-z0-9-]{1,39}$")


def fetch_public_events(username: str) -> list:
    if not USER_RE.fullmatch(username):
        raise ValueError("Invalid GitHub username")
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-profile-public-activity",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(
        f"https://api.github.com/users/{quote(username, safe='')}/events/public?per_page=30",
        headers=headers,
    )
    with urlopen(request, timeout=20) as response:
        result = json.load(response)
    if not isinstance(result, list):
        raise ValueError("Expected a public event list")
    return result


def select_events(events: list, username: str, limit: int = 4) -> list[tuple[str, str, str]]:
    rows = []
    seen = set()
    for item in events:
        if not isinstance(item, dict) or item.get("public") is not True:
            continue
        label = EVENT_LABELS.get(item.get("type"))
        repository = item.get("repo")
        if not isinstance(repository, dict):
            continue
        name = repository.get("name")
        # Exclude the profile repository so its own automated refresh never
        # creates a self-repeating activity feed.
        if (not label or not isinstance(name, str) or
                not REPO_RE.fullmatch(name) or
                name.lower() == f"{username}/{username}".lower()):
            continue
        try:
            date = datetime.fromisoformat(item["created_at"].replace("Z", "+00:00")).date().isoformat()
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        row = (date, label, name)
        if row in seen:
            continue
        seen.add(row)
        rows.append(row)
        if len(rows) >= limit:
            break
    return rows


def render_svg(rows: list[tuple[str, str, str]], *, not_initialized: bool = False) -> str:
    height = 260
    # Static content remains legible even if the image renderer disables SMIL.
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 260" role="img" aria-labelledby="title desc">',
        '<title id="title">Recent public GitHub activity</title>',
        '<desc id="desc">Recent public repository events, excluding this profile repository.</desc>',
        '<rect width="1080" height="260" rx="12" fill="#050906"/>',
        '<rect x="1" y="1" width="1078" height="258" rx="12" fill="none" stroke="#24472b" stroke-width="2"/>',
        '<rect x="10" y="10" width="1060" height="39" rx="5" fill="#101b12"/>',
        '<rect x="26" y="24" width="10" height="10" rx="2" fill="#39d353"/>',
        '<g font-family="DejaVu Sans Mono,monospace" font-size="15">',
        '<text x="47" y="35" fill="#b7f6c1" font-weight="700">git activity --public</text>',
        '<text x="1054" y="35" text-anchor="end" fill="#76a882">PUBLIC EVENTS</text>',
        '<text x="28" y="77" fill="#76a882">DATE</text>',
        '<text x="214" y="77" fill="#76a882">EVENT</text>',
        '<text x="407" y="77" fill="#76a882">REPOSITORY</text>',
        '<path d="M28 87H1052" stroke="#24472b"/>',
    ]
    if not_initialized:
        svg.append('<text x="28" y="123" fill="#b7f6c1">Run the optional profile activity workflow to load real public events.</text>')
        svg.append('<text x="28" y="156" fill="#76a882">No events have been fetched yet.</text>')
    elif not rows:
        svg.append('<text x="28" y="123" fill="#b7f6c1">No matching public repository events in the returned feed.</text>')
    else:
        for i, (date, label, name) in enumerate(rows):
            y = 112 + i * 31
            # Standard SVG animation only; no scripts, network, or HTML.
            svg.append(f'<rect x="20" y="{y-19}" width="1040" height="26" rx="3" fill="#122c18" opacity="0"><animate attributeName="opacity" values="0;0.75;0" begin="{i*1.3}s" dur="5.2s" repeatCount="indefinite"/></rect>')
            # Escape every API-provided text string; crop long repo names.
            display = name[:60] + ("…" if len(name) > 60 else "")
            svg.append(f'<text x="28" y="{y}" fill="#9cbda3">{escape(date)}</text>')
            svg.append(f'<text x="214" y="{y}" fill="#39d353">{escape(label)}</text>')
            svg.append(f'<text x="407" y="{y}" fill="#b7f6c1">{escape(display)}</text>')
    svg.extend([
        '<path d="M28 228H1052" stroke="#24472b"/>',
        '<text x="28" y="247" fill="#76a882" font-size="12">PUBLIC EVENT FEED · PERIODIC REFRESH · NOT A REAL-TIME LOG</text>',
        '</g></svg>',
    ])
    return "".join(svg)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", default="priyanshu2007verma")
    parser.add_argument("--output", type=Path, default=Path("assets/profile/activity-ticker.svg"))
    parser.add_argument("--initialize", action="store_true", help="Create a neutral empty-state image without network access.")
    args = parser.parse_args()
    if args.initialize:
        content = render_svg([], not_initialized=True)
    else:
        # Fetch first, write only after a successful request. Existing data is
        # preserved when the API is unreachable or returns an error.
        events = fetch_public_events(args.username)
        content = render_svg(select_events(events, args.username))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".svg.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(args.output)


if __name__ == "__main__":
    main()
