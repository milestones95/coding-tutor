"""Check that a subagent's changes stay inside its role's paths (T-082, D-117 (6), rule 11).

    python scripts/check_role_paths.py <role> <base-ref>

Run it with the working directory inside the repo (or worktree) being checked. `<role>` is `tester` or
`builder`; `<base-ref>` is the commit the subagent started from (a branch name or a SHA).

Why it is shaped this way:
- "Changed" means everything a merge would bring in, plus what hasn't been committed yet: `git diff
  --name-only <base>` (committed, staged and unstaged together) and untracked files git doesn't ignore.
- Renames are switched off (`--no-renames`), so a move shows as a deletion of the old path and an addition
  of the new one. Moving a tester file into `src/` then fails on the old path, as it should.
- `-z` keeps unusual file names intact: git would otherwise quote them.
- Prefixes end in `/`, so `src/` never matches `srcx/`. Denied prefixes win over allowed ones, which is how
  the tester may write `evals/data/` but not `evals/data/calibration/`.
- Standard library only, so it runs before `uv sync` and from any worktree.

Exit codes: 0 all paths allowed (or nothing changed), 1 a violation (each offending path printed on its own
line), 2 a usage error.
"""

import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    allowed: tuple[str, ...]  # a prefix ending in "/" is a directory; anything else is one exact file
    denied: tuple[str, ...]  # checked first: a match here is a violation even if `allowed` also matches


# Labels are the human's: neither role writes them.
HUMAN_ONLY = ("evals/data/calibration/",)

# Shared files are assigned by owner (the human, 2026-12-13): each role writes only its own task's entry.
SHARED = ("docs/tracker.md", "docs/decisions.md")

ROLES: dict[str, Role] = {
    "tester": Role(
        allowed=(
            "tests/contract/",
            "tests/acceptance/",
            "evals/data/",
            "evals/graders/",
            "evals/fixtures/",
            "evals/generate/",
            "evals/calibrate/",
            "evals/build/",
            "evals/report/",
            "evals/calibration.json",
            "prompts/judges/",
            "prompts/generators/",
            *SHARED,
        ),
        denied=HUMAN_ONLY,
    ),
    "builder": Role(
        allowed=("src/", "tests/unit/", "prompts/", "tutor.toml", *SHARED),
        denied=(*HUMAN_ONLY, "prompts/judges/", "prompts/generators/"),
    ),
}


class UsageError(Exception):
    pass


def _matches(path: str, rule: str) -> bool:
    return path.startswith(rule) if rule.endswith("/") else path == rule


def is_allowed(role: Role, path: str) -> bool:
    if any(_matches(path, rule) for rule in role.denied):
        return False
    return any(_matches(path, rule) for rule in role.allowed)


def violations(role: Role, paths: list[str]) -> list[str]:
    return sorted({p for p in paths if not is_allowed(role, p)})


def split_z(output: str) -> list[str]:
    """Split git's NUL-separated `-z` output into paths."""
    return [p for p in output.split("\0") if p]


def _git(*args: str) -> str:
    res = subprocess.run(["git", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise UsageError(f"git {' '.join(args)} failed: {res.stderr.strip()}")
    return res.stdout


def changed_paths(base: str) -> list[str]:
    """Paths changed since `base`, relative to the repo root, plus untracked files git doesn't ignore."""
    try:
        _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    except UsageError:
        raise UsageError(f"base ref {base!r} does not resolve to a commit") from None
    root = _git("rev-parse", "--show-toplevel").strip()
    diffed = _git("-C", root, "diff", "--name-only", "--no-renames", "-z", base, "--")
    untracked = _git("-C", root, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(set(split_z(diffed)) | set(split_z(untracked)))


def main(argv: list[str]) -> int:
    usage = f"usage: check_role_paths.py <{'|'.join(ROLES)}> <base-ref>"
    try:
        if len(argv) != 2:
            raise UsageError(f"expected 2 arguments, got {len(argv)}")
        role_name, base = argv
        if role_name not in ROLES:
            raise UsageError(f"unknown role {role_name!r} (expected one of: {', '.join(ROLES)})")
        paths = changed_paths(base)
    except UsageError as e:
        print(f"error: {e}\n{usage}", file=sys.stderr)
        return 2

    bad = violations(ROLES[role_name], paths)
    if not bad:
        print(f"ok: {len(paths)} changed path(s), all allowed for {role_name}")
        return 0
    print(f"{len(bad)} path(s) outside the {role_name} role:", file=sys.stderr)
    for p in bad:
        print(p)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
