#!/usr/bin/env python3
"""Build Napkin's page from the pushed main, try it, and put it on the website (docs/web-preview.md, web/publish.toml).

  tools/PUBLISH_THE_WEB_PAGE.py              build, try, publish; the page that's up stays when anything fails
  tools/PUBLISH_THE_WEB_PAGE.py --try        build and try only
  tools/PUBLISH_THE_WEB_PAGE.py --after-push what the merge tool runs: says how the last one went, starts the next in the
                                             background and returns; says nothing while web/publish.toml has it off

FreeCAD's folder is web/freecad/ in the main checkout (not in git). One runs at a time; the next waits and takes the newest main."""
import fcntl
import os
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FREECAD = os.path.join(ROOT, "web", "freecad")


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


def build_and_try(folder):
    """The page built from origin/main in `folder`, so work in the checkout can't get into it. Returns (its folder, commit)."""
    run("git", "fetch", "-q", "origin", "main", why="couldn't fetch main")
    commit = run("git", "rev-parse", "origin/main", why="no origin/main")
    archive = os.path.join(folder, "main.tar")
    run("git", "archive", "-o", archive, commit, why="couldn't copy main")
    source = os.path.join(folder, "main")
    os.mkdir(source)
    run("tar", "-xf", archive, "-C", source, why="couldn't unpack main")
    if not os.path.exists(os.path.join(FREECAD, "worker.js")):
        raise Stop("no FreeCAD for the page: web/freecad/worker.js is missing")
    print(run("bash", "tools/BUILD_THE_WEB_PAGE.sh", FREECAD, why="the page didn't build", cwd=source, env={**os.environ, "VERSION": commit}))
    page = os.path.join(source, "dist", "web")
    print(run("node", "tools/TRY_THE_WEB_PAGE.mjs", page, git_file("napkin-web-page.png"), why="the page didn't work", cwd=source))
    return page, commit


def publish(page, commit, settings):
    archive = os.path.join(os.path.dirname(page), "napkin-page.tar.gz")
    run("tar", "-czf", archive, "-C", page, ".", why="couldn't pack the page")
    repo = settings["release"]
    if subprocess.run(["gh", "release", "view", "web-page", "-R", repo], capture_output=True).returncode:
        run("gh", "release", "create", "web-page", "-R", repo, "--prerelease", "--title", "Napkin's page",
            "--notes", "The newest build of the page, replaced after each merge. Not a release of the app.", why="couldn't make the release")
    run("gh", "release", "upload", "web-page", archive, "--clobber", "-R", repo, why="couldn't upload the page")
    run("gh", "workflow", "run", "pages.yml", "-R", settings["site"], why="couldn't start the site's build")
    for _ in range(60):
        time.sleep(10)
        try:
            ask = urllib.request.Request(f"{settings['page']}version.txt?{time.time():.0f}", headers={"Cache-Control": "no-cache"})
            if urllib.request.urlopen(ask, timeout=20).read().decode().strip() == commit:
                return
        except OSError:
            pass
    raise Stop("uploaded, but the site doesn't show it after 10 minutes: look at the site's Actions page")


def main(argv):
    with open(os.path.join(ROOT, "web", "publish.toml"), "rb") as f:
        settings = tomllib.load(f)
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
            page, commit = build_and_try(folder)
            if "--try" in argv:
                print("tried, not published")
                return 0
            publish(page, commit, settings)
            result, code = f"{commit[:8]} is up at {settings['page']}", 0
        except Stop as why:
            result, code = f"NOT updated, the old page stays. {why}", 1
    print(result)
    if "--try" not in argv:
        with open(last, "w") as f:
            f.write(result + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
