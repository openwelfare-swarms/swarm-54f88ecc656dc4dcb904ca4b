"""Check the actual checkpoint instructions, not a model's response to them."""
import json
import re
import sys
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, "skills/codex-advisor/scripts")
import advisor_consult as advisor

header = advisor._PREFLIGHT
*prefix, measurement = header.split("\n", 3)
words = " ".join(measurement.lower().split())


def missing(*patterns):
    return [p for p in patterns if not re.search(p, words)]


if sys.argv[1] == "change":
    gaps = missing(
        r"(requested|changed).{0,90}(path|operation)|(path|operation).{0,90}(requested|changed)",
        r"(preserv|kept|affected unchanged).{0,120}(scale|real.size)|(scale|real.size).{0,120}(preserv|kept|affected unchanged)",
        r"only.{0,65}(pay|paid)|actually (pay|incur)", r"build",
        r"first[- /](use|call|run|invocation)|cold", r"(never|not|no |don.t).{0,45}warm",
        r"small[- ]edit", r"refresh|incremental", r"rebuild",
        r"(actual|only|if|when|paid).{0,45}(reuse|repeat|hot)|(reuse|repeat|hot).{0,45}(only|if|when|paid)",
        r"sparse", r"unrelated.{0,30}miss|miss.{0,30}unrelated", r"persist|on.disk", r"bytes",
        r"fixed.{0,25}output|output.{0,25}(fixed|constant|unchanged)",
        r"separate\w*.{0,75}(input|output)|(input|output).{0,75}separate",
        r"required growth|legitimate|necessary growth|allow.{0,35}growth|admit.{0,35}growth",
        r"(no |never|not ).{0,25}(universal|global|blanket|one.size|fixed (factor|ratio|multiplier))",
        r"independent|per[- ]phase|each phase", r"hard (budget|limit|cap|ceiling|bound)",
        r"charge|attribute shifted|account for shifted", r"pre[- ]?comput", r"startup", r"import",
        r"offset|subsid|compensat|trade.off|netting|cancel",
        r"(same|identical).{0,16}unit|unit.{0,20}both", r"before (any )?assert",
    )
    assert not gaps, gaps

elif sys.argv[1] == "kept":
    gaps = missing(
        r"profile once", r"verify once", r"baseline", r"never.{0,12}target|not.{0,12}target",
        r"production|real caller", r"entry", r"args|arguments", r"state", r"fresh[- ]process",
        r"dominant", r"cause|attribut", r"real[- ]size|real scales", r"two|2 scales", r"unused|unrelated",
        r"exact", r"counter", r"profiler|ops|calls", r"alloc", r"read", r"(no |never|not ).{0,20}private",
        r"(no |never|not ).{0,40}librar|librar.{0,12}ban",
        r"setup", r"distinct", r"no input[- ]keyed cache", r"freshness", r"constant[- ]cost|o\(1\)",
        r"repeated|reread|re-read", r"rescan|extra pass", r"per[- ]item|intermediate",
        r"floor:", r"total", r"scal", r"below", r"waste", r"minimum|minimal|required work",
        r"workflow_cost=<count>", r"design", r"counts",
    )
    result = {"before_measurement": prefix, "folder": advisor._FOLDER, "dispute": advisor._DISPUTE,
              "final": advisor._FINAL_BASE, "lost_rules": gaps,
              "special_cases": re.findall(r"forge|gitnexus|sqlite|issue \d+|\d+(?:\.\d+)?[x×]", words)}
    print("WORKFLOW_RESULT=" + json.dumps(result))
    assert not gaps and not result["special_cases"] and advisor._FOLDER in header

elif sys.argv[1] == "floor":
    # Real evidence files at recorded prompt scale. On resume only the edited
    # channel is new. Vary that input and the already held evidence independently.
    files = ["docs/agents/advisor-role.md", "skills/code-quality/SKILL.md"]
    costs = []
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "preflight.held"
        for held, active in product(files, repeat=2):
            log = []
            channels = [{"description": name, "name": name, "contentPath": file}
                        for name, file in (("intent", held), ("contract", active))]
            evidence = advisor._channels_text({"channels": channels}, log.append)
            prompt = f"=== {header}\n" + evidence
            first, state = advisor._held_sections(prompt, path, "create", log.append)
            path.write_text(json.dumps(state))
            edited = prompt + "contract> Local only.\n"
            resume, _ = advisor._held_sections(edited, path, "resume", log.append)
            # Net transport beyond caller evidence/framing; resume has one fixed notice.
            sent = len(first.encode()) - len(evidence.encode()) - len("=== \n")
            change = edited[edited.index("--- contract ---"):]
            resent = len(resume.encode()) - len(change.encode())
            costs.append((sent, resent, path.stat().st_size))
            print("total bytes create/resume:", len(first.encode()), len(resume.encode()))
    print("WORKFLOW_COST=" + str(max(cold for cold, _, _ in costs)))
    print("imported string bytes:", sys.getsizeof(header), "header, resume overhead, held bytes:", costs)
    # One 3 KiB instruction, including the unchanged protocol. Allow a two-byte
    # Python representation; the three section digests and notice need no growth.
    assert sys.getsizeof(header) <= 2 * 3072 + 80
    assert all(cold == len(header.encode()) <= 3072 and extra == 64 and stored <= 288
               for cold, extra, stored in costs)
