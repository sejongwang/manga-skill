"""Write a deterministic index of a bounded local Git history for editorial research."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", help="Exclusive ancestor of --head")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    def git(*command):
        return subprocess.check_output(["git", "-C", str(args.repository), *command])

    def commit(ref):
        return git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()

    try:
        head = commit(args.head)
        base = commit(args.base) if args.base else None
        if base and git("merge-base", head, base).decode().strip() != base:
            parser.error("The exclusive base must be an ancestor of the selected head.")
        span = f"{base}..{head}" if base else head
        stream = git("log", "--no-show-signature", "--reverse", "--topo-order", "-z",
                     "--format=%H%x00%P%x00%aI%x00%cI%x00%an%x00%s%x00%b", span, "--")
        shallow = git("rev-parse", "--is-shallow-repository").strip() == b"true"
        primary = git("rev-list", "--first-parent", "--reverse", span, "--").decode().splitlines()
    except (OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Could not read the selected Git range: {error}\n")

    fields = stream.removesuffix(b"\0").decode("utf-8", errors="replace").split("\0") if stream else []
    if len(fields) % 7:
        parser.error("Git returned an incomplete record.")
    records = []
    for i in range(0, len(fields), 7):
        sha, parents, authored, committed, author, subject, body = fields[i:i + 7]
        records.append({"id": f"git:{sha}", "locator": sha, "parents": parents.split(),
                        "authorDate": authored, "committerDate": committed,
                        "author": author, "subject": subject, "body": body})
    index = {"head": head, "baseExclusive": base, "shallow": shallow, "firstParent": primary, "records": records}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=args.out.parent, encoding="utf-8", newline="\n", delete=False) as handle:
        json.dump(index, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(handle.name, args.out)


if __name__ == "__main__":
    main()
