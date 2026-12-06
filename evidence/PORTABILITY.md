# Portability: Intel/AMD and Apple Silicon

The base image `python:3.12-slim@sha256:5b5fe805…` is multi-arch. Its interpreter binaries
differ per CPU type, so the verifier's toolchain hash does too. A task built on one CPU type
used to fail with `TAMPER` on the other. Each `tests/integrity.expected` now holds one toolchain
hash per CPU type, and `tests/test.sh` checks the line for `$HOSTTYPE` (`factory/sandbox.py`,
`TOOLCHAIN`). Both values were measured with `integrity.sh print` on that CPU type.

| Task | x86_64 (Linux/WSL2) nop / oracle | arm64 (Apple Silicon, Docker aarch64) nop / oracle |
|---|---|---|
| json-param-type | 0.0 / 1.0 | 0.0 / 1.0 |
| isolated-fs-template | 0.0 / 1.0 | 0.0 / 1.0 |
| layered-command-chain | 0.0 / 1.0 | 0.0 / 1.0 |

x86_64: every task, `reports/run_20261206_100603.md` and `evidence/<task>/`.
arm64: `evidence/portability-arm64/<task>/` (verifier output, rewards, `uname -m`, Docker arch).
