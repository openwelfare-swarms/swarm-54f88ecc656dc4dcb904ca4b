"""Compare a Swarm 3 checkout to upstream codex-skills. Linux, Python 3.12+, Git, bubblewrap with overlay support.
Run from a writable scratch directory outside the checkouts, with no credentials.
timeout 30s python3 -I /path/to/swarm-head/verify.py /path/to/swarm-revision /path/to/codex-skills
Use the same script and upstream clone for both swarm revisions. The initial README-only
tree selects the pinned upstream base. The proposed tree applies the versioned patch.
This tests the verification runner. It does not grade an autonomous model or resolver.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

UPSTREAM = "50d4c5a10918fbb7a6ca94fb0d58b4391f4a42ff"
BEFORE = "3c6a54567c453a1f02c6b8fb5fdcf76624d70f33"
BASE_TREE = "f661c3785130c893bb6f29c56cd35344bb9a5b1d"
REVIEWED_TREE = "9cd342d141957bc94e85d4457466d0c690d13c74"
PATHS = ["README.md", "hooks/lib/workflow_state.py", "hooks/lib/command_runner.py"]
PROBE = r'''from pathlib import Path
import hashlib, json, sys, os, time, runpy
name = sys.argv[1]
trace = Path(os.environ["CHECK_TRACE"])
with (trace / "starts").open("a") as fp:
    print(name, file=fp)
if name == "advisor":
    args = runpy.run_path("skills/codex-advisor/scripts/advisor_consult.py")["_parse_cli"]
    default = args(["--phase", "preflight-advice"])[0].codex_model
    if default == "gpt-6.3-astra" and (trace / "stop").exists():
        (trace / "ready").touch()
        time.sleep(12)
    assert default == "gpt-6.3-astra", default
else:
    print("WORKFLOW_RESULT=" + json.dumps({name: hashlib.sha256(Path(name).read_bytes()).hexdigest()}))
'''

def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])

def worker(home):
    sys.path.insert(0, str(home / "engine"))
    from hooks.lib.case_runner import judge
    from hooks.lib.repo_identity import resolve_repo_identity
    from hooks.lib.state_store import comparison_scope
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    repo = home / "subject"
    prior = home / "rows"
    try:
        with comparison_scope():
            doc = judge(resolve_repo_identity(repo), git(repo, "rev-parse", BEFORE + "^{tree}").decode().strip(),
                        BASE_TREE, json.loads(prior.read_bytes()) if prior.exists() else (), cache=home / "cache")
    except KeyboardInterrupt:
        sys.exit(130)
    assert doc["green"] and not doc["errors"], str(doc["rows"])[:900]
    assert [r["verdict"] for r in doc["rows"]] == ["pass"] * 4
    for row, name in zip(doc["rows"], PATHS):
        assert row["kind"] == "kept"
        for ref, arm in zip((BEFORE, UPSTREAM), row["arms"], strict=True):
            expected = hashlib.sha256(git(repo, "show", ref + ":" + name)).hexdigest()
            assert arm["result"] == {name: expected}
    assert [a["exitCode"] for a in doc["rows"][-1]["arms"]] == [1, 0]
    prior.write_text(json.dumps(doc["rows"]))

def compare(revision, source):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder, tempfile.TemporaryDirectory(dir="/dev/shm") as shared:
        home, trace = Path(folder), Path(shared)
        engine, repo = home / "engine", home / "subject"
        for target in (engine, repo):
            git(source, "clone", "-q", "--shared", "--no-checkout", str(source), str(target))
            git(target, "checkout", "-q", "--detach", UPSTREAM)
        patch = revision / "candidate.patch"
        if patch.is_file():
            git(engine, "apply", "--index", str(patch))
        tree = git(engine, "write-tree").decode().strip()
        assert tree == (REVIEWED_TREE if patch.is_file() else BASE_TREE), tree
        probes = repo / ".workflow-probes"
        probes.mkdir()
        (probes / ".gitignore").write_text("*\n")
        (probes / "check.py").write_text(PROBE)
        cmd = "python3 -B .workflow-probes/check.py "
        (probes / "manifest").write_text("".join("kept: " + cmd + n + "\n" for n in PATHS) + "change: " + cmd + "advisor\n")
        env = dict(PATH=os.environ["PATH"], HOME=str(home), CODEX_HOME=str(home / "codex"),
                   CODEX_WORKFLOW_STATE_ROOT=str(home / "state"), CHECK_TRACE=shared, LANG="C.UTF-8")
        argv = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker", str(home)]
        starts = trace / "starts"
        (trace / "stop").touch()
        with subprocess.Popen(argv, env=env) as child:
            while not (trace / "ready").exists():
                if child.poll() is not None:
                    raise RuntimeError("the last arm did not start")
                try:
                    child.wait(timeout=0.02)
                except subprocess.TimeoutExpired:
                    continue
            child.send_signal(signal.SIGINT)
            assert child.wait(timeout=6) == 130
        assert len(starts.read_text().splitlines()) == 8 and not (home / "rows").exists()
        (trace / "stop").unlink()
        counts = []
        for edit in (False, False, True):
            if edit:
                with (probes / "check.py").open("a") as f:
                    f.write("\nassert Path('README.md').is_file()\n")
            starts.write_text("")
            subprocess.run(argv, env=env, check=True, timeout=9)
            counts.append(len(starts.read_text().splitlines()))
        print("tree", tree)
        print("4 verdicts, 8 outcomes preserved; starts on recovery, unchanged, edited:", counts)
        assert counts == ([1, 0, 8] if patch.is_file() else [8, 0, 8])

if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]))
    else:
        compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
