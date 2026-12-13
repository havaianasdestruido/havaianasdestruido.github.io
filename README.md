# havaianasdestruido.github.io

Personal page for **PatoFlamejanteTV** (aka *UltimateQuack*, *havaianasdestruido*) — plain,
native HTML with a small dark theme on top. Published with GitHub Pages.

## Project structure

```
.
├── index.html                  # the page itself (markup only)
├── css/
│   ├── fonts.css               # @font-face + global font stack
│   └── theme.css               # dark colour scheme (CSS custom properties)
├── js/
│   └── title-ticker.js         # scrolling random messages in the document title
├── img/
│   ├── favicon.ico             # site icon
│   ├── lol.gif                 # shown in the "...lol" box
│   ├── 2eyes.gif               # spare 88x31 button
│   └── blah.gif                # spare badge
├── fonts/
│   ├── lucida-bsod.otf.woff2   # "Lucida BSOD" webfont
│   └── README.txt              # font credits (c3y99, via FontStruct)
├── scripts/
│   └── update_stats.py         # CI generator: stats + top-starred repositories
├── tests/
│   └── update_stats.py tests  # offline unit tests (no network)
├── .github/workflows/static.yml
├── google57105d25a810a2c8.html # Google Search Console verification (must stay at root)
```

All assets are referenced with **relative paths** (`img/lol.gif`, `css/theme.css`, …), so the
site works when opened straight from disk, from a local web server, or from GitHub Pages.

## Local preview

Any static server works, for example:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000/>.

## Deployment

`.github/workflows/static.yml` deploys the repository root to GitHub Pages on every push,
every night, and on demand. Before uploading it runs `scripts/update_stats.py`
(stdlib only — no `pip install`), which refreshes two things:

| What | Source |
|------|--------|
| Public repos / Followers counts | `https://api.github.com/users/havaianasdestruido` |
| The repository table, its detail popovers, the language meters and the snapshot date | [`havaianasdestruido/sitemapping`](https://github.com/havaianasdestruido/sitemapping) → `reports/repos.json` |

The table always shows the **5 most-starred repositories** (forks included), ranked by
stars and then forks, watchers and name so ties are stable. Popovers are generated per row
from the same data, so they never go stale.

### Marked blocks

The generator only rewrites the regions between `<!-- BEGIN:name -->` and
`<!-- END:name -->` in `index.html`, so the hand-written markup is never touched:

| Marker | Contents |
|--------|----------|
| `legend` | the "*Top N · most starred*" fieldset legend |
| `rows` | the repository table body |
| `popovers` | one detail dialog per listed repository |
| `languages` | language breakdown meters for the listed set |
| `snapshot` | the "ranked by stars from sitemapping" line |
| `public-repos`, `followers` | the two numbers in the header |

The markers are **kept** after rendering, which makes the script idempotent — running it
again on an already-rendered page replaces the same blocks instead of failing. Keep both
the markers and the `__PUBLIC_REPOS__` / `__FOLLOWERS__` placeholders in the markup if you
edit those areas.

The build fails (and nothing is published) if a marker is missing, the `sitemapping`
snapshot cannot be read, or any `__PLACEHOLDER__` is still present.

### Running it locally

```sh
python3 scripts/update_stats.py            # rewrites index.html in place
python3 -m unittest discover -s tests -v   # 29 offline tests
```

Useful flags: `--limit 8`, `--user <login>`, `--site <path>`. Set `GITHUB_TOKEN` to avoid
the anonymous API rate limit (CI gets it from `secrets.GITHUB_TOKEN` automatically).
`sitemapping` itself refreshes daily at 00:00 UTC, so this page is never far behind.

## License

See [LICENSE](LICENSE). The font is the work of *c3y99*; see `fonts/README.txt`.
