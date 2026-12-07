"""GitHub Action entry point: diff .docx files changed in a pull request."""

import fnmatch
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from docx_diff import diff_markdown, docx_to_markdown

MARKER = "<!-- docx-diff-action -->"
API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
MAX_COMMENT = 60000  # GitHub's limit is 65536 characters


def api(method, path, token, body=None, accept="application/vnd.github+json"):
    url = path if path.startswith("http") else f"{API}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", accept)
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as resp:
        raw = resp.read()
        if accept.endswith("raw"):
            return raw
        return json.loads(raw) if raw else None


def get_file(repo, path, ref, token):
    quoted = urllib.parse.quote(path)
    try:
        return api("GET", f"/repos/{repo}/contents/{quoted}?ref={ref}", token,
                   accept="application/vnd.github.raw")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return b""
        raise


def list_pr_files(repo, number, token):
    files, page = [], 1
    while True:
        batch = api("GET", f"/repos/{repo}/pulls/{number}/files?per_page=100&page={page}", token)
        files.extend(batch)
        if len(batch) < 100:
            return files
        page += 1


def matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(os.path.basename(path), p)
               for p in patterns)


def build_report(results):
    if not results:
        return f"{MARKER}\n### 📄 docx diff\n\nNo text changes in Word files."
    parts = [MARKER, "### 📄 docx diff", ""]
    for r in results:
        parts.append(f"<details><summary><b>{r['name']}</b> — {r['status']} "
                     f"(+{r['added']} / -{r['removed']} lines)</summary>\n")
        parts.append("```diff\n" + r["diff"] + "\n```\n</details>\n")
    report = "\n".join(parts)
    if len(report) > MAX_COMMENT:
        report = report[:MAX_COMMENT] + "\n```\n\n⚠️ Diff truncated (too long for one comment)."
    return report


def upsert_comment(repo, number, token, body):
    comments = api("GET", f"/repos/{repo}/issues/{number}/comments?per_page=100", token)
    for c in comments:
        if MARKER in (c.get("body") or ""):
            api("PATCH", f"/repos/{repo}/issues/comments/{c['id']}", token, {"body": body})
            return
    api("POST", f"/repos/{repo}/issues/{number}/comments", token, {"body": body})


def set_output(name, value):
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"{name}={value}\n")


def get_input(name, default=""):
    # Runners keep hyphens in input names (INPUT_CONTEXT-LINES); accept both forms.
    key = "INPUT_" + name.upper()
    return os.environ.get(key) or os.environ.get(key.replace("-", "_")) or default


def main():
    token = get_input("github-token")
    patterns = [p.strip() for p in get_input("pattern", "**/*.docx").split(",") if p.strip()]
    context = int(get_input("context-lines", "3"))
    want_comment = get_input("comment", "true").lower() == "true"

    with open(os.environ["GITHUB_EVENT_PATH"]) as f:
        event = json.load(f)
    pr = event.get("pull_request")
    if not pr:
        print("Not a pull_request event; nothing to do.")
        return 0

    base_repo = pr["base"]["repo"]["full_name"]
    head_repo = pr["head"]["repo"]["full_name"]
    number = pr["number"]

    results = []
    for f in list_pr_files(base_repo, number, token):
        name = f["filename"]
        if not matches(name, patterns):
            continue
        old_name = f.get("previous_filename", name)
        old = b"" if f["status"] == "added" else get_file(base_repo, old_name, pr["base"]["sha"], token)
        new = b"" if f["status"] == "removed" else get_file(head_repo, name, pr["head"]["sha"], token)
        try:
            diff, added, removed = diff_markdown(
                docx_to_markdown(old), docx_to_markdown(new), old_name, name, context)
        except Exception as e:  # a broken file should not fail the whole run
            print(f"::warning file={name}::Could not convert: {e}")
            continue
        if diff:
            results.append({"name": name, "status": f["status"], "diff": diff,
                            "added": added, "removed": removed})

    report = build_report(results)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as s:
            s.write(report + "\n")
    set_output("changed-files", len(results))

    if want_comment:
        try:
            upsert_comment(base_repo, number, token, report)
        except urllib.error.HTTPError as e:
            # e.g. PRs from forks get a read-only token
            print(f"::warning::Could not post comment ({e.code}); see the job summary instead.")
    print(f"Diffed {len(results)} Word file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
