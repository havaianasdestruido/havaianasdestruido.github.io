# havaianasdestruido.github.io

Personal page for **PatoFlamejanteTV** (aka *UltimateQuack*, *havaianasdestruido*) — plain,
native HTML with a small dark theme on top. Published with GitHub Pages.

## Project structure

```
.
├── index.html                  # the page itself (markup + build placeholders)
├── css/
│   ├── fonts.css               # @font-face + global font stack
│   └── theme.css               # dark colour scheme (CSS custom properties)
├── js/
│   ├── title-ticker.js         # scrolling random messages in the document title
│   └── popovers.js             # "Details" dialog behavior
├── scripts/
│   └── build_repos.py          # generates the most-starred repo list from sitemapping
├── img/
│   ├── favicon.ico             # site icon
│   ├── lol.gif                 # shown in the "...lol" box
│   ├── 2eyes.gif               # spare 88x31 button
│   └── blah.gif                # spare badge
├── fonts/
│   ├── lucida-bsod.otf.woff2   # "Lucida BSOD" webfont
│   └── README.txt              # font credits (c3y99, via FontStruct)
├── .github/workflows/static.yml
├── google57105d25a810a2c8.html # Google Search Console verification (must stay at root)
```

All assets are referenced with **relative paths** (`img/lol.gif`, `css/theme.css`, …), so the
site works when opened straight from disk, from a local web server, or from GitHub Pages.

## Most-starred repositories

The repository list is generated at build time from the report published by
[`havaianasdestruido/sitemapping`](https://github.com/havaianasdestruido/sitemapping)
(`reports/repos.json`, refreshed daily by that repo's own workflow). The page shows the
current top 10 by star count, plus a "Repositories by language" summary — it is never a
hand-maintained list.

`index.html` keeps three placeholders that `scripts/build_repos.py` replaces:

| Placeholder | Filled with |
| --- | --- |
| `<!-- __REPO_ROWS__ -->` | one `<tr>` per most-starred repo (name, stars, language, description) |
| `<!-- __REPO_POPOVERS__ -->` | the `Details` dialog for each listed repo |
| `<!-- __LANG_METERS__ -->` | `<meter>` rows for the top languages across all repos |

To regenerate locally, point the script at a copy of the report:

```sh
curl -s https://api.github.com/repos/havaianasdestruido/sitemapping/contents/reports/repos.json \
  | jq -r '.content' | base64 -d > repos.json
python3 scripts/build_repos.py repos.json index.html
```

The script also accepts no arguments and downloads the report itself. Set `REPO_LIMIT`
(default `10`) to change how many repos are listed.

## Local preview

Any static server works, for example:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000/>.

## Deployment

`.github/workflows/static.yml` deploys the repository root to GitHub Pages on every push,
on a daily schedule, and on manual dispatch. Each build:

1. queries the GitHub API and replaces the `__PUBLIC_REPOS__` and `__FOLLOWERS__`
   placeholders with the live profile numbers;
2. downloads `reports/repos.json` from the `sitemapping` repo and runs
   `scripts/build_repos.py`, which fills in the most-starred list.

Keep those placeholders in the markup if you edit the stats table or the repo sections.

## License

See [LICENSE](LICENSE). The font is the work of *c3y99*; see `fonts/README.txt`.
