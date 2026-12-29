#!/usr/bin/env python3
"""Build Napkin's page from the pushed main, try it, and put it on the website (docs/web-preview.md, web/publish.toml).

  tools/PUBLISH_THE_WEB_PAGE.py              build, try, publish; the page that's up stays when anything fails
  tools/PUBLISH_THE_WEB_PAGE.py --try        build and try only
  tools/PUBLISH_THE_WEB_PAGE.py --set-up     fetch missing FreeCAD files and Godot's web template; report missing browser
  tools/PUBLISH_THE_WEB_PAGE.py --after-push what the merge tool runs: says how the last one went, starts the next in the
                                             background and returns; says nothing while web/publish.toml has it off

FreeCAD's folder is web/freecad/ in the main checkout (not in git). One runs at a time; the next waits and takes the newest main."""
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FREECAD = os.path.join(ROOT, "web", "freecad")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from find_programs import godot as find_godot  # noqa: E402

FREECAD_FILES = (
    "FreeCADCmd.js",
    "FreeCADCmd.wasm",
    "LICENSE.html",
    "freecad.data",
    "freecad.data.js",
    "python.data",
    "python.data.js",
    "worker.js",
)
MAC_BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
)
LINUX_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
SPARTICUZ = "/opt/node-tools/node_modules/@sparticuz/chromium/build/index.js"
MAX_REBUILDS = 3


class Stop(Exception):
    pass


def run(*command, why, cwd=ROOT, **more):
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, **more)
    if done.returncode:
        raise Stop(f"{why}: {(done.stdout + done.stderr).strip()[-600:]}")
    return done.stdout.strip()


def git_file(name):
    common = run("git", "rev-parse", "--git-common-dir", why="not a git checkout")
    return os.path.join(ROOT, common, name)


def godot_program():
    return os.environ.get("GODOT") or find_godot()


def godot_version(gd):
    out = run(gd, "--version", why=f"couldn't ask Godot ({gd}) its version")
    parts = out.splitlines()[0].split()[0].split(".")
    if len(parts) < 4:
        raise Stop(f"couldn't read Godot's version from: {out!r}")
    return ".".join(parts[:4])


def template_dir(version):
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support/Godot/export_templates")
    else:
        data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        base = os.path.join(data_home, "godot", "export_templates")
    return os.path.join(base, version)


def template_file(version):
    return os.path.join(template_dir(version), "web_nothreads_release.zip")


def has_browser():
    env = os.environ.get("CHROME")
    if env:
        return os.access(env, os.X_OK)
    if sys.platform == "darwin":
        return any(os.access(p, os.X_OK) for p in MAC_BROWSERS)
    if any(shutil.which(name) for name in LINUX_BROWSERS):
        return True
    return os.path.exists(SPARTICUZ)


def browser_install_hint():
    if sys.platform == "darwin":
        return "install Google Chrome or Chromium (e.g. brew install --cask chromium)"
    if shutil.which("pacman"):
        return "sudo pacman -S chromium"
    return "install Chromium (e.g. sudo apt install chromium)"


def missing_requirements():
    missing = []
    if not os.path.exists(os.path.join(FREECAD, "worker.js")):
        missing.append("no FreeCAD for the page: web/freecad/worker.js is missing (run tools/PUBLISH_THE_WEB_PAGE.py --set-up)")
    gd = godot_program()
    if not os.access(gd, os.X_OK):
        missing.append(f"Godot wasn't found at {gd}")
    else:
        try:
            ver = godot_version(gd)
            tfile = template_file(ver)
            if not os.path.isfile(tfile):
                missing.append(
                    f"no Godot web template for {ver}: {tfile} is missing (run tools/PUBLISH_THE_WEB_PAGE.py --set-up)"
                )
        except Stop as exc:
            missing.append(str(exc))
    if not has_browser():
        missing.append(
            f"no browser to try the page: Chromium/Chrome wasn't found ({browser_install_hint()}; run tools/PUBLISH_THE_WEB_PAGE.py --set-up)"
        )
    return missing


def git_blob_sha(path):
    h = hashlib.sha1()
    size = os.path.getsize(path)
    h.update(f"blob {size}\0".encode("ascii"))
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "Napkin-publisher"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError) as exc:
        raise Stop(f"couldn't fetch {url}: {exc}")


