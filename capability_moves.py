"""Follow unique, byte-identical source moves without guessing new capabilities."""

from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

from build import assign_capability, is_source, parse_taxonomy

# Empty marker files have no content to establish their role.
EMPTY_BLOB = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def unique_blobs(files):
    counts = Counter(files.values())
    return {oid: path for path, oid in files.items() if counts[oid] == 1 and oid != EMPTY_BLOB}


def literal_source(path):
    return (re.fullmatch(r"[\w./+@-]+", path) and is_source(path)
            and ".." not in path.split("/") and str(PurePosixPath(path)) == path
            and not path.startswith("/"))


def move_owner(caps, src, dst):
    if not literal_source(src) or not literal_source(dst):
        return None
    if PurePosixPath(src).suffix != PurePosixPath(dst).suffix or assign_capability(dst, caps):
        return None
    return assign_capability(src, caps)


def moves(caps, before, after):
    old = unique_blobs(before)
    new = unique_blobs(after)
    for oid in sorted(old.keys() & new.keys()):
        src, dst = old[oid], new[oid]
        if src in after or dst in before:
            continue
        if move_owner(caps, src, dst):
            yield [src, dst]


def replace_paths(text, raw):
    """Preserve hand formatting and verify that only the intended arrays changed."""
    arrays = iter(cap["paths"] for repo in raw["repos"].values()
                  for cap in repo["capabilities"] if "paths" in cap)

    def update(match):
        paths = next(arrays)
        if json.loads(match[2]) == paths:
            return match[0]
        return match[1] + json.dumps(paths, ensure_ascii=False)

    updated = re.sub(r'("paths"\s*:\s*)(\[(?:[^"\]]|"(?:[^"\\]|\\.)*")*\])', update, text)
    if json.loads(updated) != raw:
        raise ValueError("Cannot safely preserve capabilities.json formatting")
    return updated


def apply_plan(text, plan):
    raw = json.loads(text)
    taxonomy = parse_taxonomy(raw)
    for repo, pairs in plan.items():
        caps = taxonomy.repos[repo].capabilities
        for src, dst in pairs:
            owner = move_owner(caps, src, dst)
            if owner is None:
                raise ValueError("Move must preserve ownership and target an unmapped source")
            paths = raw["repos"][repo]["capabilities"][caps.index(owner)]["paths"]
            if src in paths:
                paths[paths.index(src)] = dst
            else:
                paths.append(dst)
    return replace_paths(text, raw)


def tree(repo, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a complete Git commit ID")
    git = ["git", "-C", repo]
    try:
        result = subprocess.check_output(git + ["ls-tree", "-rz", revision], stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        # CI uses shallow public clones. Fetch only the previous published tree.
        subprocess.check_call(git + ["fetch", "-q", "--depth=1", "--filter=blob:none", "origin", revision])
        result = subprocess.check_output(git + ["ls-tree", "-rz", revision])
    files = {}
    for entry in result.decode().split("\0")[:-1]:
        info, path = entry.split("\t", 1)
        mode, _, oid = info.split()
        if mode in {"100644", "100755"}:
            files[path] = oid
    return files


def prepare(root, text, before, after):
    plan = {}
    for name, spec in parse_taxonomy(json.loads(text)).repos.items():
        if not spec.capabilities or name not in before or name not in after or before[name] == after[name]:
            continue
        repo = root / name
        try:
            pairs = list(moves(spec.capabilities, tree(repo, before[name]), tree(repo, after[name])))
        except subprocess.CalledProcessError:
            print(f"::warning::Cannot verify moves in {name}. Review its paths manually.")
            continue
        if pairs:
            plan[name] = pairs
    return plan


def revisions(path):
    return dict(line.split() for line in path.read_text().splitlines())


def main(plan_path, *snapshots):
    root = Path(__file__).absolute().parent
    taxonomy = root / "capabilities.json"
    text = taxonomy.read_text()
    if snapshots:
        plan = prepare(root.parent, text, *(revisions(path) for path in snapshots))
        if not plan:
            return
    else:
        plan = json.loads(plan_path.read_text())
    updated = apply_plan(text, plan)
    if snapshots:
        plan_path.write_text(json.dumps(plan))
    taxonomy.write_text(updated)
    for name, pairs in plan.items():
        for src, dst in pairs:
            print(f"{name}: {src} -> {dst}")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
