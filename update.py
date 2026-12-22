"""Builds repo.json from the repo.json of every plugin listed in plugins.json.

    python update.py

No longer runs: since 2026-12-22 every plugin has its own link again and this list stays at
its last state (see README.md). Until then it ran every hour as a GitHub Action. If a plugin cannot be read, its last known entry
stays, so a short outage never removes a plugin from the list.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "repo.json"
REQUIRED = ("InternalName", "Name", "AssemblyVersion", "DalamudApiLevel", "RepoUrl", "DownloadLinkInstall",
            "DownloadLinkUpdate")


def download(url, attempts=3):
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "plugin-list-updater"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8-sig"))
        except (OSError, ValueError) as error:
            # A missing file will not appear by asking again.
            if attempt == attempts or (isinstance(error, urllib.error.HTTPError) and error.code == 404):
                raise
            time.sleep(2 * attempt)


def check(entries):
    """Rejects anything Dalamud could not use."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("not a list of plugins")
    for entry in entries:
        missing = [key for key in REQUIRED if not entry.get(key)]
        if missing:
            raise ValueError(f"{entry.get('InternalName', 'entry')} lacks {', '.join(missing)}")
    return entries


def merge(sources, known, load=download):
    """Returns the merged list and the problems found on the way."""
    merged, problems = [], []
    for url in sources:
        repository = "/".join(url.split("/")[3:5]).lower()
        try:
            entries = check(load(url))
        except (OSError, ValueError) as error:
            problems.append(f"{url}: {error}")
            entries = [entry for entry in known
                       if "/".join(entry.get("RepoUrl", "").split("/")[3:5]).lower() == repository]
        for entry in entries:
            if any(other["InternalName"] == entry["InternalName"] for other in merged):
                problems.append(f"{url}: {entry['InternalName']} is listed twice")
            else:
                merged.append(entry)
    return merged, problems


def main():
    sources = json.loads((ROOT / "plugins.json").read_text(encoding="utf-8"))
    known = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else []
    merged, problems = merge(sources, known)

    for problem in problems:
        print(f"PROBLEM {problem}")
    if not merged:
        sys.exit("No plugin could be read; repo.json stays as it is.")

    if merged == known:
        print("Nothing new.")
    else:
        OUTPUT.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print("Updated: " + ", ".join(f"{entry['Name']} {entry['AssemblyVersion']}" for entry in merged))

    # Marks the run as failed, so a broken source gets noticed. What could be read is saved.
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    main()
