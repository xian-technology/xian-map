# xian-map

[![CI](https://github.com/xian-technology/xian-map/actions/workflows/ci.yml/badge.svg)](https://github.com/xian-technology/xian-map/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`xian-map` draws an interactive map of the Xian codebase. It shows every repo in the
workspace, splits each one into what it does (execution, storage, linting, RPC, …), names
the languages of each part, and draws how the parts connect.

**[Open the live map](https://xian-technology.github.io/xian-map/)**. It covers the public
repos and refreshes itself every hour. Use it to find where something lives, or to
understand a system of more than 30 repos.

![Map view](docs/map.jpg)

## Overview

```mermaid
flowchart LR
  Files["Source files of each repo"] --> Build["build.py"]
  Capabilities["capabilities.json"] --> Build
  Graphs["graphify graphs"] --> Build
  Build --> Page["One offline HTML page"]
```

| View | Shows | Use it to |
| --- | --- | --- |
| **Map** | every repo as a card, with one tile per capability and its languages | find where something lives and what it is written in |
| **Focus** | one capability, everything that uses it and everything it uses | understand one part and walk from there |
| **Repo flow** | all repos as a layered graph, foundations on the right | see how the workspace depends on itself |

<table>
<tr>
<td><img src="docs/focus.jpg" alt="Focus view" width="400"></td>
<td><img src="docs/repo-flow.jpg" alt="Repo flow view" width="400"></td>
</tr>
<tr><td align="center">Focus</td><td align="center">Repo flow</td></tr>
</table>

Three kinds of links are drawn: calls inside a repo, imports between repos, and the runtime
protocols that tie the system together, such as ABCI, JSON-RPC, SQL, GraphQL and native
bindings. Click a part to read why it exists, with evidence down to the line on GitHub.

Press <kbd>/</kbd> to search, and <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> to switch views.
[docs/USING.md](docs/USING.md) explains everything else, and
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) how the page is made.

## Quick Start

You need Python 3.11 or newer and git. Nothing is installed: the generator uses the
standard library, and the page's libraries are included. Node.js is needed only for the
layout tests.

Clone `xian-map` beside the other Xian repos. `xian-meta` must be there, because it holds
the list of repos:

```text
xian/                      # workspace root
├── xian-meta/
├── xian-abci/
├── xian-contracting/
├── …
└── xian-map/
```

```bash
python3 build.py
python3 -m http.server 8766 --directory out
```

Open <http://localhost:8766/code-map.html>. The build also writes the data to
`out/code-map.json`, and prints how much of each repo is mapped.

## Configuration

| Flag of `build.py` | Default | Meaning |
| --- | --- | --- |
| `--workspace-root` | parent of this repo | folder that holds the sibling repos |
| `--manifest` | `<workspace-root>/xian-meta/workspace-repos.json` | list of repos with categories and tiers |
| `--taxonomy` | `capabilities.json` | the capability definitions |
| `--out` | `out/` | where the page and data go |
| `--exclude REPO` | none | leave a repo out, with every link that touches it; repeatable |
| `--check` | off | report drift instead of building |

## Keeping the Map Up to Date

`capabilities.json` is the part written by hand: capabilities, tags and runtime links.
Everything else comes from the source.

```bash
python3 build.py --check   # what drifted? exits 1 if anything did
python3 build.py           # rebuild the page
```

[docs/MAINTAINING.md](docs/MAINTAINING.md) says how to fix each finding, add a capability
or a runtime link, and publish. You can also ask an AI agent to "update the map":
`AGENTS.md` sends it there.

## Limits

- A missing link does not prove there is no dependency. Dynamic imports, module names built
  from strings, and network calls without a curated link are invisible.
- In-repo calls are only as fresh as each repo's graphify graph; `--check` reports stale
  ones.
- Cross-repo Python imports count only for packages that exactly one repo defines, so a
  shared module name is never guessed.
- `xian-intentkit` is an exempt fork and is grouped by folder, not described.
- The page is about 2.5 MB because everything is inside it. Some embedded browsers refuse
  to open a file that large directly; serve it as shown above.

## Principles

- **Evidence first.** Links come from source, and each one shows the lines behind it.
- **One offline page.** The map needs no server and sends nothing anywhere.
- **Nothing is hidden.** Files that no capability claims appear by folder.
- **Private repos stay private.** The published page leaves them out, except those their
  owner chose to show. `capabilities.json` is public, so keep private details out of it.

## Key Directories

- `build.py` — generator and drift check
- `capability_moves.py` — follows moved files and updates their paths
- `capabilities.json` — capabilities, tags and runtime links
- `viewer/` — `index.html` (page), `layout.js` (tested layout and routing) and `vendor/`
  (React, React Flow and ELK)
- `scripts/` — `publish-pages.sh`, which builds without private repos and pushes to
  `gh-pages`
- `tests/` — generator, publishing and layout tests
- `docs/` — guides and screenshots
- `out/` — generated and ignored by git

## Validation

```bash
python3 -m unittest discover -s tests
node --preserve-symlinks --preserve-symlinks-main --test tests/layout.test.cjs   # layout tests alone
```

The Python suite also runs the Node tests when `node` is installed. CI runs the same on
pushes to `main` and on pull requests.

## Related Docs

- [AGENTS.md](AGENTS.md) — guidance for AI agents and contributors
- [docs/USING.md](docs/USING.md) — views, interactions, arrangement and colours
- [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) — how links, layouts and source links are made
- [docs/MAINTAINING.md](docs/MAINTAINING.md) — drift, publishing, the `capabilities.json` reference and code changes
- [viewer/vendor/README.md](viewer/vendor/README.md) — versions and licenses of the included libraries

## License

MIT, see [LICENSE](LICENSE). The included libraries keep their own licenses: React and
React Flow are MIT, ELK (`elkjs`) is EPL-2.0 or GPL-3.0-or-later.
