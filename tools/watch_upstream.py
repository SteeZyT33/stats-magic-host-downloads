"""Notice new upstream releases of the plugins in plugins/catalog.json and open an issue for each one.

    python tools/watch_upstream.py             open an issue per new release (needs GH_TOKEN, gh)
    python tools/watch_upstream.py --dry-run   print the issues instead

For each plugin it reads the newest GitHub release with the same major version as our pin (drafts and,
except for Metamod's 2.0 builds, pre-releases are skipped). When that version is newer than the list's it
downloads the Windows and Linux files, computes their SHA-256 and opens an issue with the catalog.json entry
ready to paste. Each plugin has at most one open issue: a newer release rewrites it. It never edits the
list, merges or signs: a person makes the list change and approves the Sign plugin list run as before.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / "plugins" / "catalog.json"
LABEL = "upstream-release"
ASSIGNEE = os.environ.get("WATCH_ASSIGNEE", "SteeZyT33")

# key in catalog.json -> where releases come from, how a tag becomes our version, and the files we use.
UPSTREAM = {
    "metamod": {
        "name": "Metamod:Source",
        "repo": "alliedmodders/metamod-source",
        "prerelease": True,  # every 2.0 build for CS2 is published as a pre-release
        "version": lambda tag: re.sub(r"^(\d+\.\d+\.\d+)\.(\d+)$", r"\1-git\2", tag),
        "files": {"windows": "mmsource-{v}-windows.zip", "linux": "mmsource-{v}-linux.tar.gz"},
    },
    "counterstrikesharp": {
        "name": "CounterStrikeSharp",
        "repo": "roflmuffin/CounterStrikeSharp",
        "version": lambda tag: tag.removeprefix("v"),
        "files": {
            "windows": "counterstrikesharp-with-runtime-windows-{v}.zip",
            "linux": "counterstrikesharp-with-runtime-linux-{v}.zip",
        },
    },
    "multiaddonmanager": {
        "name": "MultiAddonManager",
        "repo": "Source2ZE/MultiAddonManager",
        "version": lambda tag: tag.removeprefix("v"),
        "files": {"windows": "MultiAddonManager-v{v}-windows.zip", "linux": "MultiAddonManager-v{v}-steamrt3.tar.gz"},
    },
    "matchzy": {
        "name": "MatchZy",
        "repo": "shobhit-pathak/MatchZy",
        "version": lambda tag: tag.removeprefix("v"),
        "files": {"any": "MatchZy-{v}.zip"},
    },
}

# Where the same pins are built into Stats Magic Host (the floor a host uses before it has a signed list).
BUILT_IN = {
    "metamod": "backend/host_map_vote_install.py: METAMOD_BUILD, _MM_BASE and the two metamod sha256 values",
    "counterstrikesharp": "backend/host_map_vote_install.py: CSS_VERSION and the two css sha256 values. "
    "Also check the CounterStrikeSharp.API PackageReference in host-plugins/StatsMagic.*/StatsMagic.*.csproj",
    "multiaddonmanager": "backend/host_map_vote_install.py: MAM_VERSION and the two mam sha256 values",
    "matchzy": "backend/host_matchzy.py: MATCHZY_VERSION and its sha256",
}


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version))


def _request(url: str) -> urllib.request.Request:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "stats-magic-upstream-watch"}
    token = os.environ.get("GH_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def newest_release(spec: dict, current: str) -> dict | None:
    """The newest release with the same major version as our pin (Metamod's "latest" is the 1.x line)."""
    url = f"https://api.github.com/repos/{spec['repo']}/releases?per_page=50"
    with urllib.request.urlopen(_request(url), timeout=60) as r:
        releases = json.load(r)
    major = version_key(current)[:1]
    usable = [release for release in releases if not release["draft"]
              and (spec.get("prerelease") or not release["prerelease"])
              and version_key(spec["version"](release["tag_name"]))[:1] == major]
    return max(usable, key=lambda release: version_key(spec["version"](release["tag_name"])), default=None)


def sha256_of(url: str) -> str:
    digest = hashlib.sha256()
    with urllib.request.urlopen(_request(url), timeout=300) as r:
        while chunk := r.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def downloads_for(spec: dict, version: str, release: dict) -> tuple[dict, list[str]]:
    """The catalog "downloads" object for this release, and the file names it lacks."""
    assets = {asset["name"]: asset for asset in release.get("assets", [])}
    downloads, missing = {}, []
    for platform, pattern in spec["files"].items():
        asset = assets.get(pattern.format(v=version))
        if asset is None:
            missing.append(pattern.format(v=version))
            continue
        sha = sha256_of(asset["browser_download_url"])
        published = (asset.get("digest") or "").removeprefix("sha256:")
        if published and published != sha:
            raise SystemExit(f"{asset['name']}: downloaded SHA-256 {sha} differs from GitHub's {published}")
        downloads[platform] = {"url": asset["browser_download_url"], "sha256": sha}
    return downloads, missing


def issue_body(key: str, spec: dict, current: str, version: str, release: dict, downloads: dict,
               missing: list[str], serial: int) -> str:
    notes = (release.get("body") or "").strip().splitlines()
    quoted = "\n".join(f"> {line}" for line in notes[:15]) or "> (no release notes)"
    if len(notes) > 15:
        quoted += "\n> ..."
    entry = f'    "{key}": ' + json.dumps({"version": version, "downloads": downloads}, indent=2).replace("\n", "\n    ")
    lines = [
        f"{spec['name']} **{version}** is out ({release.get('published_at', '')[:10]}). "
        f"The plugin list has **{current}**.",
        "",
        f"Release: {release.get('html_url')}",
        "",
        quoted,
        "",
    ]
    if missing:
        lines += [
            "**Files not found in the release:** " + ", ".join(f"`{name}`" for name in missing)
            + ". Upstream may have renamed them; check the release by hand before using the entry below.",
            "",
        ]
    lines += [
        "### plugins/catalog.json",
        "",
        f"Replace the `{key}` entry with this and raise `serial` from {serial} to {serial + 1} "
        "(if another list change merged first, use the next free serial):",
        "",
        "```json",
        entry,
        "```",
        "",
        "### Built-in pins (Stats Magic Host, optional)",
        "",
        BUILT_IN[key] + ".",
        "",
        "### To ship it",
        "",
        "1. Test it on a server first (for CounterStrikeSharp: start a map and play a round).",
        "2. Ask Claude in the Stats-Magic project to make the plugin list change from this issue, "
        "or edit plugins/catalog.json yourself.",
        "3. Merge that pull request, then approve the **Sign plugin list** run.",
        "",
        "_Opened by the Watch upstream releases workflow. It never edits, merges or signs the list._",
    ]
    return "\n".join(lines)


def existing_issues() -> list[dict]:
    out = subprocess.run(
        ["gh", "issue", "list", "--label", LABEL, "--state", "all", "--limit", "500",
         "--json", "number,title,state"],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def update_issue(number: int, title: str, body: str) -> None:
    subprocess.run(["gh", "issue", "edit", str(number), "--title", title, "--body", body], check=True)


def open_issue(title: str, body: str) -> None:
    subprocess.run(["gh", "label", "create", LABEL, "--color", "0e8a16", "--force",
                    "--description", "A newer upstream plugin release than plugins/catalog.json"], check=True)
    command = ["gh", "issue", "create", "--title", title, "--body", body, "--label", LABEL]
    if subprocess.run(command + ["--assignee", ASSIGNEE]).returncode != 0:
        subprocess.run(command, check=True)


def main(argv: list[str]) -> int:
    dry_run = "--dry-run" in argv
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    serial = catalog["serial"]
    issues = [] if dry_run else existing_issues()
    for key, spec in UPSTREAM.items():
        current = catalog["plugins"][key]["version"]
        release = newest_release(spec, current)
        if release is None:
            print(f"{spec['name']}: no stable release with the same major version as {current}")
            continue
        version = spec["version"](release["tag_name"])
        if version_key(version) <= version_key(current):
            print(f"{spec['name']}: {current} is current (upstream {version})")
            continue
        prefix = f"Upstream release: {spec['name']} "
        title = prefix + version
        if any(issue["title"] == title for issue in issues):
            print(f"{spec['name']}: {version} already has an issue")
            continue
        # One open issue per plugin: a newer release rewrites it instead of opening another.
        still_open = next((issue for issue in issues if issue["state"] == "OPEN"
                           and issue["title"].startswith(prefix)), None)
        downloads, missing = downloads_for(spec, version, release)
        published = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
        if missing and datetime.now(timezone.utc) - published < timedelta(hours=6):
            # Upstream may still be uploading; a later run sees the whole release.
            print(f"{spec['name']}: {version} is missing {', '.join(missing)}; waiting for the upload to finish")
            continue
        body = issue_body(key, spec, current, version, release, downloads, missing, serial)
        if dry_run:
            print(f"--- {title}\n{body}\n")
        elif still_open:
            update_issue(still_open["number"], title, body)
            print(f"{spec['name']}: moved issue #{still_open['number']} to {version}")
        else:
            open_issue(title, body)
            print(f"{spec['name']}: opened an issue for {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