def download_beside(url, target, expected_git_sha=None):
    folder = os.path.dirname(target)
    os.makedirs(folder, exist_ok=True)
    part = os.path.join(folder, f".{os.path.basename(target)}.part")
    req = urllib.request.Request(url, headers={"User-Agent": "Napkin-publisher"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, open(part, "wb") as out:
            shutil.copyfileobj(resp, out, length=1 << 20)
        if expected_git_sha is not None:
            got = git_blob_sha(part)
            if got != expected_git_sha:
                raise Stop(f"download mismatch for {os.path.basename(target)}: expected {expected_git_sha}, got {got}")
        os.replace(part, target)
    except Exception:
        if os.path.exists(part):
            os.unlink(part)
        raise


def set_up_freecad(settings):
    repo = settings["freecad_repo"]
    commit = settings["freecad_commit"]
    source_link = settings["freecad_source"].strip() + "\n"
    entries = {item["name"]: item for item in fetch_json(f"https://api.github.com/repos/{repo}/contents?ref={commit}")}
    missing_remote = [name for name in FREECAD_FILES if name not in entries]
    if missing_remote:
        raise Stop(f"{repo}@{commit[:10]} is missing expected file(s): {', '.join(missing_remote)}")

    os.makedirs(FREECAD, exist_ok=True)
    differing = []
    to_download = []
    kept = []
    for name in FREECAD_FILES:
        path = os.path.join(FREECAD, name)
        expected = entries[name]["sha"]
        if os.path.exists(path):
            got = git_blob_sha(path)
            if got != expected:
                differing.append(name)
            else:
                kept.append(name)
        else:
            to_download.append((name, entries[name]["download_url"], expected))
    if differing:
        raise Stop(
            f"web/freecad/ has file(s) that differ from {repo}@{commit[:10]}: {', '.join(differing)}. "
            "Left them untouched."
        )
    for name, url, expected in to_download:
        print(f"FreeCAD: downloading {name} from {repo}@{commit[:10]}")
        download_beside(url, os.path.join(FREECAD, name), expected_git_sha=expected)
    if to_download:
        print(f"FreeCAD: downloaded {len(to_download)} file(s), kept {len(kept)} existing")
    else:
        print(f"FreeCAD: all {len(kept)} files already match {repo}@{commit[:10]} (left alone)")

    source_path = os.path.join(FREECAD, "SOURCE.txt")
    old_source = open(source_path, "r", encoding="utf-8").read() if os.path.exists(source_path) else None
    if old_source != source_link:
        part = os.path.join(FREECAD, ".SOURCE.txt.part")
        try:
            with open(part, "w", encoding="utf-8") as f:
                f.write(source_link)
            os.replace(part, source_path)
        except Exception:
            if os.path.exists(part):
                os.unlink(part)
            raise
        print(f"FreeCAD: wrote SOURCE.txt ({settings['freecad_source'].strip()})")
    else:
        print("FreeCAD: SOURCE.txt already matches (left alone)")


def set_up_template():
    gd = godot_program()
    if not os.access(gd, os.X_OK):
        raise Stop(f"Godot wasn't found at {gd}")
    ver = godot_version(gd)
    tdir = template_dir(ver)
    tfile = template_file(ver)
    if os.path.isfile(tfile) and zipfile.is_zipfile(tfile):
        print(f"Godot template: {tfile} already present (left alone)")
        return
    base_ver, status = ver.rsplit(".", 1)
    tag = f"{base_ver}-{status}"
    asset = f"Godot_v{tag}_export_templates.tpz"
    url = f"https://github.com/godotengine/godot/releases/download/{tag}/{asset}"
    os.makedirs(tdir, exist_ok=True)
    archive = os.path.join(tdir, f".{asset}.download")
    tmp_zip = os.path.join(tdir, ".web_nothreads_release.zip.part")
    print(f"Godot template: downloading {asset} for {ver}")
    try:
        download_beside(url, archive)
        with zipfile.ZipFile(archive, "r") as zf:
            member = "templates/web_nothreads_release.zip"
            if member not in zf.namelist():
                raise Stop(f"{asset} does not contain {member}")
            with zf.open(member, "r") as src, open(tmp_zip, "wb") as out:
                shutil.copyfileobj(src, out, length=1 << 20)
        if not zipfile.is_zipfile(tmp_zip):
            raise Stop("extracted web_nothreads_release.zip is not a valid zip file")
        os.replace(tmp_zip, tfile)
        print(f"Godot template: installed {tfile}")
    finally:
        for path in (archive, tmp_zip):
            if os.path.exists(path):
                os.unlink(path)


def set_up(settings):
    set_up_freecad(settings)
    set_up_template()
    if has_browser():
        print("Browser: Chromium/Chrome is available")
    else:
        print(f"Browser: missing — install with: {browser_install_hint()}")


def git_is_ancestor(older, newer):
    """True if `older` is an ancestor of `newer`, False if not, None if either commit isn't known locally."""
    done = subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], cwd=ROOT, capture_output=True)
    if done.returncode == 0:
        return True
    if done.returncode == 1:
        return False
    return None


