# Project conventions

## Git and validation

The base branch is `main`. Small documentation edits can use the current checkout. Use a sibling worktree for concurrent or substantial changes. Obtain authorization for commits, integration, and publication. Commit subjects use an unscoped prefix, a lowercase imperative summary, and no final period. Use `docs` for documentation, `feat` for pipeline capabilities, `fix` for corrections to code, `test` for validation, and `chore` for tooling.

Run `prek run --all-files` for tracked files. Pass new files with `prek run --files <paths>` before staging. Check relative links when moving documentation.
