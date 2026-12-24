"""Public GitHub checks only. No local remotes, tokens or redirects. / 仅查询固定公开仓库。"""
import json
import os
import re
import subprocess
from urllib.request import HTTPRedirectHandler, build_opener

BASE = "https://api.github.com/repos/JayM0826/PAOS"
REQUIRED = {"takeover (ubuntu-24.04)", "takeover (windows-2025)",
            "spec-and-pilot-oracle", "rust-local-pilot (x86_64)", "rust-local-pilot (aarch64)",
            *(f"loop-ext4-enospc matched mounts ({n}-byte blocks)" for n in (1024, 2048, 4096))}
LIMIT = 2_000_000


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def public(path):
    url = BASE + path
    if os.name == "nt":
        # Use Windows trust roots, ignore curlrc. / 使用 Windows 信任库，忽略 curlrc。
        curl = os.path.join(os.environ["SystemRoot"], "System32", "curl.exe")
        data = subprocess.run([curl, "-q", "--proto", "=https", "--fail", "-s", "--max-time", "25",
                               "--max-filesize", str(LIMIT), "-w", "%{http_code}", url],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True).stdout
        if not data.endswith(b"200"):
            raise ValueError
        data = data[:-3]
    else:
        with build_opener(Direct).open(url, timeout=20) as reply:
            if reply.status != 200:
                raise ValueError
            data = reply.read(LIMIT+1)
    if len(data) > LIMIT:
        raise ValueError
    return json.loads(data)


def verify(sha, get=public):
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError

    def main():
        ref = get("/git/ref/heads/main")
        if ref["ref"] != "refs/heads/main" or ref["object"]["sha"] != sha:
            raise ValueError

    def latest():
        item = get("/actions/workflows/ci.yml/runs?branch=main&event=push&per_page=1")["workflow_runs"][0]
        if (item["head_sha"] != sha or item["head_branch"] != "main" or item["event"] != "push"
                or item["path"] != ".github/workflows/ci.yml"
                or item["status"] != "completed" or item["conclusion"] != "success"
                or any(type(item[k]) is not int or item[k] < 1 for k in ("id", "run_attempt"))):
            raise ValueError
        return item["id"], item["run_attempt"]

    main()
    run, attempt = latest()
    result = get(f"/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100")
    jobs = result["jobs"]
    if (result["total_count"] != len(jobs) or not REQUIRED.issubset(j["name"] for j in jobs)
            or any(j["head_sha"] != sha or j["run_id"] != run or j["run_attempt"] != attempt
                   or j["status"] != "completed" or j["conclusion"] != "success" for j in jobs)
            or latest() != (run, attempt)):
        raise ValueError
    main()
    return run
