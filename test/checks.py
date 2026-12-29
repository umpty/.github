import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = (ROOT / ".github/workflows/repo.yml").read_text(encoding="utf-8")
DIGEST = "@sha256:" + "a" * 64
BASE = f"FROM base{DIGEST}\n"
failed = 0


def step(name):
    found = re.search(
        rf"      - name: {name}\n(?:        if:[^\n]*\n)?        run: \|\n(.*?)(?=\n      - |\n        [a-z]|\Z)", WORKFLOW, re.S
    )
    return "\n".join(line[10:] for line in found[1].split("\n"))


def run(script, directory):
    result = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", script], cwd=directory, capture_output=True, text=True, check=False
    )
    return result.returncode == 0, result.stdout + result.stderr


def expect(name, script, files, accepted, says=""):
    global failed
    with tempfile.TemporaryDirectory() as directory:
        for path, content in files.items():
            target = Path(directory, path)
            os.makedirs(target.parent, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        passed, output = run(script, directory)
    if passed != accepted or says not in output:
        failed += 1
        print(f"FAIL {name}\n{output}")
    else:
        print(f"ok {name}")


layout = step("layout")
image = "status=0\n" + layout[layout.index("if [ -f Dockerfile") : layout.index("for target in")] + "\nexit $status"
END = "USER app\n"
GOOD = {
    "a pinned image": BASE + END,
    "a stage": f"FROM base{DIGEST} AS build\nFROM build\nUSER 1000:1000\n",
    "the user of an earlier stage": f"FROM base{DIGEST} AS build\nUSER app\nFROM build\n",
    "a platform": f"FROM --platform=$BUILDPLATFORM base{DIGEST} AS build\nFROM scratch\nUSER 65532\n",
    "a copy from a stage": f"FROM base{DIGEST} AS Build\nFROM scratch\nCOPY --from=build /a /b\nCOPY --from=0 /a /b\nUSER 1\n",
    "a copy from a pinned image": BASE + f"COPY --chown=1 --from=nginx{DIGEST} /a /b\n" + END,
    "a mount from a stage": f"FROM base{DIGEST} AS build\n{BASE}RUN --mount=type=bind,from=build,target=/n --mount=type=cache,target=/c x\n{END}",
    "a mount from a pinned image": BASE + f"RUN --mount=type=bind,from=nginx{DIGEST},target=/n x\n" + END,
    "a heredoc with words of Docker": BASE + "RUN python3 <<'EOF'\nfrom pathlib import Path\nuser root\nEOF\n" + END,
    "two heredocs": BASE + "COPY <<A <<B /x/\nFROM x\nA\nUSER root\nB\n" + END,
    "a heredoc with tabs": BASE + 'RUN cat <<-"END"\n\tuser root\n\tEND\n' + END,
    "a comment with a heredoc": BASE + "# written with <<EOF\n" + END,
    "a here string": BASE + "RUN cat <<<hello\nRUN echo $((1<<x))\n" + END,
    "a query over two lines": BASE + "RUN sql select a \\\n  from table\n" + END,
    "a comment inside an instruction": BASE + "RUN a \\\n# from x\n\n  b\n" + END,
    "a pinned syntax": f"# syntax=docker/dockerfile:1{DIGEST}\n" + BASE + END,
    "line ends of Windows": (BASE + "RUN a \\\n b\n" + END).replace("\n", "\r\n"),
    "a quoted user": BASE + 'USER "app"\n',
}
BAD = {
    "an image without a digest": "FROM ubuntu\n" + END,
    "lower case": "from alpine:3.22\n" + END,
    "a variable as image": "ARG X=ubuntu\nFROM $X\n" + END,
    "no user": BASE,
    "no user in the last stage": f"FROM base{DIGEST} AS build\nUSER app\nFROM scratch\nCOPY a b\n",
    "root": BASE + "USER  root\n",
    "root by number": BASE + "USER 0:0\n",
    "root by another number": BASE + "USER 00\n",
    "root with a sign": BASE + "USER +0\n",
    "root in quotes": BASE + 'USER "root"\n',
    "root on the next line": BASE + "USER app\nUSER \\\nroot\n",
    "root in a variable": BASE + "ARG who=root\nUSER $who\n",
    "root after an escaped space": BASE + "USER app\nRUN echo a\\ <<EOF\nUSER root\n",
    "root after a quoted heredoc": BASE + "USER app\nRUN echo ' <<EOF'\nUSER root\n",
    "root after a comment with a heredoc": BASE + "USER app\n# see <<EOF\nUSER root\n",
    "root after another instruction with a heredoc": BASE + "USER app\nLABEL a=b <<EOF\nUSER root\n",
    "root after two backslashes": BASE + "USER app\nRUN echo a\\\\\nUSER root\n",
    "root in a word over two lines": BASE + "USER app\nUS\\\nER root\n",
    "root in capitals": BASE + "USER app\nuSeR root\n",
    "a user inside another instruction": BASE + "RUN a \\\nuser app\n",
    "a user in a heredoc": BASE + "RUN <<EOF\nuser app\nEOF\n",
    "a copy from an image": BASE + "COPY --from=nginx:latest /a /b\n" + END,
    "a copy over two lines": BASE + "COPY \\\n--from=nginx:latest /a /b\n" + END,
    "a copy with quotes": BASE + 'COPY --from="nginx:latest" /a /b\n' + END,
    "a copy when it is built on": BASE + "ONBUILD COPY --from=nginx:latest /a /b\n" + END,
    "a mount from an image": BASE + "RUN --mount=type=bind,from=nginx:latest,target=/n x\n" + END,
    "a mount in quotes": BASE + 'RUN --mount="from=nginx:latest,target=/n" x\n' + END,
    "a mount after another one": BASE + "RUN --network=none --mount=type=cache,target=/c --mount=from=nginx,target=/n x\n" + END,
    "a syntax without a digest": "# syntax=docker/dockerfile:1\n" + BASE + END,
    "another escape": "# escape=`\n" + BASE + END,
    "another language": "// syntax=evil\n" + BASE + END,
    "an image named like a number": BASE + "FROM 0\n" + END,
}
for name, content in GOOD.items():
    expect(f"accepts {name}", image, {"Dockerfile": content}, True)
for name, content in BAD.items():
    expect(f"refuses {name}", image, {"Dockerfile": content}, False)

BRIEF = "# Brief\n\n| Field | Value |\n|---|---|\n| Size | tool |\n| Blueprint | cli |\n| Stack | rust |\n| Owner | a |\n\n## Problem\n\nIt is slow.\n"
ROADMAP = "# Roadmap\n\n## 0.1\n\nStatus: done\n\nAdds:\n\n- a\n\nLeaves out: b\n\nDone when:\n\n- c\n"
tool = {"docs/brief.md": BRIEF, "README.md": "# a\n", ".github/logo.svg": "<svg/>"}
product = tool | {
    "docs/brief.md": BRIEF.replace("| tool |", "| product |"),
    "docs/architecture.md": "# Architecture\n\nx\n",
    "docs/roadmap.md": ROADMAP,
    "docs/decisions/0001-a.md": "x\n",
}
release = "gh() { echo 5; }\n" + step("release")
expect("releases a tool", release, tool, True)
expect("releases a product", release, product, True)
expect("wants the documents of a product", release, tool | {"docs/brief.md": product["docs/brief.md"]}, False)
expect("wants a filled roadmap", release, product | {"docs/roadmap.md": ROADMAP.replace("- a\n", "")}, False)
expect("wants a README that is up to date", release, tool | {"README.md": "# a\n\nNot released yet.\n"}, False)
expect("wants a filled brief", release, tool | {"docs/brief.md": BRIEF.replace("| cli |", "| |")}, False)
expect("wants enough topics", "gh() { echo 4; }\n" + step("release"), tool, False, "4 topics")

text = "git init --quiet\ngit add --all\n" + step("text")
KEYS = {
    "the command key": "\u2318",
    "the option key": "\u2325",
    "the control key": "\u2303",
    "the return key": "\u23ce",
    "the delete key": "\u232b",
    "the escape key": "\u238b",
    "the symbol before the media buttons": "\u23e8",
    "a triangle between the media buttons": "\u23f4",
    "the symbol after the media buttons": "\u23fb",
    "an arrow": "\u2192",
    "a double hyphen": "--",
}
MARKS = {
    "an em dash": ("\u2014", "::em dash\n"),
    "a check mark": ("\u2713", "::check mark\n"),
    "an em dash and a check mark": ("\u2014 \u2713", "::check mark, em dash\n"),
    "a watch": ("\u231a", "::emoji or symbol\n"),
    "an hourglass": ("\u231b", "::emoji or symbol\n"),
    "a keyboard": ("\u2328", "::emoji or symbol\n"),
    "an eject button": ("\u23cf", "::emoji or symbol\n"),
    "a fast forward button": ("\u23e9", "::emoji or symbol\n"),
    "an alarm clock": ("\u23f0", "::emoji or symbol\n"),
    "an hourglass with sand": ("\u23f3", "::emoji or symbol\n"),
    "a pause button": ("\u23f8", "::emoji or symbol\n"),
    "a record button": ("\u23fa", "::emoji or symbol\n"),
    "a heavy check mark": ("\u2714", "::emoji or symbol\n"),
    "a star": ("\u2b50", "::emoji or symbol\n"),
    "a rocket": ("\U0001f680", "::emoji or symbol\n"),
}
for name, mark in KEYS.items():
    expect(f"accepts {name}", text, {"README.md": f"# a\n\nPress {mark}K.\n"}, True)
for name, (mark, message) in MARKS.items():
    expect(f"refuses {name}", text, {"README.md": f"# a\n\nDone {mark}\n"}, False, "file=README.md,line=3" + message)
expect("reads only Markdown", text, {"README.md": "# a\n", "a.txt": "\u2014\n"}, True)



def environment(name, event):
    """Fills in the variables of a step from an event, as GitHub does: what is not there is empty."""
    block = re.search(rf"      - name: {name}\n.*?\n        env:\n((?:          [^\n]*\n)+)", WORKFLOW, re.S)[1]
    lines = []
    for variable, path in re.findall(r"          (\w+): \$\{\{ github\.event\.([\w.]+) \}\}\n", block):
        value = event
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        lines.append(f"{variable}={shlex.quote(value or '')}\n")
    assert len(lines) == len(block.splitlines()), block
    return "".join(lines)


def pull(branch, source):
    return {"pull_request": {"head": {"ref": branch, "repo": source and {"full_name": source}}}}


OWN = "umpty/a"
EVENTS = {
    "an ordinary pull request": (pull("retry-timeout", OWN), True),
    "a pull request of a release": (pull("release-v0.1.0", OWN), True),
    "a branch in a directory": (pull("a/release", OWN), True),
    "a pull request of Dependabot": (pull("dependabot/cargo/minor-1a2b3c", OWN), True),
    "a fork": (pull("retry-timeout", "someone/a"), True),
    "the branch release of a fork": (pull("release", "someone/a"), True),
    "a fork that is gone": (pull("release", None), True),
    "a branch with a command in it": (pull("$(exit${IFS}1)", OWN), True),
    "a push": ({"ref": "refs/heads/main"}, True),
    "a schedule": ({"schedule": "17 5 * * 1"}, True),
    "a run by hand": ({"inputs": None}, True),
    "the own branch release": (pull("release", OWN), False),
}
for name, (event, accepted) in EVENTS.items():
    script = f"GITHUB_REPOSITORY={OWN}\n" + environment("branch", event) + step("branch")
    expect(f"{'accepts' if accepted else 'refuses'} {name}", script, {}, accepted, "" if accepted else "such as release-v0.1.0")

paths = step("paths")
ZERO = "0" * 40


def git(directory, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
        cwd=directory,
        check=True,
        capture_output=True,
    )


def put(directory, files, links):
    for path, content in files.items():
        target = Path(directory, path)
        os.makedirs(target.parent, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
    for path, destination in links.items():
        target = Path(directory, path)
        os.makedirs(target.parent, exist_ok=True)
        os.symlink(destination, target)


def expect_paths(name, files, accepted, says="", old=None, old_links=None, links=None, env="", pushed=True):
    global failed
    with tempfile.TemporaryDirectory() as directory:
        git(directory, "init", "--quiet", "--initial-branch", "main")
        if old is not None or old_links:
            put(directory, old or {}, old_links or {})
            git(directory, "add", "--all")
            git(directory, "commit", "--quiet", "--message", "old")
        if pushed:
            git(directory, "update-ref", "refs/remotes/origin/main", "HEAD") if (old is not None or old_links) else None
        put(directory, files, links or {})
        git(directory, "add", "--all")
        git(directory, "commit", "--quiet", "--allow-empty", "--message", "new")
        passed, output = run(env + paths, directory)
    if passed != accepted or says not in output:
        failed += 1
        print(f"FAIL {name}\n{output}")
    else:
        print(f"ok {name}")


def refuses(name, files=None, says="", **options):
    expect_paths("refuses " + name, files or {}, False, says, **options)


def accepts(name, files=None, **options):
    expect_paths("accepts " + name, files or {}, True, **options)


refuses("a link to an absolute path", links={"link": "/some/folder"}, says="file=link")
refuses("a link to a folder of a person", links={"node_modules": "/mac/work/project/node_modules"}, says="absolute")
refuses("a link out of the repository", links={"link": "../outside"}, says="outside the repository")
refuses("a deep link out of the repository", links={"a/b/link": "../../../x"}, says="outside the repository")
refuses("a link that goes out and in", links={"a/link": "../../repo/x"}, says="outside the repository")
refuses("a link to the home folder", links={"link": "~/work"}, says="absolute")
accepts("a link inside the repository", {"b/file": "x\n"}, links={"a/link": "../b/file"})
accepts("a link to a sibling", {"file": "x\n"}, links={"link": "file"})
accepts("a link that stays inside by a detour", {"b/file": "x\n"}, links={"a/c/link": "../../b/./file"})
accepts("a link to the folder itself", links={"a/link": "."})

refuses("a home path on a Mac", {"README.md": "# a\n\nSee /Users/" + "jdoe" + "/work/x\n"}, says="file=README.md,line=3")
refuses("a home path on Linux", {"src/a.txt": "x\n/home/" + "jdoe" + "/work\n"}, says="file=src/a.txt,line=2")
refuses("a home path in quotes", {"a.py": 'p = "/Users/' + 'jdoe' + '"\n'}, says="line=1")
refuses("a home path of a url", {"a.md": "file:///Users/" + "jdoe" + "/a\n"}, says="line=1")
refuses("a home path after an equals sign", {"a.sh": "HOME=/home/" + "jdoe" + "\n"}, says="line=1")
refuses("a home path with a capital", {"a.sh": "x /Users/" + "Jdoe" + "/\n"}, says="line=1")
refuses("a second path on a line", {"a.sh": "/home/you/a /home/" + "jdoe" + "/b\n"}, says="line=1")
refuses("a home path in a file without an end of line", {"a.sh": "x /home/" + "jdoe"}, says="line=1")
for example in "you user example runner me alice bob ann anna ada carl a x somebody someone nonroot linuxbrew web ops".split():
    accepts(f"the example name {example}", {"a.md": f"/Users/{example}/x\n/home/{example}/y\n"})
accepts("a name in another case", {"a.md": "/Users/Alice/x\n/home/RUNNER/y\n"})
accepts("a placeholder", {"a.md": "/Users/<name>/x /home/$USER/y /home/{user}/z /Users/$HOME\n"})
accepts("a path inside another path", {"a.md": "/srv/home/" + "jdoe" + "/x ${root}/home/" + "jdoe" + "/y $a/Users/" + "jdoe" + "\n"})
accepts("a relative path", {"a.md": "../home/" + "jdoe" + "/x ./Users/" + "jdoe" + "/y\n"})
accepts("a path that is only a folder name", {"a.md": "/home /Users/ /home/\n"})
accepts("a line that allows itself", {"a.md": "/home/" + "jdoe" + "/x pathguard:ignore\n"})
accepts("a file that is listed", {"a.md": "/home/" + "jdoe" + "/x\n", ".pathguardignore": "a.md\n"})
accepts("a folder that is listed", {"t/a.md": "/home/" + "jdoe" + "/x\n", ".pathguardignore": "t/\n"})
refuses("a file next to a listed file", {"b.md": "/home/" + "jdoe" + "/x\n", ".pathguardignore": "a.md\n"}, says="file=b.md")
accepts("a binary file", {"a.bin": b"\x00/home/" + b"jdoe" + b"/x\n"})

for name in (".coverage", ".coverage.host.123.456", "a/.coverage", "b/x.profraw", "x.profdata", "coverage/lcov.info", "a/coverage/b/c.txt"):
    refuses(f"coverage data {name}", {name: "x\n"}, says=f"file={name}")
refuses("a folder node_modules", {"node_modules/a/index.js": "x\n"}, says="file=node_modules/a/index.js")
refuses("a nested node_modules", {"web/node_modules/a.js": "x\n"}, says="node_modules")
refuses("a file node_modules", {"node_modules": "x\n"}, says="node_modules")
accepts("the configuration of coverage", {".coveragerc": "[run]\n", "coverage.md": "x\n", "src/coverage.rs": "x\n"})
accepts("a similar name", {"coverage_report/a.txt": "x\n", "my_node_modules/a": "x\n", "profraw": "x\n", "a.profraw.md": "x\n"})
accepts("a file that is listed as coverage", {".coverage": "x\n", ".pathguardignore": ".coverage\n"})
refuses("a name that tries to break the annotation", {"a\nb,c:d.profraw": "x\n"}, says="file=a?b%2Cc%3Ad.profraw")
refuses("a bad new file in a repository with old files", {"b/.coverage": "x\n"}, old={"a.txt": "x\n"}, says="file=b/.coverage")

OLD = {
    ".coverage": "x\n",
    "n/node_modules/a.js": "x\n",
    "a.md": "/home/" + "jdoe" + "/old\nline\n",
    "gone.md": "/Users/" + "jdoe" + "/x\n",
}
accepts("old findings that are not touched", {"README.md": "# a\n"}, old=OLD, old_links={"link": "/old"})
accepts("a change next to an old path", {"a.md": "/home/" + "jdoe" + "/old\nline\nnew\n"}, old=OLD)
accepts("the removal of an old finding", {"a.md": "x\n"}, old=OLD)
refuses("a new path next to an old path", {"a.md": "/home/" + "jdoe" + "/old\nline\nnew /home/" + "jdoe" + "/x\n"}, old=OLD, says="file=a.md,line=3")
refuses("a path that moved to a new file", {"b.md": "/home/" + "jdoe" + "/old\n"}, old=OLD, says="file=b.md,line=1")
accepts("a base that is not known", {"README.md": "# a\n"}, old=OLD, env="export PATHS_BASE=" + ZERO + "\n")
refuses("a repository that was never pushed", {".coverage": "x\n"}, pushed=False, says="file=.coverage")
refuses("everything on request", {"README.md": "# a\n"}, old=OLD, env="export PATHS_ALL=1\n", says="file=.coverage")
refuses("a base that is given", {"c.md": "/home/" + "jdoe" + "/x\n"}, old=OLD, env="export PATHS_BASE=$(git rev-parse HEAD~1)\n", says="file=c.md")
accepts("a base that is the last commit", {"c.md": "/home/" + "jdoe" + "/x\n"}, old=OLD, env="export PATHS_BASE=$(git rev-parse HEAD)\n")

raise SystemExit(failed)
