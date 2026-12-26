#!/usr/bin/env python3
"""Refresh the dynamic parts of index.html on every CI build.

Two sources are used:

* ``api.github.com/users/<user>``      -> the "(Public) Repos" / "Followers" numbers
* ``havaianasdestruido/sitemapping``   -> reports/repos.json, the star counts used to
                                         rank the repositories table and to build the
                                         per-repository detail popovers.

The script only rewrites the blocks between ``<!-- BEGIN:name -->`` and
``<!-- END:name -->`` markers in index.html, so the rest of the hand-written
markup is never touched -- and because the markers survive, every later build
can replace the same blocks again (the run is idempotent). Standard library only: the workflow does not need
``pip install``.

Exit status is non-zero when a marker is missing or a source cannot be read,
which stops the Pages deployment instead of publishing a half-updated page.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_USER = "havaianasdestruido"
DEFAULT_SITE = "index.html"
DEFAULT_MOBILE_SITE = "index.mobile.html"
DEFAULT_LIMIT = 5
DEFAULT_SOURCE = (
    "https://api.github.com/repos/havaianasdestruido/sitemapping/contents/reports/repos.json?ref=main"
)
DEFAULT_METADATA = (
    "https://api.github.com/repos/havaianasdestruido/sitemapping/contents/reports/metadata.json?ref=main"
)
SITEMAPPING_URL = "https://github.com/havaianasdestruido/sitemapping"
USER_AGENT = "havaianasdestruido.github.io-stats/1.0"
TIMEOUT = 30
ATTEMPTS = 3


class UpdateError(RuntimeError):
    """Raised when the page could not be refreshed."""


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------


def _opener(url: str, token: str | None) -> urllib.request.Request:
    request = urllib.request.Request(url)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("User-Agent", USER_AGENT)
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if token and urllib.parse.urlsplit(url).hostname == "api.github.com":
        request.add_header("Authorization", "Bearer " + token)
    return request


def _decode(payload: object) -> object:
    """A GitHub contents-API file object wraps base64; unwrap it."""

    if isinstance(payload, dict) and isinstance(payload.get("content"), str) and "encoding" in payload:
        try:
            # The contents API always labels ``content`` as base64 of UTF-8 bytes.
            raw = base64.b64decode(payload["content"], validate=False)
            return json.loads(raw.decode("utf-8"))
        except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise UpdateError(f"could not decode file payload: {error}") from error
    return payload


def fetch_json(url: str, token: str | None = None) -> object:
    """GET ``url`` and decode JSON, retrying transient failures."""

    last_error: Exception | None = None

    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(_opener(url, token), timeout=TIMEOUT) as response:
                return _decode(json.load(response))
        except urllib.error.HTTPError as error:
            last_error = error
            # 4xx (other than 429) will not get better by retrying.
            if 400 <= error.code < 500 and error.code != 429:
                raise UpdateError(f"GET {url} failed with HTTP {error.code}") from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = error

        if attempt < ATTEMPTS:
            time.sleep(attempt * 2)

    raise UpdateError(f"GET {url} failed after {ATTEMPTS} attempts: {last_error}")


# --------------------------------------------------------------------------
# Data shaping
# --------------------------------------------------------------------------


def rank_repositories(repositories: list[dict], limit: int) -> list[dict]:
    """Most-starred first; ties broken by forks, watchers and name for stability."""

    def stars(repo: dict) -> int:
        return int(repo.get("stars") or 0)

    ordered = sorted(
        repositories,
        key=lambda repo: (
            -stars(repo),
            -int(repo.get("forks") or 0),
            -int(repo.get("watchers") or 0),
            str(repo.get("name") or "").lower(),
        ),
    )
    return ordered[:limit]


def slug(value: str, fallback: str = "repo") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or fallback


def text(value: object, fallback: str = "—") -> str:
    if value is None:
        return fallback
    value = str(value).strip()
    return value if value else fallback


def date_only(value: object) -> str:
    if not isinstance(value, str) or len(value) < 10:
        return "—"
    return value[:10]


def human_number(value: object) -> str:
    number = int(value or 0)
    return f"{number:,}"


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def render_rows(repos: list[dict]) -> str:
    rows = []

    for index, repo in enumerate(repos):
        name = text(repo.get("name"))
        url = text(repo.get("url"), "#")
        language = text(repo.get("language"), "—")
        stars = human_number(repo.get("stars"))
        description = text(repo.get("description"), "No description.")
        popover_id = f"p-repo-{slug(name)}-{index}"

        rows.append(
            "\n".join(
                [
                    "<tr>",
                    "<td valign=\"top\">",
                    f'<a href="{html.escape(url, quote=True)}">',
                    f"<code>{html.escape(name)}</code>",
                    "</a>",
                    "<br>",
                    f'<button type="button" onclick="openLegacyPopover(\'{popover_id}\')">Details</button>',
                    "</td>",
                    f'<td valign="top">{html.escape(language)}</td>',
                    f'<td valign="top">{stars}</td>',
                    f'<td valign="top">{html.escape(description)}</td>',
                    "</tr>",
                ]
            )
        )

    return "\n\n".join(rows)


def render_popovers(repos: list[dict]) -> str:
    blocks = []

    for index, repo in enumerate(repos):
        name = text(repo.get("name"))
        popover_id = f"p-repo-{slug(name)}-{index}"
        title_id = f"t-{popover_id}"
        url = text(repo.get("url"), "#")

        facts = [
            ("Language", text(repo.get("language"))),
            ("Stars", human_number(repo.get("stars"))),
            ("Forks", human_number(repo.get("forks"))),
            ("Watchers", human_number(repo.get("watchers"))),
            ("Open issues", human_number(repo.get("open_issues"))),
            ("Created", date_only(repo.get("created_at"))),
            ("Updated", date_only(repo.get("updated_at"))),
        ]

        if repo.get("is_fork"):
            facts.append(("Fork of", text(repo.get("forked_from"), "unknown upstream")))
        if repo.get("is_archived"):
            facts.append(("State", "archived"))

        fact_rows = "\n".join(
            "<tr>"
            f'<th scope="row" align="left" valign="top">{html.escape(label)}</th>'
            f"<td>{html.escape(value)}</td>"
            "</tr>"
            for label, value in facts
        )

        blocks.append(
            "\n".join(
                [
                    f'<div id="{popover_id}"',
                    '     class="legacy-popover"',
                    '     role="dialog"',
                    '     aria-hidden="true"',
                    '     style="display: none;"',
                    f'     aria-labelledby="{title_id}">',
                    "",
                    '<table role="presentation" class="popover-frame">',
                    "<tbody>",
                    "<tr>",
                    '<td width="400">',
                    "",
                    f'<h3 id="{title_id}">{html.escape(name)}</h3>',
                    "",
                    f'<small>{html.escape(text(repo.get("description"), "No description."))}</small>',
                    "",
                    "<small>",
                    f'<table class="popover-details" aria-label="{html.escape(name, quote=True)} details">',
                    "<tbody>",
                    fact_rows,
                    "</tbody>",
                    "</table>",
                    "</small>",
                    "",
                    "<p>",
                    f'<a href="{html.escape(url, quote=True)}">Open on GitHub</a>',
                    "</p>",
                    "",
                    "<p>",
                    f'<button type="button" onclick="closeLegacyPopover(\'{popover_id}\')">',
                    "✕ Close",
                    "</button>",
                    "</p>",
                    "",
                    "</td>",
                    "</tr>",
                    "</tbody>",
                    "</table>",
                    "",
                    "</div>",
                ]
            )
        )

    return "\n\n".join(blocks)


def render_language_meters(repos: list[dict]) -> str:
    counts: dict[str, int] = {}

    for repo in repos:
        language = text(repo.get("language"), "Unknown")
        counts[language] = counts.get(language, 0) + 1

    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0].lower()))
    maximum = max(1, max(counts.values()) if counts else 1)
    rows = []

    for index, (language, count) in enumerate(ordered):
        meter_id = f"m-lang-{index}"
        optimum = str(min(maximum, 2))
        rows.append(
            "<tr>"
            f'<td><label for="{meter_id}">{html.escape(language)}</label></td>'
            "<td>"
            f'<meter id="{meter_id}" min="0" max="{maximum}" value="{count}" '
            f'low="1" high="{maximum}" optimum="{optimum}"></meter>'
            "</td>"
            "</tr>"
        )

    total_stars = sum(int(repo.get("stars") or 0) for repo in repos)

    return "\n".join(
        [
            "<small>",
            f'<table aria-label="Listed repositories by language">',
            "<tbody>",
            "\n\n".join(rows),
            "</tbody>",
            "</table>",
            "</small>",
            "",
            "<small>",
            f"{human_number(total_stars)} stars across the {len(repos)} listed repositories.",
            "</small>",
        ]
    )


def render_legend(repos: list[dict]) -> str:
    return f"▌ Top {len(repos)} · most starred"


def render_snapshot(repos: list[dict], generated_at: object) -> str:
    snapshot = date_only(generated_at)
    return (
        "Ranked by stars from "
        f'<a href="{SITEMAPPING_URL}">sitemapping</a> · snapshot {html.escape(snapshot)}'
    )


# --------------------------------------------------------------------------
# Marker replacement
# --------------------------------------------------------------------------


def replace_block(document: str, name: str, replacement: str) -> str:
    pattern = re.compile(
        r"(<!--\s*BEGIN:" + re.escape(name) + r"\s*-->)(.*?)(<!--\s*END:" + re.escape(name) + r"\s*-->)",
        re.DOTALL,
    )
    matches = pattern.findall(document)

    if len(matches) != 1:
        raise UpdateError(
            f"expected exactly one BEGIN/END:{name} block in the page, found {len(matches)}"
        )

    return pattern.sub(lambda match: f"{match.group(1)}\n{replacement}\n{match.group(3)}", document, count=1)


def replace_stat(document: str, name: str, placeholder: str, value: str) -> str:
    """Fill an inline statistic, keeping the page re-runnable.

    A ``BEGIN/END:name`` block is preferred, because it survives the first
    build and lets the next one replace the number again. The legacy
    ``__PLACEHOLDER__`` form is still honoured so older checkouts keep working.
    """

    block = re.compile(
        r"<!--\s*BEGIN:" + re.escape(name) + r"\s*-->.*?<!--\s*END:" + re.escape(name) + r"\s*-->",
        re.DOTALL,
    )

    if len(block.findall(document)) == 1:
        return block.sub(
            f"<!-- BEGIN:{name} -->{value}<!-- END:{name} -->", document, count=1
        )

    if placeholder in document:
        return document.replace(placeholder, value)

    raise UpdateError(
        f"neither a BEGIN/END:{name} block nor the {placeholder} placeholder is present"
    )


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", default=DEFAULT_USER, help="GitHub login to read")
    parser.add_argument("--site", default=DEFAULT_SITE, help="page to rewrite")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="how many repositories")
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="URL of sitemapping reports/repos.json")
    parser.add_argument("--metadata", default=DEFAULT_METADATA, help="URL of reports/metadata.json")
    parser.add_argument("--logins", default="", help="comma separated logins (for the usernames count)")
    args = parser.parse_args(argv)

    if args.limit < 1:
        raise UpdateError("--limit must be at least 1")

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    try:
        profile = fetch_json(f"https://api.github.com/users/{args.user}", token)
        if not isinstance(profile, dict):
            raise UpdateError("profile endpoint returned an unexpected payload")

        repositories = fetch_json(args.source, token)
        if not isinstance(repositories, list):
            raise UpdateError(f"{args.source} did not contain a JSON array")

        generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if args.metadata:
            try:
                metadata = fetch_json(args.metadata, token)
            except UpdateError as error:
                print(f"warning: {error}; using build time instead", file=sys.stderr)
            else:
                if isinstance(metadata, dict):
                    generated_at = metadata.get("generatedAt") or generated_at

        top = rank_repositories([repo for repo in repositories if isinstance(repo, dict)], args.limit)
        if not top:
            raise UpdateError("no repositories were available to rank")

        blocks = {
            "legend": render_legend(top),
            "rows": render_rows(top),
            "popovers": render_popovers(top),
            "languages": render_language_meters(top),
            "snapshot": render_snapshot(top, generated_at),
        }

        # The mobile page carries the same markers, so refresh it too
        # whenever it sits next to the desktop page.
        sites = [args.site]
        if args.site == DEFAULT_SITE and os.path.exists(DEFAULT_MOBILE_SITE):
            sites.append(DEFAULT_MOBILE_SITE)

        for site in sites:
            with open(site, encoding="utf-8") as handle:
                document = handle.read()

            document = replace_stat(
                document, "public-repos", "__PUBLIC_REPOS__", human_number(profile.get("public_repos"))
            )
            document = replace_stat(
                document, "followers", "__FOLLOWERS__", human_number(profile.get("followers"))
            )

            for name, replacement in blocks.items():
                document = replace_block(document, name, replacement)

            temporary = site + ".tmp"
            with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(document)
            os.replace(temporary, site)

    except UpdateError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print("Listed repositories:")
    for repo in top:
        print(f"  {repo.get('stars', 0):>4}★  {repo.get('name')}  ({repo.get('language') or 'unknown'})")
    print(f"Public repositories: {profile.get('public_repos')} · Followers: {profile.get('followers')}")
    print(f"Updated {', '.join(sites)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
