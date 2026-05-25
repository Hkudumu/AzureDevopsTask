
import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import requests
import yaml



# ADO REST API helpers


def _auth_header(pat: str) -> dict:
    token = base64.b64encode(f":{pat}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
    }


def get_branch_ref(session: requests.Session, base_url: str, project: str,
                   repo: str, branch: str) -> dict | None:
    """Return the ref object for a branch, or None if it does not exist."""
    url = (
        f"{base_url}/{project}/_apis/git/repositories/{repo}/refs"
        f"?filter=heads/{branch}&api-version=7.1"
    )
    resp = session.get(url)
    resp.raise_for_status()
    items = resp.json().get("value", [])
    return items[0] if items else None


def create_or_update_branch(session: requests.Session, base_url: str,
                             project: str, repo: str,
                             release_branch: str, source_sha: str,
                             existing_sha: str | None) -> dict:
    """
    Create a new branch or fast-forward an existing one to source_sha.
    Returns the ADO ref-update result object.
    """
    old_object_id = existing_sha or "0" * 40
    payload = [{
        "name": f"refs/heads/{release_branch}",
        "newObjectId": source_sha,
        "oldObjectId": old_object_id,
    }]
    url = (
        f"{base_url}/{project}/_apis/git/repositories/{repo}/refs"
        f"?api-version=7.1"
    )
    resp = session.post(url, json=payload)
    resp.raise_for_status()
    return resp.json()["value"][0]


def create_pull_request(session: requests.Session, base_url: str,
                        project: str, repo: str,
                        release_branch: str, target_branch: str,
                        title: str) -> dict:
    """Open a PR from release_branch → target_branch."""
    payload = {
        "title": title,
        "sourceRefName": f"refs/heads/{release_branch}",
        "targetRefName": f"refs/heads/{target_branch}",
        "description": f"Automated release PR: merge `{release_branch}` into `{target_branch}`",
    }
    url = (
        f"{base_url}/{project}/_apis/git/repositories/{repo}/pullrequests"
        f"?api-version=7.1"
    )
    resp = session.post(url, json=payload)
    resp.raise_for_status()
    return resp.json()



# Core logic


def process_repos(config: dict, release_branch: str, source_branch_override: str,
                  create_prs: bool, session: requests.Session) -> list[dict]:
    """
    Iterate every repo in config and create/update its release branch.
    Returns a list of result dicts (one per repo).
    """
    org = config["organization"]
    project = config["project"]
    base_url = f"{config.get('adoBaseUrl', 'https://dev.azure.com')}/{org}"
    default_source = config.get("defaultSourceBranch", "dev")
    default_target = config.get("defaultTargetBranch", "main")

    results = []

    for repo_cfg in config["repos"]:
        repo = repo_cfg["name"]
        source = source_branch_override or repo_cfg.get("sourceBranch", default_source)
        result = {"repo": repo, "source": source, "release": release_branch,
                  "status": "UNKNOWN", "detail": ""}

        try:
            # 1. Resolve source branch HEAD SHA
            source_ref = get_branch_ref(session, base_url, project, repo, source)
            if not source_ref:
                result["status"] = "FAILED"
                result["detail"] = f"Source branch '{source}' not found in repo '{repo}'"
                results.append(result)
                print(f"  [FAIL] {repo}: {result['detail']}")
                continue

            source_sha = source_ref["objectId"]

            # 2. Check if release branch already exists
            existing_ref = get_branch_ref(session, base_url, project, repo, release_branch)
            existing_sha = existing_ref["objectId"] if existing_ref else None
            action = "updated" if existing_sha else "created"

            # 3. Create or fast-forward the release branch
            ref_result = create_or_update_branch(
                session, base_url, project, repo,
                release_branch, source_sha, existing_sha
            )

            if not ref_result.get("success", True):
                raise RuntimeError(ref_result.get("customMessage", "Unknown ADO error"))

            result["status"] = "OK"
            result["detail"] = f"Branch {action} at {source_sha[:8]} (from '{source}')"
            print(f"  [OK]   {repo}: {result['detail']}")

            # 4. Optionally create a PR
            if create_prs:
                pr_title = f"Release: merge {release_branch} → {default_target}"
                pr = create_pull_request(
                    session, base_url, project, repo,
                    release_branch, default_target, pr_title
                )
                pr_url = pr.get("url", "")
                result["pr_id"] = pr.get("pullRequestId")
                result["pr_url"] = pr_url
                print(f"         PR #{result['pr_id']} opened: {pr_url}")

        except requests.HTTPError as exc:
            result["status"] = "FAILED"
            result["detail"] = f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
            print(f"  [FAIL] {repo}: {result['detail']}")
        except Exception as exc:
            result["status"] = "FAILED"
            result["detail"] = str(exc)
            print(f"  [FAIL] {repo}: {result['detail']}")

        results.append(result)
        time.sleep(0.3)  # gentle throttle to avoid ADO rate limits

    return results


def write_summary(results: list[dict], output_dir: str) -> None:
    """Write a JSON summary + print a human-readable table."""
    ok = [r for r in results if r["status"] == "OK"]
    failed = [r for r in results if r["status"] == "FAILED"]

    print("\n" + "=" * 60)
    print("  RELEASE BRANCH SUMMARY")
    print("=" * 60)
    print(f"  Total   : {len(results)}")
    print(f"  Success : {len(ok)}")
    print(f"  Failed  : {len(failed)}")
    print("=" * 60)
    if failed:
        print("\nFailed repos:")
        for r in failed:
            print(f"  - {r['repo']}: {r['detail']}")

    # Write artifact
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    summary_file = Path(output_dir) / "release-summary.json"
    with open(summary_file, "w") as fh:
        json.dump({"results": results, "ok": len(ok), "failed": len(failed)}, fh, indent=2)
    print(f"\nSummary written to: {summary_file}")

    # Fail the pipeline step if any repo failed
    if failed:
        sys.exit(1)



# Entry point


def main():
    parser = argparse.ArgumentParser(description="Create release branches across multiple ADO repos")
    parser.add_argument("--config", required=True, help="Path to repos-config.yaml")
    parser.add_argument("--release", required=True, help="Release branch name (e.g. release/2024.11.01)")
    parser.add_argument("--source", default="", help="Source branch override (overrides per-repo config)")
    parser.add_argument("--create-prs", action="store_true", help="Create PRs from release to main")
    args = parser.parse_args()

    pat = os.environ.get("ADO_PAT", "")
    if not pat:
        print("ERROR: ADO_PAT environment variable is not set.")
        sys.exit(1)

    with open(args.config) as fh:
        config = yaml.safe_load(fh)

    session = requests.Session()
    session.headers.update(_auth_header(pat))

    print(f"\nCreating release branch '{args.release}' across {len(config['repos'])} repos...\n")

    results = process_repos(
        config=config,
        release_branch=args.release,
        source_branch_override=args.source,
        create_prs=args.create_prs,
        session=session,
    )

    artifact_dir = os.environ.get("BUILD_ARTIFACTSTAGINGDIRECTORY", "/tmp/release-output")
    write_summary(results, artifact_dir)


if __name__ == "__main__":
    main()
