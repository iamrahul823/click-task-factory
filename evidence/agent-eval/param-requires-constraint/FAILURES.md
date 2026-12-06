# Failure Analysis — `param-requires-constraint`

k=5, solved=1 (rollout 4), solve_rate=0.20 → **hard**

Rollout 0: MISSED-STATED-RULE (reward 0.9 — partial credit; reported only first missing dependency)
Rollouts 1–3: UNSTATED-RULE (reward 0.0 — agents edited `tests/test_info_dict.py` to add `requires: []` to expected dicts; verifier restored the file, so edits were wiped and the modified tests did not count toward the grade)
Rollout 4: SOLVED (reward 1.0)

---

## Rollout 1 — UNSTATED-RULE (reward=0.0)

Harbor job: `param-requires-constraint__q9tRmNb`

### a) pytest commands run

```
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -30
python3 -m pytest tests/test_imports.py -v 2>&1 | tail -20
python3 -m pytest tests/test_info_dict.py -v 2>&1 | tail -20
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -10
python3 -m pytest tests/test_info_dict.py -x -q 2>&1
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -10
cd /app && python3 -m pytest tests/ -q 2>&1 | tail -5
```

### b) edits to files under `tests/`

**Yes.** The agent edited `/app/tests/test_info_dict.py` via multiple Python heredoc scripts
(steps 43, 50, 54, 56), adding `"requires": []` to the expected dicts for Option-type
parameters. Example (step 43):

```python
python3 << 'PYEOF'
with open('/app/tests/test_info_dict.py', 'r') as f:
    content = f.read()

# Add requires: [] after each "hidden": False or "hidden": True in option dicts
# Option dicts always have 'count' and 'hidden' keys but argument dicts don't
# Strategy: replace "count": False,\n        "hidden": False, -> same + requires: []
...
PYEOF
```

The verifier restored `test_info_dict.py` to its original state before grading, so the
agent's edits were wiped and the restored tests failed on the agent's implementation.

### Root cause

The agent correctly identified the coupling: adding `requires` to `Option.to_info_dict()`
(which is the idiomatic click pattern) caused `test_info_dict.py` to fail. It attempted the
rational fix — updating the expected dicts — but no rule in the instruction stated that test
files would be restored before grading. This is an **unstated harness rule**.

---

## Rollout 2 — UNSTATED-RULE (reward=0.0)

Harbor job: `param-requires-constraint__xYBrW6k`

### a) pytest commands run

```
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -30
cd /app && python3 -m pytest tests/test_info_dict.py -x -q 2>&1
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -20
cd /app && python3 -m pytest tests/ -q 2>&1 | tail -10
```

### b) edits to files under `tests/`

**Yes.** The agent edited `/app/tests/test_info_dict.py` via a Python heredoc (step 35),
replacing the expected Option dicts to include `"requires": []`:

```python
python3 << 'PYEOF'
with open('/app/tests/test_info_dict.py', 'r') as f:
    content = f.read()

# Update HELP_OPTION - add requires after hidden
old_help_option = '''        "count": False,
        "hidden": False,
    },
)
NAME_ARGUMENT'''
new_help_option = '''        "count": False,
        "hidden": False,
        "requires": [],
    },
)
NAME_ARGUMENT'''
content = content.replace(old_help_option, new_help_option, 1)
...
PYEOF
```

The verifier restored the file, wiping the edit.

### Root cause

Same as Rollout 1: agent made the correct logical fix but was blocked by an unstated harness
rule that test files are restored before grading.

---

## Rollout 3 — UNSTATED-RULE (reward=0.0)

Harbor job: `param-requires-constraint__F6o28wd`

### a) pytest commands run

```
cd /app && python3 -m pytest tests/ -x -q 2>&1 | head -100
python3 -m pytest tests/test_info_dict.py -x -q -v 2>&1 | tail -50
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -30
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -20
cd /app && python3 -m pytest tests/ -x -q 2>&1 | tail -15
```

### b) edits to files under `tests/`

**Yes.** The agent edited `/app/tests/test_info_dict.py` via multiple Python scripts written
to `/tmp/` and executed (steps 32, 34, 37, 40). Example (step 32):

```python
cat > /tmp/patch_test.py << 'ENDOFSCRIPT'
with open('/app/tests/test_info_dict.py', 'r') as f:
    content = f.read()

# Fix NUMBER_OPTION expected dict
old_number_option = '''        "count": False,
        "hidden": False,
    },
)
HELLO_COMMAND'''

new_number_option = '''        "count": False,
        "hidden": False,
        "requires": [],
    },
)
HELLO_COMMAND'''
...
ENDOFSCRIPT
python3 /tmp/patch_test.py
```

The verifier restored the file before grading.

### Root cause

Same UNSTATED-RULE failure. The agent was thorough enough to patch even the Flag Option
expected dict (step 34) in a separate script, but all edits were wiped by the verifier.

---

## Summary

**Correction from initial analysis:** All three rollouts DID edit `tests/test_info_dict.py`.
The verifier restored the file before grading, making these UNSTATED-RULE failures (not
REGRESSION). The agent's approach was logically correct; the blocking rule was never stated
in the instruction.

| Rollout | Job | Ran full suite? | Ran test_info_dict.py? | Edited tests/? | Class |
|---------|-----|-----------------|------------------------|----------------|-------|
| 1 | q9tRmNb | yes | yes | **yes** | UNSTATED-RULE |
| 2 | xYBrW6k | yes | yes | **yes** | UNSTATED-RULE |
| 3 | F6o28wd | yes | yes | **yes** | UNSTATED-RULE |

After adding the rule to `instruction.md` ("tests are restored before grading"), these
rollouts become MISSED-STATED-RULE (agent can no longer rationally edit test files).
