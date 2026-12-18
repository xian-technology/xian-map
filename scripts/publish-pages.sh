#!/usr/bin/env bash
# Publish the map to GitHub Pages (the gh-pages branch of this repo).
#
# With no arguments, build and publish from the local workspace.
# CI builds and publishes in separate jobs so the build has read-only access.
set -euo pipefail

# Private repos the owner chose to show on the public map anyway. Their files,
# summaries and links appear on the page; the GitHub links only open for people
# with access to the repo. Any other private repo stays hidden.
show_private=(xian-bridge)

repo_root=$(cd "$(dirname "$0")/.." && pwd)
workspace=$(dirname "$repo_root")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# In CI the map, manifest and approved private checkout are already on disk.
# Probe public default branches before cloning, then record the actual checkouts
# after cloning so a push during the build cannot be marked as published early.
revisions() {
  local name url sha
  git -C "$repo_root" log -1 --format="xian-map %H"
  while IFS=$'\t' read -r name url; do
    if [ -e "$workspace/$name/.git" ]; then
      sha=$(git -C "$workspace/$name" rev-parse HEAD)
    else
      sha=$(git ls-remote --exit-code "$url" HEAD | cut -f1)
    fi
    printf '%s %s\n' "$name" "$sha"
  done < "$work/included"
}

read_published_revisions() {
  local deployed
  deployed=$(gh api "repos/$GITHUB_REPOSITORY/pages/builds/latest" --jq 'select(.status == "built") | .commit')
  if [ -n "$deployed" ]; then
    # A manual publication or a map predating the snapshot has no revisions file.
    gh api -H 'Accept: application/vnd.github.raw+json' \
      "repos/$GITHUB_REPOSITORY/contents/revisions.txt?ref=$deployed" > "$work/published" ||
      rm -f "$work/published"
  fi
}

check_capabilities() {
  if python3 "$repo_root/build.py" --check "$@" > "$work/findings"; then
    cat "$work/findings"
    return
  fi
  if [ -f "$work/published" ]; then
    python3 "$repo_root/capability_moves.py" "$work/moves.json" "$work/published" "$work/revisions.txt"
    if [ -f "$work/moves.json" ]; then
      if python3 "$repo_root/build.py" --check "$@" > "$work/findings"; then
        cat "$work/findings"
        return
      fi
    fi
  fi
  echo "::warning::Review the remaining map drift. Unmatched files will appear by folder."
  cat "$work/findings"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    {
      echo '### Capability drift for review'
      echo
      sed 's/^/    /' "$work/findings"
    } >> "$GITHUB_STEP_SUMMARY"
  fi
}

build_site() {
  local site=$1 mode=$2 name remote visibility url
  local -a excludes=()

  # Only manifest entries have a known GitHub identity. External systems have no checkout.
  python3 - "$workspace/xian-meta/workspace-repos.json" "$repo_root/capabilities.json" > "$work/candidates" <<'PYTHON'
import json
import sys

with open(sys.argv[1]) as f:
    manifest = json.load(f)
with open(sys.argv[2]) as f:
    repos = json.load(f)["repos"]
slugs = {r["name"]: r.get("slug", r["name"]) for r in manifest["repos"]}
for name in sorted(slugs.keys() | repos.keys()):
    if not name.startswith(".") and not repos.get(name, {}).get("external"):
        remote = f"{manifest['organization']}/{slugs[name]}" if name in slugs else ""
        print(name, remote, sep="\t")
PYTHON

  : > "$work/included"
  while IFS=$'\t' read -r name remote; do
    visibility=UNKNOWN
    if [ -n "$remote" ]; then
      visibility=$(gh repo view "$remote" --json visibility -q .visibility 2>/dev/null) || visibility=UNKNOWN
    fi
    if [[ " ${show_private[*]} " == *" $name "* ]]; then
      echo "showing $name ($visibility, listed in show_private)"
      if [ "$mode" != manual ] && [ ! -e "$workspace/$name/.git" ]; then
        echo "Missing the approved checkout for $name" >&2
        return 1
      fi
    elif [ "$visibility" != PUBLIC ]; then
      echo "leaving out $name ($visibility)"
      excludes+=(--exclude "$name")
      continue
    fi
    printf '%s\thttps://github.com/%s.git\n' "$name" "$remote" >> "$work/included"
  done < "$work/candidates"

  if [ "$mode" != manual ]; then
    read_published_revisions
  fi
  if [ "$mode" = refresh ]; then
    revisions > "$work/current"
    if cmp -s "$work/current" "$work/published"; then
      echo "The published map already covers these revisions."
      return
    fi
  fi
  if [ "$mode" != manual ]; then
    while IFS=$'\t' read -r name url; do
      if [ ! -e "$workspace/$name/.git" ]; then
        git clone --quiet --depth 1 "$url" "$workspace/$name"
      fi
    done < "$work/included"
    revisions | tee "$work/revisions.txt"
    python3 "$workspace/xian-meta/scripts/graphify_workspace.py" refresh
    check_capabilities ${excludes[@]+"${excludes[@]}"}
  fi
  python3 "$repo_root/build.py" --out "$work/build" ${excludes[@]+"${excludes[@]}"}
  mkdir -p "$site"
  cp "$work/build/code-map.html" "$site/index.html"
  if [ "$mode" != manual ]; then
    cp "$work/revisions.txt" "$site/revisions.txt"
    if [ -f "$work/moves.json" ]; then
      cp "$work/moves.json" "$site/moves.json"
    fi
  fi
}

