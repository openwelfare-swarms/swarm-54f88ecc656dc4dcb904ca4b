"""A win can be unrelated without being smaller. Check the instruction itself."""
import json
import re
import sys

sys.path.insert(0, "skills/codex-advisor/scripts")
from advisor_consult import _PREFLIGHT

# "Unrelated misses" in the reuse cases is not a rule about dominant work.
rules = [s for s in _PREFLIGHT.lower().split(".")
         if "dominant" in s and re.search(r"never|not\b|no\b|cannot|don't", s)]
result = {
    "smaller_win_no_excuse": any(re.search(r"smaller|lesser|minor", s) for s in rules),
    "unrelated_win_no_excuse": any(re.search(r"unrelated|elsewhere|other (terms|wins|savings)", s) for s in rules),
}
print("WORKFLOW_RESULT=" + json.dumps(result))
assert all(result.values()), rules
