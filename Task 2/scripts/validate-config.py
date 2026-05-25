
import argparse
import re
import sys

import yaml

PLACEHOLDER_PATTERN = re.compile(r"<[A-Z_]+>")
VALID_BRANCH_PATTERN = re.compile(r"^[a-zA-Z0-9_.\-/]+$")


def error(msg: str) -> None:
    print(f"  [ERROR] {msg}")


def warn(msg: str) -> None:
    print(f"  [WARN]  {msg}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--release", required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()

    with open(args.config) as fh:
        config = yaml.safe_load(fh)

    errors = []

    # --- top-level required fields ---
    for field in ("organization", "project", "repos"):
        if not config.get(field):
            errors.append(f"Missing required field '{field}' in repos-config.yaml")

    # --- detect unfilled placeholders ---
    for field in ("organization", "project"):
        value = str(config.get(field, ""))
        if PLACEHOLDER_PATTERN.search(value):
            errors.append(f"Field '{field}' still contains a placeholder: {value}")

    # --- repos list ---
    repos = config.get("repos", [])
    if not repos:
        errors.append("repos list is empty — add at least one repository")
    elif len(repos) == 0:
        warn("repos list has 0 entries")

    seen_names = set()
    for i, repo in enumerate(repos):
        name = repo.get("name", "")
        if not name:
            errors.append(f"repos[{i}] is missing a 'name' field")
            continue
        if PLACEHOLDER_PATTERN.search(name):
            errors.append(f"repo '{name}' still contains a placeholder value")
        if name in seen_names:
            errors.append(f"Duplicate repo name: '{name}'")
        seen_names.add(name)

        if "sourceBranch" in repo and not VALID_BRANCH_PATTERN.match(repo["sourceBranch"]):
            errors.append(f"repo '{name}': invalid sourceBranch '{repo['sourceBranch']}'")

    # --- validate branch name parameters ---
    for param_name, value in [("--release", args.release), ("--source", args.source)]:
        if not VALID_BRANCH_PATTERN.match(value):
            errors.append(f"Parameter '{param_name}' has an invalid branch name: '{value}'")
        if PLACEHOLDER_PATTERN.search(value):
            errors.append(f"Parameter '{param_name}' still contains a placeholder: '{value}'")

    # --- report ---
    print("\n" + "=" * 50)
    print("  CONFIG VALIDATION")
    print("=" * 50)
    print(f"  Organization : {config.get('organization', 'N/A')}")
    print(f"  Project      : {config.get('project', 'N/A')}")
    print(f"  Repos        : {len(repos)}")
    print(f"  Release      : {args.release}")
    print(f"  Source       : {args.source}")
    print("=" * 50)

    if errors:
        print(f"\nFound {len(errors)} error(s):\n")
        for e in errors:
            error(e)
        sys.exit(1)

    print("\nValidation passed. Ready to create release branches.")


if __name__ == "__main__":
    main()
