#!/usr/bin/env python3
"""Offline tests for scripts/update_stats.py.

No network access: ``fetch_json`` is replaced with a fixture dispatcher.
Run with:  python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "update_stats.py")

spec = importlib.util.spec_from_file_location("update_stats", SCRIPT)
assert spec and spec.loader
update_stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update_stats)


REPOS = [
    {
        "name": "WindowsMovieMakerDecomp",
        "url": "https://github.com/havaianasdestruido/WindowsMovieMakerDecomp",
        "description": "Full decompilation of Microsoft Windows Movie Maker.",
        "stars": 3,
        "forks": 2,
        "watchers": 3,
        "open_issues": 0,
        "language": "C++",
        "is_fork": False,
        "forked_from": "",
        "created_at": "2026-07-15T20:18:27Z",
        "updated_at": "2026-12-09T01:01:39Z",
    },
    {
        "name": "FNF-Phoenix-Engine",
        "url": "https://github.com/havaianasdestruido/FNF-Phoenix-Engine",
        "description": "Phoenix Engine is an enhanced fork of JSE <with> \"markup\" & friends.",
        "stars": 5,
        "forks": 0,
        "watchers": 5,
        "open_issues": 1,
        "language": "Haxe",
        "is_fork": True,
        "forked_from": "JordanSantiagoYT/FNF-JS-Engine",
        "created_at": "2026-04-23T14:23:01Z",
        "updated_at": "2026-11-12T01:36:15Z",
    },
    {"name": "no-stars", "url": "https://example.test/no-stars", "stars": 0, "language": None},
]

PROFILE = {"public_repos": 179, "followers": 5}

PAGE = """<html><body>
<strong><!-- BEGIN:public-repos -->0<!-- END:public-repos --></strong>
<strong><!-- BEGIN:followers -->0<!-- END:followers --></strong>
<legend><!-- BEGIN:legend -->old<!-- END:legend --></legend>
<!-- BEGIN:rows -->
<!-- END:rows -->
<p><small><!-- BEGIN:snapshot --><!-- END:snapshot --></small></p>
<!-- BEGIN:languages -->
<!-- END:languages -->
<div id="popovers">
<!-- BEGIN:popovers -->
<!-- END:popovers -->
</div>
</body></html>
"""


def fake_fetch(repos=None, profile=None):
    """Return a fetch_json stand-in keyed on the requested URL."""

    repositories = REPOS if repos is None else repos
    data = PROFILE if profile is None else profile

    def fetch(url, token=None):
        if "/users/" in url:
            return data
        if url.endswith("metadata.json?ref=main"):
            return {"generatedAt": "2026-12-13T10:51:08Z"}
        if "repos.json" in url:
            return list(repositories)
        raise AssertionError(f"unexpected URL: {url}")

    return fetch


class RankTests(unittest.TestCase):
    def test_orders_by_stars_then_forks_then_watchers_then_name(self):
        ranked = update_stats.rank_repositories(REPOS, 5)
        self.assertEqual(
            [repo["name"] for repo in ranked],
            ["FNF-Phoenix-Engine", "WindowsMovieMakerDecomp", "no-stars"],
        )

    def test_limit_is_respected(self):
        self.assertEqual(len(update_stats.rank_repositories(REPOS, 2)), 2)

    def test_forks_are_kept(self):
        names = {repo["name"] for repo in update_stats.rank_repositories(REPOS, 5)}
        self.assertIn("FNF-Phoenix-Engine", names)

    def test_input_is_not_mutated(self):
        before = [repo["name"] for repo in REPOS]
        update_stats.rank_repositories(REPOS, 5)
        self.assertEqual([repo["name"] for repo in REPOS], before)

    def test_missing_stars_counts_as_zero(self):
        ranked = update_stats.rank_repositories([{"name": "a"}, {"name": "b", "stars": 1}], 5)
        self.assertEqual(ranked[0]["name"], "b")


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.top = update_stats.rank_repositories(REPOS, 5)

    def test_rows_have_descending_star_counts(self):
        rows = update_stats.render_rows(self.top)
        self.assertIn("<code>FNF-Phoenix-Engine</code>", rows)
        self.assertLess(rows.index("FNF-Phoenix-Engine"), rows.index("WindowsMovieMakerDecomp"))

    def test_rows_escape_untrusted_text(self):
        rows = update_stats.render_rows(self.top)
        self.assertNotIn("<with>", rows)
        self.assertIn("&lt;with&gt;", rows)
        self.assertIn("&amp;", rows)
        self.assertIn("&quot;markup&quot;", rows)

    def test_popover_ids_match_their_buttons(self):
        rows = update_stats.render_rows(self.top)
        popovers = update_stats.render_popovers(self.top)
        for repo in self.top:
            index = self.top.index(repo)
            popover_id = f"p-repo-{update_stats.slug(repo['name'])}-{index}"
            self.assertIn(f"openLegacyPopover('{popover_id}')", rows)
            self.assertIn(f'id="{popover_id}"', popovers)
            self.assertIn(f"closeLegacyPopover('{popover_id}')", popovers)

    def test_popover_ids_are_unique(self):
        duplicated = [dict(REPOS[0]), dict(REPOS[0])]
        popovers = update_stats.render_popovers(duplicated)
        self.assertEqual(popovers.count('class="legacy-popover"'), 2)
        for index in range(2):
            self.assertIn(f'id="p-repo-windowsmoviemakerdecomp-{index}"', popovers)

    def test_popover_records_fork_provenance(self):
        popovers = update_stats.render_popovers(self.top)
        self.assertIn("JordanSantiagoYT/FNF-JS-Engine", popovers)

    def test_popovers_use_the_layout_classes_the_css_targets(self):
        """The stylesheet scopes frame sizing and fact-table layout by class,
        so every generated popover must carry both of them."""
        popovers = update_stats.render_popovers(self.top)
        self.assertEqual(popovers.count('class="popover-frame"'), len(self.top))
        self.assertEqual(popovers.count('class="popover-details"'), len(self.top))

    def test_language_meters_count_the_ranking(self):
        block = update_stats.render_language_meters(self.top)
        self.assertIn(">C++</label>", block)
        self.assertIn('max="1" value="1"', block)
        # Top 2 of the fixture are 5★ + 3★.
        self.assertIn("8 stars", block)

    def test_legend_counts_the_rows(self):
        self.assertIn("Top 3", update_stats.render_legend(self.top))

    def test_snapshot_cites_sitemapping(self):
        block = update_stats.render_snapshot(self.top, "2026-12-13T10:51:08Z")
        self.assertIn("sitemapping", block)
        self.assertIn("2026-12-13", block)

    def test_unknown_language_is_not_blank(self):
        rows = update_stats.render_rows([{"name": "x", "language": None}])
        self.assertIn("—", rows)


class MarkerTests(unittest.TestCase):
    def test_replaces_one_block(self):
        out = update_stats.replace_block(PAGE, "legend", "NEW")
        self.assertIn("NEW", out)
        self.assertNotIn("old", out)
        # Markers stay in place so the next build can replace the same block.
        self.assertEqual(out.count("BEGIN:legend"), 1)
        self.assertEqual(out.count("END:legend"), 1)

    def test_missing_block_raises(self):
        with self.assertRaises(update_stats.UpdateError):
            update_stats.replace_block(PAGE, "nope", "x")

    def test_duplicate_block_raises(self):
        doubled = PAGE + "<!-- BEGIN:rows -->x<!-- END:rows -->"
        with self.assertRaises(update_stats.UpdateError):
            update_stats.replace_block(doubled, "rows", "x")

    def test_missing_stat_raises(self):
        with self.assertRaises(update_stats.UpdateError):
            update_stats.replace_stat(PAGE, "not-there", "__NOT_THERE__", "1")

    def test_stat_keeps_its_marker(self):
        out = update_stats.replace_stat(PAGE, "public-repos", "__PUBLIC_REPOS__", "42")
        self.assertEqual(out.count("BEGIN:public-repos"), 1)
        self.assertIn("BEGIN:public-repos -->42<!--", out)

    def test_legacy_placeholder_still_works(self):
        out = update_stats.replace_stat("<b>__PUBLIC_REPOS__</b>", "public-repos", "__PUBLIC_REPOS__", "7")
        self.assertEqual(out, "<b>7</b>")


class MainTests(unittest.TestCase):
    def run_main(self, page, fetch, *extra):
        original_fetch, original_cwd = update_stats.fetch_json, os.getcwd()
        update_stats.fetch_json = fetch
        with tempfile.TemporaryDirectory() as tmp:
            site = os.path.join(tmp, "index.html")
            with open(site, "w", encoding="utf-8") as handle:
                handle.write(page)
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    code = update_stats.main(["--site", site, "--limit", "2", *extra])
                with open(site, encoding="utf-8") as handle:
                    return code, handle.read()
            finally:
                os.chdir(original_cwd)
                update_stats.fetch_json = original_fetch

    def test_full_render_leaves_no_placeholders(self):
        code, page = self.run_main(PAGE, fake_fetch())
        self.assertEqual(code, 0)
        for token in ("old", "BEGIN:public-repos -->0<"):
            self.assertNotIn(token, page)
        self.assertIn("179", page)
        self.assertIn("FNF-Phoenix-Engine", page)
        self.assertIn("2026-12-13", page)

    def test_ids_stay_unique_with_duplicate_names(self):
        code, page = self.run_main(PAGE, fake_fetch(repos=[REPOS[0], REPOS[0], REPOS[1]]))
        self.assertEqual(code, 0)
        self.assertEqual(page.count('class="legacy-popover"'), 2)

    def test_source_failure_exits_non_zero_and_keeps_page(self):
        def broken(url, token=None):
            raise update_stats.UpdateError("boom")

        code, page = self.run_main(PAGE, broken)
        self.assertEqual(code, 1)
        self.assertEqual(page, PAGE)

    def test_second_build_replaces_the_same_blocks(self):
        """CI re-runs the generator on an already-rendered page."""

        code, first = self.run_main(PAGE, fake_fetch())
        self.assertEqual(code, 0)
        code, second = self.run_main(first, fake_fetch())
        self.assertEqual(code, 0)
        self.assertEqual(first, second)

    def test_second_build_picks_up_new_stars(self):
        code, first = self.run_main(PAGE, fake_fetch())
        self.assertEqual(code, 0)
        promoted = [dict(REPOS[0], stars=99), REPOS[1]]
        code, second = self.run_main(first, fake_fetch(repos=promoted))
        self.assertEqual(code, 0)
        self.assertIn("99", second)
        self.assertNotIn("FNF-Phoenix-Engine</code>", second.split("BEGIN:rows")[0])

    def test_missing_marker_exits_non_zero(self):
        code, _ = self.run_main("<html>__PUBLIC_REPOS__ __FOLLOWERS__</html>", fake_fetch())
        self.assertEqual(code, 1)

    def test_empty_repository_list_exits_non_zero(self):
        code, _ = self.run_main(PAGE, fake_fetch(repos=[]))
        self.assertEqual(code, 1)


class PayloadTests(unittest.TestCase):
    def test_contents_api_payload_is_unwrapped(self):
        import base64
        import json

        payload = {
            "encoding": "base64",
            "content": base64.b64encode(json.dumps(REPOS).encode()).decode(),
        }
        self.assertEqual(update_stats._decode(payload), REPOS)

    def test_plain_json_payload_passes_through(self):
        self.assertEqual(update_stats._decode(REPOS), REPOS)


if __name__ == "__main__":
    unittest.main()
