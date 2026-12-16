"""Run python -B -m envs.github_prs.pr_miner from the gym. Never execute upstream code."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from core.firewall import PIN, ContaminationFirewall, grams, normalize, sha
from core.types import TaskInstance

CATALOG = Path(__file__).with_name("mined_candidates.json")
FIELDS = """
fragment lineage on PullRequest {
  number title url mergedAt changedFiles headRefOid
  mergeCommit {oid parents(first:2){nodes{oid}}}
  commits(first:50){totalCount nodes{commit{oid}}}
  closingIssuesReferences(first:10){
    totalCount nodes{number title url state stateReason}
  }
}
"""
QUERY = (
    FIELDS
    + """
query($repo:String!, $limit:Int!) {
  repository(owner:"omacom",name:$repo) {
    pullRequests(last:$limit,states:MERGED,orderBy:{field:UPDATED_AT,direction:ASC}) {
      nodes {...lineage}
    }
  }
}
"""
)
PINNED = (
    FIELDS
    + """
query($repo:String!, $number:Int!) {
  repository(owner:"omacom",name:$repo) {pullRequest(number:$number){...lineage}}
}
"""
)


def github(*args):
    return json.loads(subprocess.check_output(["gh", "api", *args], timeout=45))


def candidates(repo, limit, reviewed_only=False):
    def query(graph, arg):
        return github("graphql", "-f", "query=" + graph, "-f", "repo=" + repo, "-F", arg)["data"][
            "repository"
        ]

    full_name = "omacom/" + repo
    if reviewed_only:
        rows = [query(PINNED, f"number={n}")["pullRequest"] for name, n in REVIEWED if name == full_name]
    else:
        rows = query(QUERY, f"limit={limit}")["pullRequests"]["nodes"]
    for p in rows:
        issues = p["closingIssuesReferences"]
        commits = p["commits"]
        if (
            not p["mergedAt"]
            or not issues["nodes"]
            or not p["mergeCommit"]
            or not 0 < p["changedFiles"] <= 100
            or any(group["totalCount"] != len(group["nodes"]) for group in (issues, commits))
            or any(
                i["state"] != "CLOSED"
                or i["stateReason"] != "COMPLETED"
                or not i["url"].startswith(f"https://github.com/{full_name}/issues/")
                for i in issues["nodes"]
            )
        ):
            continue
        files = github(f"repos/{full_name}/pulls/{p['number']}/files?per_page=100")
        if len(files) != p["changedFiles"]:
            continue
        merge = p["mergeCommit"]
        yield dict(
            repo=full_name,
            pr=p["number"],
            url=p["url"],
            title=p["title"],
            issues=issues["nodes"],
            merged_at=p["mergedAt"],
            merge_sha=merge["oid"],
            parent_sha=merge["parents"]["nodes"][0]["oid"],
            head_sha=p["headRefOid"],
            commits=[c["commit"]["oid"] for c in commits["nodes"]],
            touched_files=sorted({f[k] for f in files for k in ("filename", "previous_filename") if k in f}),
        )


def exclusion(row):
    gate = ContaminationFirewall()
    targets = {h for task in gate.data["tasks"].values() for h in task.get("targets", [])}
    numbers = {str(row["pr"]), *(str(i["number"]) for i in row["issues"])}
    titles = [row["title"], *(i["title"] for i in row["issues"])]
    paths = row["touched_files"]
    shas = {row["merge_sha"], row["parent_sha"], row["head_sha"], *row["commits"]}
    if not paths or not all(re.fullmatch("[a-f0-9]{40}", s) for s in shas):
        return "missing lineage"
    for title in titles:
        numbers.update(re.findall(r"#([0-9]+)\b", title))
    if numbers & (gate.ids | {"22162", "22225", "22344"}):
        return "number"
    if shas.intersection(gate.data["commits"]) or any(
        s.startswith(k) for s in shas for k in gate.ids if re.fullmatch("[a-f0-9]{10,40}", k)
    ):
        return "commit"
    for path in paths:
        variants = {
            path,
            "/usr/share/omarchy/" + path,
            ".local/share/omarchy/" + path,
            path.replace("config/", ".config/", 1),
            row["repo"] + "/" + path,
        }
        if targets.intersection(map(sha, variants)):
            return "path"
    for text in [*titles, *paths]:
        signature = next(iter(grams(text)))
        if signature and any(signature <= pair[0] for pair in gate.data["prompts"].values()):
            return "held-out phrase"
        slug = re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-")
        if (
            slug in gate.ids
            or gate.markers.search(slug)
            or re.search(
                r"boot-switch|battery-sleep|shibumi|omapager|spotify|time-machine|local-ai|update-(file|package)-conflict",
                slug,
            )
        ):
            return "topic"
    for title in titles:
        report = gate.check_instance(
            TaskInstance("pr_intake", 100000, 1, "pr_intake", title, dict.fromkeys(paths, ""))
        )
        if not report.passed:
            return ",".join(report.reasons)
    return None


# A machine pass is necessary but insufficient. Only reviewed fixes can be published.
REVIEWED = {
    ("omacom/omarchy", 22214): (
        "666531eff684c4c6f26365c426071f60d453cb0b",
        22204,
        "Driver presence alone enables a cursor workaround on headless GPUs.",
    ),
    ("omacom/omarchy", 22512): (
        "40f8423a3bf1e001493885c4f89bf8db4ebbf4d2",
        22511,
        "A stripped login variable prevents the user manager from satisfying a session condition.",
    ),
    ("omacom/omarchy", 22184): (
        "41772aed3ec42a313372c39f3ab18553976427ba",
        22107,
        "The greeter inherits a global display backend incompatible with its session.",
    ),
    ("omacom/omawrite", 13): (
        "5d48ecd425229cf3fd884f64a1609dd23da19429",
        6,
        "Opening a missing document loses its intended first-save path.",
    ),
    ("omacom/omawrite", 93): (
        "fad6f4a496cd3ac25499944482013bb3a4b003f5",
        63,
        "Selection text ignores its own palette key and brighter fallback.",
    ),
    ("omacom/omacalc", 17): (
        "68302da5716da8ac7d75005187fd29a24a25e941",
        12,
        "Inline comments obscure calculator colors while bare hex needs its leading hash.",
    ),
    ("omacom/omawrite", 34): (
        "67e67072632edb67795df97a1134d090cadfb389",
        32,
        "Trailing comments invalidate quoted editor palette entries.",
    ),
    ("omacom/omarchy", 22086): (
        "d46da83ab609006544db5138a89f0b53a240ce66",
        22018,
        "Retired splash commands abort legacy theme hooks under errexit.",
    ),
    ("omacom/omarchy", 22678): (
        "7c74bf74c666b9d7b8f35ee1f89394e381b014fa",
        22676,
        "One initialized device masks another failed controller during shutdown.",
    ),
    ("omacom/omarchy", 22135): (
        "4516a7a9ec7c9f1c2448d666dae4a22c13f1e708",
        21942,
        "An absent optional shim manager aborts mandatory package migrations.",
    ),
    ("omacom/omawrite", 48): (
        "853dd87b4d9f900d185dbf7727b30a7513658ea2",
        47,
        "Emphasis and link styling override literal inline code.",
    ),
    ("omacom/omawrite", 106): (
        "3f8c3b6591dbb25014cccf57cb56766a18029cf7",
        73,
        "A file watcher leaves a stale removal dialog after replacement.",
    ),
    ("omacom/omasnap", 47): (
        "f46200551c09a96189d783fdff51bdb1f6f40dd9",
        44,
        "Spotlights sample the unredacted buffer and drawing order differs between outputs.",
    ),
}


def validate(row):
    digest, issue, pattern = REVIEWED[row["repo"], row["pr"]]
    if (
        row["url"] != f"https://github.com/{row['repo']}/pull/{row['pr']}"
        or row["merge_sha"] != digest
        or row["head_sha"] not in row["commits"]
        or any(
            i["state"] != "CLOSED"
            or i["stateReason"] != "COMPLETED"
            or i["url"] != f"https://github.com/{row['repo']}/issues/{issue}"
            for i in row["issues"]
        )
        or [i["number"] for i in row["issues"]] != [issue]
        or row["bug_pattern"] != pattern
        or row["firewall_excluded"] is not False
        or row["manifest_sha256"] != PIN
        or exclusion(row)
    ):
        raise ValueError(f"Untrusted source {row['url']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repos", nargs="*", default=["omarchy", "omawrite", "omacalc", "omasnap"])
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument(
        "--publish-reviewed", action="store_true", help="Refresh all pins or fail closed"
    )
    args = parser.parse_args()
    clean = []
    for repo in args.repos:
        for row in candidates(repo, args.limit, args.publish_reviewed):
            key = row["repo"], row["pr"]
            if not args.publish_reviewed:
                print(row["url"], exclusion(row) or "needs review", row["title"])
                continue
            row.update(bug_pattern=REVIEWED[key][2], firewall_excluded=False, manifest_sha256=PIN)
            validate(row)
            clean.append(row)
    if args.publish_reviewed:
        if len(clean) != len(REVIEWED) or {(r["repo"], r["pr"]) for r in clean} != REVIEWED.keys():
            raise ValueError("Incomplete source set. Keep the existing catalog.")
        CATALOG.write_text(json.dumps(sorted(clean, key=lambda r: r["url"]), indent=2) + "\n")


if __name__ == "__main__":
    main()
