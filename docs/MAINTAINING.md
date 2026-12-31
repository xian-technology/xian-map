# Maintaining the Map

Keep the definitions current, publish the page, and change the viewer or the generator.

## Keeping the Map Up to Date

The [public map](https://xian-technology.github.io/xian-map/) checks for
changes at 17 minutes past every hour. GitHub Actions compares the default
branch of each included repo with the [published revisions](https://xian-technology.github.io/xian-map/revisions.txt).
Several pushes can land in one refresh. Feature branches appear after merge.
The local `out/` folder follows the checkouts on disk when you run the build.

The refresh updates files, line counts, imports and structural call graphs.
When the drift check reports a problem, CI also checks for file moves since
the last published revision of each changed repo.

### Automatic path updates

CI follows a move within one repository when the old path disappeared, the
new path appeared, and the same nonempty Git blob occurs exactly once in
each tree. Both files must be ordinary source files with the same extension.
The old path must have a known capability and the new path must be unclaimed.
CI replaces an exact path or adds a literal path alongside an existing glob.

A separate read-only job repeats the comparison from fresh default branches.
The publisher checks the verified change list, commits only `capabilities.json`
to `main` with a fast-forward push, and publishes the corrected map in the
same run. If verification fails or `main` advances, the next refresh can retry.
Local builds and `--check` leave the definitions untouched.

Look for **Capability drift for review** in the Actions run summary. New files,
ambiguous moves and moves with edits need review when the existing paths
cannot place them. The map shows unclaimed files by folder. Review summaries,
purposes and runtime links against the source when responsibilities change.
Broad globs can cover a new subsystem without triggering drift.

### Routine

```bash
cd xian-map
python3 build.py --check   # what drifted? exits 1 if anything did
python3 build.py           # rebuild the page
```

### Fixing what `--check` reports

| Finding | Meaning | Fix |
| --- | --- | --- |
| `<repo>: N source files in no capability, e.g. <path>` | New files that no capability's `paths` match. | Add a glob to the capability they belong to, or add a new capability. Order matters: put specific globs before catch-alls like `"src/*"`. |
| `<repo>: capability <id> matches no files` | Its folder moved, was renamed or deleted, or an earlier capability now catches the files. | Fix or remove the `paths`, or reorder the capabilities. |
| `<repo>: not listed in capabilities.json` | A repo appeared in the workspace manifest. | Add it under `repos`: with capabilities, or with `"capabilities": []` to keep it grouped by folder on purpose. |
| `<repo>: missing checkout` | The manifest includes this repo in the default workspace, and the checkout is absent. | Run `python3 xian-meta/scripts/bootstrap_workspace.py` from the workspace root, or use `--exclude <repo>` for a partial map. |
| `<repo>: graphify graph was built at X, the repo is at Y` | The in-repo call links are older than the code. | From the workspace root: `python3 xian-meta/scripts/graphify_workspace.py refresh --repo <repo>` (omit `--repo` for all). |
| `<repo>: no graphify graph` | The repo has never been indexed. | Run graphify in that repo (see `xian-meta/docs/CODE_GRAPH_WORKFLOW.md`). |
| `<repo>: capability <id> has no summary or purpose` | The details panel can't say what it does or why it exists. | Add a one-sentence `summary` (what it does) and `purpose` (why the system needs it). Read the code first; don't guess. |

Repos that the workspace manifest marks `exempt` (such as `xian-intentkit`)
are not held to graph freshness, because the refresh helper skips them.

### Adding a runtime link

Imports are found automatically; runtime protocols are not. When two parts
talk over a network, a socket, a database or a native binding:

1. Find the evidence in the source, for example
   `grep -rn "broadcast_tx\|abci_query" <repo>/src`.
2. Add an entry to `links` with the two capability ids, a `kind` (`rpc`,
   `abci`, `sql`, `graphql`, `native`, `postMessage`, `runs`, … any short
   word) and a `label` that says what flows.
3. Run `python3 build.py` and check the link in Focus.

### Adding or splitting a capability

1. Pick a short `id`, a human `name`, a one-line `summary`, and `tags` from
   the `tags` list at the top of `capabilities.json` (add a tag there first if
   none fits).
2. Write `paths` globs. Run `python3 build.py`: the summary line for that
   repo should still say `100.0% mapped`, and `--check` should be clean.

### Asking an agent to do it

No special skill is needed. Point an agent at this repo and ask it to "update
the map": `AGENTS.md` sends it to this section, `--check` tells it what to
change, and the tests tell it when it is done.

## Publishing to GitHub Pages

After tests pass on a push to the `main` branch of `xian-map`, GitHub Actions rebuilds the
map and publishes it via `gh-pages`. Hourly runs and **Actions → CI → Run workflow**
on `main` skip the rebuild and publication when the latest successful Pages
build already covers the same repositories and commits. The check uses the
default branches of the workspace repos, including `xian-meta` for the
manifest. It retries an unsuccessful deployment on the next run. GitHub can
[delay scheduled runs or disable them after 60 days of repository inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

The `pages-build` environment uses `XIAN_BRIDGE_APP_CLIENT_ID`
and the `XIAN_BRIDGE_APP_PRIVATE_KEY` secret to obtain a short-lived,
read-only token for `xian-bridge`.

To publish manually from a local workspace, use:

```bash
cd xian-map
python3 build.py --check          # optional: make sure the map is current
scripts/publish-pages.sh
```

The script asks GitHub (via `gh`) which workspace repos are public, builds the
page **without every repo that is not public** (`--exclude`), except the
private repos named in `show_private` at the top of the script (currently
`xian-bridge`), and force-pushes
it as the only commit of `gh-pages`. Pages serves it at
https://xian-technology.github.io/xian-map/ a minute later. It needs `git`, `python3`
and an authenticated `gh`.

A private repo in `show_private` appears in full: its capabilities, files,
links, commit and texts. Its GitHub links only open for people with access to it.
Add a repo there only when its owner wants it public on the map; any other
private repo, including one that turns private later, stays hidden.

The map also omits external systems connected only to excluded repos.
This follows links between external systems in either direction. A system
shared with a visible repo stays on the page unless explicitly excluded.

The CI publisher records only included repositories in `revisions.txt`.
A manual publication from local files has no such record, so the next
automated check rebuilds from GitHub.

Private repos are only left out of the published page. The local build
(`python3 build.py`) still shows everything, and `capabilities.json` in this
repo describes all repos, so keep private repos' entries free of anything
that must not be public.

## `capabilities.json` Reference

```jsonc
{
  "tags": ["execution", "storage", "linting", "..."],   // allowed tags; anything else is rejected
  "repos": {
    "xian-abci": {
      "summary": "One sentence shown on the repo card.",
      "capabilities": [
        {
          "id": "execution",                  // unique within the repo; full id is "xian-abci/execution"
          "name": "Tx & block execution",
          "summary": "What it does, one sentence.",
          "purpose": "Why the system needs it, one sentence.",
          "tags": ["execution"],
          "paths": ["src/xian/execution_engine.py", "src/xian/processor.py"],
          "contract": false                    // true: count .py files as Xian contracts
        }
      ]
    },
    "postgres": {
      "summary": "Outside the workspace, shown for the runtime picture.",
      "external": true,                         // no files; capabilities name their languages instead
      "url": "https://github.com/postgres/postgres",  // optional project page; must be https
      "capabilities": [{ "id": "db", "name": "PostgreSQL", "tags": ["storage"], "languages": ["SQL"] }]
    },
    "xian-intentkit": { "summary": "…", "capabilities": [] }  // empty list: grouped by folder on purpose
  },
  "links": [
    { "from": "xian-abci/bds", "to": "postgres/db", "kind": "sql", "label": "Writes indexed blocks, txs and events" }
  ]
}
```

Rules, all enforced when the file is loaded:

- `paths` are `fnmatch` globs relative to the repo root, and `*` also matches
  `/`, so `"src/xian/methods/*"` covers every file below that folder. The
  first capability that matches a file wins.
- Every capability needs `paths`, except in `external` repos, where it needs
  `languages` instead.
- Capability ids are unique, tags must come from `tags`, and `links` must name
  existing capability ids.
- An external repo's `url` must start with `https://`.

`summary` and `purpose` are not enforced at load time, but `--check` reports
every capability that lacks either one.

## Changing the Viewer or the Generator

| File | What it does |
| --- | --- |
| `build.py` | The generator and `--check` (Python standard library only). |
| `viewer/index.html` | The page: layout, styles, the Map view, sidebar, details panel, and the React Flow canvases. |
| `viewer/layout.js` | Pure, tested logic: search ranking, language and tag lenses, focus columns, repo links, cycle cutting, ELK input and output, wire routing (ports, curves, orthogonal lanes), and which saved card positions to keep and restore. |
| `viewer/vendor/` | React, React Flow and ELK browser builds (see its README for versions and updating). |
| `tests/test_build.py` | Generator and check tests, including a full build of a fake two-repo workspace. |
| `tests/layout.test.cjs` | Layout and routing tests, including a run of the real ELK. |

Run all tests (the Python suite also runs the Node tests when `node` is
installed):

```bash
python3 -m unittest discover -s tests
node --preserve-symlinks --preserve-symlinks-main --test tests/layout.test.cjs   # layout tests alone
```

CI runs the same on every push to `main` and on pull requests.

Code quality is checked with [crapper](https://github.com/unclebob/crapper)
(CRAP score under 10 per function), [dryer](https://github.com/unclebob/dryer)
(no structural duplication) and [mutator](https://github.com/unclebob/mutator)
(mutation testing):

```bash
crapper --threshold 10 --coverage-command "python3 -m coverage run --source=. -m unittest discover -s tests && mkdir -p coverage && python3 -m coverage lcov -o coverage/lcov.info" build.py
crapper --threshold 10 --coverage-command "mkdir -p coverage && node --preserve-symlinks --preserve-symlinks-main --experimental-test-coverage --test-reporter=lcov --test-reporter-destination=coverage/lcov.info --test tests/layout.test.cjs" viewer/layout.js
mutator --reuse-coverage --test-command "python3 -m unittest discover -s tests" build.py
mutator --reuse-coverage --test-command "node --preserve-symlinks --preserve-symlinks-main --test tests/layout.test.cjs" viewer/layout.js
dryer build.py
rm -rf .metrics coverage .coverage target   # tool output, not committed
```

`--preserve-symlinks` matters: mutator runs tests from a symlink overlay, and
without it Node would load the unmutated file. All of `build.py`'s mutants are
killed; the few that survive in `layout.js` cannot change any result (constant
offsets, comparisons between values that are never equal).