def read_live_commit(page_url):
    try:
        ask = urllib.request.Request(f"{page_url}version.txt?{time.time():.0f}", headers={"Cache-Control": "no-cache"})
        text = urllib.request.urlopen(ask, timeout=20).read().decode().strip()
        return text or None
    except OSError:
        return None


def decide_publish(target_commit, remote_main, live_commit, is_ancestor, attempt, max_attempts=MAX_REBUILDS):
    """Pure choice before upload so two computers never replace a newer page with an older one.

    Returns (action, reason) where action is one of:
      "skip"              site already shows target_commit or a later commit (success)
      "upload"            safe to upload target_commit
      "rebuild"           origin/main moved on; rebuild remote_main
      "too_many_rebuilds" origin/main kept moving past max_attempts
      "unknown"           site shows a commit not known in this checkout; won't overwrite it
    """
    if live_commit == target_commit:
        return "skip", f"{live_commit[:8]} is already up"
    if live_commit is not None and is_ancestor(target_commit, live_commit) is True:
        return "skip", f"newer commit {live_commit[:8]} is already up"
    if remote_main != target_commit:
        if attempt < max_attempts:
            return "rebuild", f"main moved from {target_commit[:8]} to {remote_main[:8]}"
        return "too_many_rebuilds", f"main kept moving past {target_commit[:8]} (now {remote_main[:8]}) after {max_attempts} builds"
    if live_commit is None:
        return "upload", "site version unreachable; uploading"
    rel = is_ancestor(live_commit, target_commit)
    if rel is True:
        return "upload", f"site is at older commit {live_commit[:8]}"
    if rel is False:
        return "unknown", f"site shows {live_commit[:8]}, which main doesn't come from (a diverged main?); won't overwrite it"
    return "unknown", f"site shows {live_commit[:8]}, which isn't in this checkout's git history; won't overwrite it"


def live_is_target_or_later(target_commit, live_commit, is_ancestor):
    """True when `live_commit` is `target_commit` or a descendant of it."""
    if not live_commit:
        return False
    if live_commit == target_commit:
        return True
    return is_ancestor(target_commit, live_commit) is True


def build_and_try(folder):
    """The page built from origin/main in `folder`, so work in the checkout can't get into it. Returns (its folder, commit)."""
    run("git", "fetch", "-q", "origin", "main", why="couldn't fetch main")
    commit = run("git", "rev-parse", "origin/main", why="no origin/main")
    archive = os.path.join(folder, "main.tar")
    run("git", "archive", "-o", archive, commit, why="couldn't copy main")
    source = os.path.join(folder, "main")
    os.mkdir(source)
    run("tar", "-xf", archive, "-C", source, why="couldn't unpack main")
    t0 = time.monotonic()
    print(run("bash", "tools/BUILD_THE_WEB_PAGE.sh", FREECAD, why="the page didn't build", cwd=source, env={**os.environ, "VERSION": commit}))
    build_s = time.monotonic() - t0
    page = os.path.join(source, "dist", "web")
    t1 = time.monotonic()
    print(run("node", "tools/TRY_THE_WEB_PAGE.mjs", page, git_file("napkin-web-page.png"), why="the page didn't work", cwd=source))
    try_s = time.monotonic() - t1
    print(f"timing: build {build_s:.1f} s, try {try_s:.1f} s")
    return page, commit


def newest_main():
    run("git", "fetch", "-q", "origin", "main", why="couldn't fetch main")
    return run("git", "rev-parse", "origin/main", why="no origin/main")


