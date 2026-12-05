# AGENTS.md: Scripts

Rules for shell scripts under `scripts/`, which CI, hooks and people share.

## Writing scripts

- Bash 3.2 compatible, `set -euo pipefail`, logic in `main` behind a `BASH_SOURCE` guard so tests can run the real file
- Read inputs from environment variables or arguments; workflows pass them through `env:`, never `${{ }}` in the script body
- Fail closed: unset, empty or malformed input exits non-zero with a message on stderr
- Callers run `bash scripts/<name>.sh`, so CI never depends on the executable bit; still keep the `#!/usr/bin/env bash` shebang and mode 755 together, since pre-commit fails either one without the other
- Under GitHub Actions (`GITHUB_ACTIONS=true`), report failures as `::error::` workflow commands on stdout, escaping `%`, CR and LF, plus `:` and `,` in a property like `title=`; keep plain output for local runs

## Testing scripts

- Test each script by running the real file from `tests/unit/test_scripts_<name>.py` (like `scripts/check-ci-status.sh` and `tests/unit/test_scripts_check_ci_status.py`)
- Build the subprocess environment explicitly: drop variables the script reads (like `GITHUB_ACTIONS`) unless a case sets them, and isolate git config when the script calls git
