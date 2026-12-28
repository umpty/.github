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

raise SystemExit(failed)
