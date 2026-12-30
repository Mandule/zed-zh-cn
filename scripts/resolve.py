"""Choose an official stable Zed release, with no checkout of untrusted branches."""
import os
import re
import subprocess
from pathlib import Path

from localize import BASE, COMMIT

UPSTREAM = "zed-industries/zed"
VERSION = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")


def query(endpoint, jq):
    return subprocess.check_output(["gh", "api", endpoint, "--jq", jq], text=True).strip()


def resolve(event, target, repo):
    if target and not VERSION.fullmatch(target):
        raise ValueError("expected vX.Y.Z")
    release = "tags/" + target if target else "latest"
    tag = query(f"repos/{UPSTREAM}/releases/{release}", "select(.prerelease == false and .draft == false) | .tag_name")
    if not VERSION.fullmatch(tag) or (target and tag != target):
        raise ValueError("expected a published stable release")
    sha = query(f"repos/{UPSTREAM}/commits/{tag}", ".sha")
    if not re.fullmatch("[0-9a-f]{40}", sha) or (tag == "v" + BASE and sha != COMMIT):
        raise ValueError("unexpected upstream commit")
    if tuple(map(int, tag[1:].split("."))) < tuple(map(int, BASE.split("."))):
        raise ValueError("release predates this catalog")
    if event == "schedule":
        previous = query(f"repos/{repo}/releases?per_page=100", ".[] | select(.draft == false) | .tag_name")
        if any(name.startswith(tag + "-zh.") for name in previous.splitlines()):
            return {"build": "false", "tag": tag, "sha": sha}
    return {"build": "true", "tag": tag, "sha": sha}


if __name__ == "__main__":
    values = resolve(os.environ["GITHUB_EVENT_NAME"], os.getenv("REQUESTED", ""), os.environ["GITHUB_REPOSITORY"])
    print(values)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        for key, value in values.items():
            print(f"{key}={value}", file=out)
