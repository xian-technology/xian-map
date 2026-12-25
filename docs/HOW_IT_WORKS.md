# How It Works

How `build.py` turns the repos on disk into one page.

```
git ls-files (each repo)          capabilities.json            graphify-out/graph.json (each repo)
        │                                │                                │
        ▼                                ▼                                ▼
  source files ──► assign each file to the first matching capability ──► calls/imports between capabilities
        │                                                                 ("in-repo calls")
        ├─► language from the extension, lines of code
        └─► Python and JS/TS imports that cross repos ──────────────────► "cross-repo imports"
                                capabilities.json "links" ──────────────► "runtime protocols"
                                                │
                                                ▼
                          out/code-map.json + viewer/index.html ──► out/code-map.html
```

1. **Files.** `git ls-files` lists each repo's tracked files. The map uses files
   present in the checkout and skips tests, vendored code, docs, examples, build
   output and `conftest.py`. The language comes from the extension, and Python
   files in a capability marked
   `"contract": true` count as **Xian contract**.
2. **Capabilities.** Each file goes to the first capability in
   `capabilities.json` whose `paths` glob matches it. Unmatched files are
   grouped by their first two folders and tagged `unmapped`.
3. **In-repo calls** come from each repo's
   [graphify](https://github.com/Graphify-Labs/graphify) graph
   (`graphify-out/graph.json`): every `calls`, `imports`, `inherits`, … link
   between files of two different capabilities counts once, with file:line
   evidence.
4. **Cross-repo imports** are parsed directly: Python imports (via `ast`)
   resolve against package-rooted modules that only one repo defines; JS/TS
   imports resolve against the `name` of each repo's `package.json` files.
5. **Runtime protocols** are the `links` in `capabilities.json`, because no
   import shows that a wallet talks to a Malachite node over JSON-RPC.
6. **The page.** `build.py` inlines the data, `viewer/layout.js` and the
   vendored libraries into `viewer/index.html`. Focus and Repo flow use
   [React Flow](https://reactflow.dev) for the canvas.
   - **Focus layout:** `layout.js` places the three columns and routes the
     wires. Ports are ordered by the far end of each wire, so curves fan out
     without crossing (and orthogonal lanes are assigned so they never cross).
   - **Repo flow layout:** [ELK](https://eclipse.dev/elk/) (layered algorithm:
     longest-path layering so foundations share the last column,
     Brandes-Köpf placement, spline routing around cards). Cycles are cut
     first by our own greedy feedback-arc-set step, which cuts the lightest
     link of a cycle, and ELK lays out the rest.
7. **Source links.** Each repo's GitHub address comes from its `origin`
   remote. Only `github.com` remotes are used, and any credentials in them are
   dropped. A capability's **View source** opens the folder its files share
   (or its only file) on the default branch. File and evidence links carry line
   numbers, which are only right at one commit, so they point at the newest
   commit the repo shares with its upstream: HEAD once pushed, never a local
   commit GitHub doesn't have. External systems link to the `url` in
   `capabilities.json`.
