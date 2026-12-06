# Agent attempts, classified (scripts/classify_failures.py)

`*` = the agent edited an existing click test file (the grader restores those files).

| Task [measurement] | Solved | Per attempt | Verdict |
|---|---|---|---|
| alias-command-group [terminus-2] | 1/1 | SOLVED* | **easy** |
| conditionally-required-options [terminus-2] | 1/1 | SOLVED* | **easy** |
| context-abort-with [terminus-2] | 1/1 | SOLVED* | **easy** |
| json-param-type [terminus-2] | 1/1 | SOLVED* | **easy** |
| layered-command-chain [terminus-2-anthropic-claude-sonnet-4-6] | 0/5 | FEATURE-MISS, FEATURE-MISS, FEATURE-MISS, FEATURE-MISS*, FEATURE-MISS | **fair_hard** |
| option-help-groups [terminus-2] | 1/1 | SOLVED* | **easy** |
| param-requires-constraint [terminus-2-anthropic-claude-sonnet-4-6-remeasure] | 5/5 | SOLVED, SOLVED, SOLVED, SOLVED, SOLVED | **easy** |
| param-requires-constraint [terminus-2-anthropic-claude-sonnet-4-6] | 1/5 | FEATURE-MISS, UNSTATED*, UNSTATED*, UNSTATED*, SOLVED | **INVALID: unfair failures** |
