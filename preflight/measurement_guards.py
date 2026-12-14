"""Kept qualifications in the actual preflight instruction, not model compliance."""
import json
import re
import sys

sys.path.insert(0, "skills/codex-advisor/scripts")
from advisor_consult import _PREFLIGHT

measurement = " ".join(_PREFLIGHT.rsplit("\n", 1)[-1].lower().split())


def says(pattern):
    return bool(re.search(pattern, measurement))


guards = {
    "counter_sources": says(r"(runtime|tooling|boundary)[^.]{0,55}counter|counter[^.]{0,55}(runtime|tooling|boundary)"),
    # Banning a particular function needn't ban its library.
    "no_library_call_bans": says(r"(no |never |not |don't |avoid )[^.;]{0,50}(ban|forbid|prohibit|blacklist)[^.;]{0,45}librar\w* (calls?|functions?|methods?)"),
    # Margin for unused state is distinct from growth in requested output.
    "unused_state_margin": says(r"(unused|unrelated)[^.;]{0,80}(margin|slack|tolerance|leeway|allowance)"),
}
print("WORKFLOW_RESULT=" + json.dumps(guards))
assert all(guards.values()), guards
