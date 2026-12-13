#!/usr/bin/env python3
"""Generate the "most starred repos" section of index.html.

Reads the repo report published by the sitemapping repo
(https://github.com/havaianasdestruido/sitemapping, reports/repos.json),
sorts the repos by star count, and replaces the placeholders in
index.html:

    <!-- __REPO_ROWS__ -->       rows of the repositories table
    <!-- __REPO_POPOVERS__ -->   "Details" popover dialogs
    <!-- __LANG_METERS__ -->     "Repositories by language" meters

Usage:
    python3 scripts/build_repos.py [path/to/repos.json] [path/to/index.html]

If no repos.json path is given, it is fetched from the sitemapping repo.
The number of listed repos can be tuned with the REPO_LIMIT env var
(default: 10).
"""

import html
import json
import os
import re
import sys
import urllib.request

OWNER = "havaianasdestruido"
REPORT_URL = (
    "https://raw.githubusercontent.com/havaianasdestruido/sitemapping/main/reports/repos.json"
)
DEFAULT_LIMIT = 10
MAX_METERS = 4


def slugify(text):
    """Turn text into a safe id fragment (e.g. 'FNF-Phoenix' -> 'fnf-phoenix')."""
    slug = text.lower()
    slug = slug.replace("++", " plus plus ").replace("#", " sharp ")
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    return slug or "repo"


def clean_language(language):
    if not language or language == "unknown":
        return "—"
    return language


def clean_description(description):
    if not description:
        return "—"
    return description


def load_repos(path):
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    with urllib.request.urlopen(REPORT_URL) as resp:  # noqa: S310 (fixed URL)
        return json.load(resp)


def build_rows(repos):
    lines = []
    for repo in repos:
        name = repo["name"]
        url = repo["url"]
        stars = repo["stars"]
        language = html.escape(clean_language(repo.get("language")))
        description = html.escape(clean_description(repo.get("description")))
        popover_id = "p-" + slugify(name)
        lines.append(
            "<tr>\n"
            '<td valign="top">\n'
            f'<a href="{html.escape(url, quote=True)}">\n'
            f"<code>{html.escape(name)}</code>\n"
            "</a>\n"
            f'<br>\n<button type="button" onclick="openLegacyPopover(\'{popover_id}\')">Details</button>\n'
            "</td>\n"
            "\n"
            f'<td valign="top">{stars}★</td>\n'
            f'<td valign="top">{language}</td>\n'
            f'<td valign="top">{description}</td>\n'
            "</tr>"
        )
    return "\n\n".join(lines)


def build_popovers(repos):
    blocks = []
    for repo in repos:
        name = repo["name"]
        popover_id = "p-" + slugify(name)
        description = repo.get("description") or "No description."
        blocks.append(
            f'<div id="{popover_id}"\n'
            '     class="legacy-popover"\n'
            '     role="dialog"\n'
            '     aria-hidden="true"\n'
            '     style="display: none;"\n'
            f'     aria-labelledby="t-{popover_id}">\n'
            "\n"
            '<table role="presentation">\n'
            "<tbody>\n"
            '<tr>\n'
            '<td width="400">\n'
            "\n"
            f'<h3 id="t-{popover_id}">{html.escape(name)}</h3>\n'
            "\n"
            "<small>\n"
            f"{html.escape(description)}\n"
            "</small>\n"
            "\n"
            "<p>\n"
            f'<button type="button" onclick="closeLegacyPopover(\'{popover_id}\')">\n'
            "✕ Close\n"
            "</button>\n"
            "</p>\n"
            "\n"
            "</td>\n"
            "</tr>\n"
            "</tbody>\n"
            "</table>\n"
            "\n"
            "</div>"
        )
    return "\n\n".join(blocks)


def build_meters(all_repos):
    counts = {}
    for repo in all_repos:
        language = clean_language(repo.get("language"))
        if language == "—":
            continue
        counts[language] = counts.get(language, 0) + 1

    top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:MAX_METERS]
    if not top:
        return ""
    max_count = top[0][1]

    lines = []
    for language, count in top:
        meter_id = "m-" + slugify(language)
        lines.append(
            "<tr>\n"
            f'<td><label for="{meter_id}">{html.escape(language)}</label></td>\n'
            "<td>\n"
            f'<meter id="{meter_id}" min="0" max="{max_count}" value="{count}" '
            f'low="1" high="{max_count}" optimum="{max_count}"></meter>\n'
            "</td>\n"
            "</tr>"
        )
    return "\n\n".join(lines)


def main():
    repos_path = sys.argv[1] if len(sys.argv) > 1 else None
    index_path = sys.argv[2] if len(sys.argv) > 2 else "index.html"
    limit = int(os.environ.get("REPO_LIMIT", DEFAULT_LIMIT))

    all_repos = load_repos(repos_path)
    ranked = sorted(all_repos, key=lambda r: (-r["stars"], r["name"].lower()))
    top_repos = ranked[:limit]

    with open(index_path, "r", encoding="utf-8") as fh:
        page = fh.read()

    replacements = {
        "<!-- __REPO_ROWS__ -->": build_rows(top_repos),
        "<!-- __REPO_POPOVERS__ -->": build_popovers(top_repos),
        "<!-- __LANG_METERS__ -->": build_meters(all_repos),
    }
    for placeholder, generated in replacements.items():
        if placeholder not in page:
            sys.exit(f"placeholder not found in {index_path}: {placeholder}")
        page = page.replace(placeholder, generated)

    with open(index_path, "w", encoding="utf-8") as fh:
        fh.write(page)

    print(f"Listed {len(top_repos)} most-starred repos (of {len(all_repos)} total):")
    for repo in top_repos:
        print(f"  {repo['stars']:>3}★  {repo['name']}")


if __name__ == "__main__":
    main()