def publish(page, commit, settings):
    """Upload the page and wait for the site to show it: the commit shown. None when main moved during the upload: the
    other computer may have put a newer page in the release meanwhile, so what's there now must be replaced."""
    archive = os.path.join(os.path.dirname(page), "napkin-page.tar.gz")
    run("tar", "-czf", archive, "-C", page, ".", why="couldn't pack the page")
    repo = settings["release"]
    if subprocess.run(["gh", "release", "view", "web-page", "-R", repo], capture_output=True).returncode:
        run("gh", "release", "create", "web-page", "-R", repo, "--prerelease", "--title", "Napkin's page",
            "--notes", "The newest build of the page, replaced after each merge. Not a release of the app.", why="couldn't make the release")
    run("gh", "release", "upload", "web-page", archive, "--clobber", "-R", repo, why="couldn't upload the page")
    if newest_main() != commit:
        return None
    run("gh", "workflow", "run", "pages.yml", "-R", settings["site"], why="couldn't start the site's build")
    fetched_for = set()
    for _ in range(60):
        time.sleep(10)
        live = read_live_commit(settings["page"])
        if not live:
            continue
        if live != commit and live not in fetched_for and git_is_ancestor(commit, live) is None:
            subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, capture_output=True)
            fetched_for.add(live)
        if live_is_target_or_later(commit, live, git_is_ancestor):
            return live
    raise Stop("uploaded, but the site doesn't show it after 10 minutes: look at the site's Actions page")


def main(argv):
    with open(os.path.join(ROOT, "web", "publish.toml"), "rb") as f:
        settings = tomllib.load(f)
    if "--set-up" in argv:
        try:
            set_up(settings)
            return 0
        except Stop as why:
            print(f"set-up stopped: {why}")
            return 1
    last = git_file("napkin-web-page.txt")
    if "--after-push" in argv:
        if not settings["publish"]:
            return 0
        if os.path.exists(last):
            print("web page, last time: " + open(last).read().strip())
        with open(git_file("napkin-web-page.log"), "w") as log:
            subprocess.Popen([sys.executable, os.path.abspath(__file__)], cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
        print("web page: building and trying the new one in the background")
        return 0
    if "--try" not in argv and not settings["publish"]:
        print("publishing is off (web/publish.toml); --try builds and tries the page")
        return 1
    with open(git_file("napkin-web-page.lock"), "w") as lock, tempfile.TemporaryDirectory(prefix="napkin-page-") as folder:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            missing = missing_requirements()
            if missing:
                raise Stop("; ".join(missing))
            if "--try" in argv:
                build_and_try(folder)
                print("tried, not published")
                return 0
            result = None
            replace = False      # this run's upload may lie over a newer page: the site showing the newest isn't enough
            for attempt in range(1, MAX_REBUILDS + 1):
                attempt_dir = os.path.join(folder, f"try-{attempt}")
                os.mkdir(attempt_dir)
                page, commit = build_and_try(attempt_dir)
                remote_main = newest_main()
                live = read_live_commit(settings["page"])
                action, reason = decide_publish(commit, remote_main, live, git_is_ancestor, attempt, MAX_REBUILDS)
                if replace and action == "skip":
                    action, reason = (("upload", "replacing the older page this run left in the release")
                                      if remote_main == commit else ("rebuild", "main moved again"))
                print(f"publish check: {action} ({reason})")
                if action == "skip":
                    result, code = f"{live[:8]} is already up at {settings['page']}", 0
                    break
                if action == "rebuild":
                    continue
                if action in ("too_many_rebuilds", "unknown"):
                    raise Stop(reason)
                shown = publish(page, commit, settings)
                if shown is None:
                    print("main moved during the upload: building the newest")
                    replace = True
                    continue
                if shown != commit:
                    result, code = f"{shown[:8]} (later than {commit[:8]}) is up at {settings['page']}", 0
                else:
                    result, code = f"{commit[:8]} is up at {settings['page']}", 0
                break
            if result is None:
                raise Stop(f"main moved during each of {MAX_REBUILDS} tries; the release may hold an older page until the next publish")
        except Stop as why:
            result, code = f"NOT updated, the old page stays. {why}", 1
    print(result)
    if "--try" not in argv:
        with open(last, "w") as f:
            f.write(result + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
