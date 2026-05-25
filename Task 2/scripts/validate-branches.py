import argparse
import base64
import os
import sys

import requests
import yaml


def _auth_header(pat: str) -> dict:
    token = base64.b64encode(f":{pat}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def branch_exists(session: requests.Session, base_url: str, project: str,
                  repo: str, branch: str) -> bool:
    url = (
        f"{base_url}/{project}/_apis/git/repositories/{repo}/refs"
        f"?filter=heads/{branch}&api-version=7.1"
    )
    resp = session.get(url)
    if resp.status_code == 404:
        return False
    resp.raise_for_status()
    return len(resp.json().get("value", [])) > 0


def main():
    parser = argparse.ArgumentParser(description="Validate release branches exist in all repos")
    parser.add_argument("--config", required=True)
    parser.add_argument("--release", required=True)
    args = parser.parse_args()

    pat = os.environ.get("ADO_PAT", "")
    if not pat:
        print("ERROR: ADO_PAT environment variable is not set.")
        sys.exit(1)

    with open(args.config) as fh:
        config = yaml.safe_load(fh)

    org = config["organization"]
    project = config["project"]
    base_url = f"{config.get('adoBaseUrl', 'https://dev.azure.com')}/{org}"

    session = requests.Session()
    session.headers.update(_auth_header(pat))

    print(f"\nValidating release branch '{args.release}' in {len(config['repos'])} repos...\n")

    missing = []
    for repo_cfg in config["repos"]:
        repo = repo_cfg["name"]
        exists = branch_exists(session, base_url, project, repo, args.release)
        status = "FOUND  " if exists else "MISSING"
        print(f"  [{status}] {repo}")
        if not exists:
            missing.append(repo)

    print(f"\nResult: {len(config['repos']) - len(missing)} found, {len(missing)} missing")

    if missing:
        print("\nMissing branches in:")
        for r in missing:
            print(f"  - {r}")
        sys.exit(1)

    print("\nAll release branches validated successfully.")


if __name__ == "__main__":
    main()
