"""Verify published asset digests and check inventoried packages in OSV."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OSV = "https://api.osv.dev/v1/querybatch"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def verify_assets(assets):
    for asset in assets:
        url = asset["url"]
        with urlopen(url, timeout=90) as response:
            if response.geturl() != url:
                raise RuntimeError(f"Unexpected redirect: {url}")
            digest = hashlib.sha384()
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
        actual = "sha384-" + base64.b64encode(digest.digest()).decode()
        if actual != asset["integrity"]:
            raise RuntimeError(f"SHA-384 mismatch: {url}")
        print(f"Verified {url}")


def advisory_scan(packages, core):
    queries = [
        (f"{item['name']} {item['version']}", {
            "version": item["version"],
            "package": {"name": item["name"], "ecosystem": item["ecosystem"]},
        }) for item in packages
    ]
    queries.extend([
        (f"{core['npm']} {core['version']}", {
            "version": core["version"],
            "package": {"name": core["npm"], "ecosystem": "npm"},
        }),
        (f"FFmpeg {core['ffmpeg']} git commit", {"commit": core["ffmpegCommit"]}),
    ])
    failures = False
    while queries:
        payload = json.dumps({"queries": [query for _, query in queries]}).encode()
        request = Request(OSV, data=payload, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=60) as response:
            results = json.load(response)["results"]
        if len(results) != len(queries):
            raise RuntimeError("OSV returned an incomplete response")
        next_page = []
        for (name, query), result in zip(queries, results):
            ids = [entry["id"] for entry in result.get("vulns", [])]
            if ids:
                failures = True
                print(f"{name}: {', '.join(ids)}")
            else:
                print(f"{name}: no matching OSV advisories in this response")
            if token := result.get("next_page_token"):
                next_page.append((name, {**query, "page_token": token}))
        queries = next_page
    return failures



def verify_upgrade_candidate():
    """One-time preflight: compare the exact published npm tarball with CDN assets."""
    import io
    import tarfile
    version = "0.19.0"
    npm = "@project516/ffmpeg-wasm-core"
    registry = "https://registry.npmjs.org/@project516%2fffmpeg-wasm-core/" + version
    with urlopen(registry, timeout=60) as response:
        metadata = json.load(response)
    if metadata["name"] != npm or metadata["version"] != version:
        raise RuntimeError("Unexpected npm package metadata")
    dist = metadata["dist"]
    if not dist["tarball"].startswith("https://registry.npmjs.org/"):
        raise RuntimeError("Unexpected tarball host")
    with urlopen(dist["tarball"], timeout=90) as response:
        if not response.geturl().startswith("https://registry.npmjs.org/"):
            raise RuntimeError("Unexpected tarball redirect")
        archive = response.read(100 * 1024 * 1024 + 1)
    if len(archive) > 100 * 1024 * 1024:
        raise RuntimeError("Tarball exceeds limit")
    actual = "sha512-" + base64.b64encode(hashlib.sha512(archive).digest()).decode()
    if actual not in dist["integrity"].split():
        raise RuntimeError("npm tarball integrity mismatch")
    if metadata.get("gitHead") and metadata["gitHead"] != "335efe9af1301ef0ae342844a818f37c93963863":
        raise RuntimeError("Unexpected npm gitHead")
    print("Candidate npm package verified; gitHead:", metadata.get("gitHead"))
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        for kind, filename in (("js", "ffmpeg-core.js"), ("wasm", "ffmpeg-core.wasm")):
            path = "dist/umd/" + filename
            member = bundle.getmember("package/" + path)
            if not member.isfile() or member.size > 64 * 1024 * 1024:
                raise RuntimeError("Unexpected package asset")
            data = bundle.extractfile(member).read()
            url = "https://cdn.jsdelivr.net/npm/" + npm + "@" + version + "/" + path
            digest = "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()
            verify_assets([{"url": url, "integrity": digest}])
            print("CANDIDATE", kind, digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--hashes-only", action="store_true")
    modes.add_argument("--advisories-only", action="store_true")
    arguments = parser.parse_args()
    inventory = read_json("security/dependencies.json")
    core = read_json("file-tools/core-manifest.json")
    if not arguments.advisories_only:
        verify_assets([*core["assets"].values(), *inventory["cdn"]])
        verify_upgrade_candidate()
    if not arguments.hashes_only:
        print("Candidate advisory scan:")
        candidate = {**core, "version": "0.19.0", "ffmpeg": "9.1", "ffmpegCommit": "74e4393595cf2b5857f0da925c4e0dd74ea306e5"}
        candidate_failure = advisory_scan([], candidate)
        print("Candidate advisory matches:", candidate_failure)
    if not arguments.hashes_only and advisory_scan(inventory["packages"], core):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