verify_moves() {
  # A separate read-only runner repeats the comparison without running any
  # sibling code. Only use the artifact to select which repositories to check.
  local site=$1 name
  read_published_revisions
  jq -er 'keys[]' "$site/moves.json" > "$work/names"
  while IFS= read -r name; do
    [[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || return 1
    if [ "$name" != xian-bridge ]; then
      git clone --quiet --no-checkout --depth 1 --filter=blob:none \
        "https://github.com/${GITHUB_REPOSITORY%/*}/$name.git" "$workspace/$name"
    fi
    git -C "$workspace/$name" log -1 --format="$name %H" >> "$work/heads"
  done < "$work/names"
  python3 "$repo_root/capability_moves.py" "$work/verified" "$work/published" "$work/heads"
  cmp "$work/verified" "$site/moves.json"
}

publish_site() {
  local index=$1 source_commit remote previous main
  source_commit=$(git -C "$repo_root" rev-parse HEAD)
  remote=$(git -C "$repo_root" remote get-url --push origin)
  previous=$(git ls-remote "$remote" refs/heads/gh-pages | cut -f1)
  if [ "$2" = ci ]; then
    main=$(git ls-remote "$remote" refs/heads/main | cut -f1)
    if [ "$source_commit" != "$main" ]; then
      echo "Skipping Pages deployment because main has moved to $main"
      return
    fi
    local site
    site=$(dirname "$index")
    if [ -f "$site/moves.json" ]; then
      # Replay only path moves against the clean publisher checkout.
      python3 "$repo_root/capability_moves.py" "$site/moves.json"
      git -C "$repo_root" diff --check -- capabilities.json
      git -C "$repo_root" commit -m "Follow verified source moves in the workspace map" -- capabilities.json
      git -C "$repo_root" push origin HEAD:main
      source_commit=$(git -C "$repo_root" rev-parse HEAD)
      sed "s/^xian-map .*/xian-map $source_commit/" "$site/revisions.txt" > "$work/updated"
      mv "$work/updated" "$site/revisions.txt"
    fi
  fi

  mkdir "$work/deploy"
  cp "$index" "$work/deploy/index.html"
  touch "$work/deploy/.nojekyll"
  git -C "$work/deploy" init -q -b gh-pages
  git -C "$work/deploy" add index.html .nojekyll
  if [ "$2" = ci ]; then
    cp "$(dirname "$index")/revisions.txt" "$work/deploy/revisions.txt"
    git -C "$work/deploy" add revisions.txt
  fi
  git -C "$work/deploy" commit -q -m "Publish map built from xian-map ${source_commit:0:7}"
  git -C "$work/deploy" push -q --force-with-lease="refs/heads/gh-pages:$previous" "$remote" gh-pages
  echo "published to gh-pages"

  # Pushes authenticated with GITHUB_TOKEN do not trigger branch-based builds.
  if [ "$2" = ci ]; then
    gh api --method POST "repos/$GITHUB_REPOSITORY/pages/builds" --jq .status
  fi
}

case "${1:-}" in
  "")
    build_site "$work/site" manual
    publish_site "$work/site/index.html" manual
    ;;
  --ci-build|--ci-refresh)
    build_site "${2:?pass the site output directory}" "${1#--ci-}"
    ;;
  --ci-verify)
    verify_moves "${2:?pass the site output directory}"
    ;;
  --ci-publish)
    publish_site "${2:?pass the path to index.html}" ci
    ;;
  *)
    echo "Usage: $0 [--ci-build DIRECTORY | --ci-refresh DIRECTORY | --ci-verify DIRECTORY | --ci-publish INDEX_HTML]" >&2
    exit 2
    ;;
esac
