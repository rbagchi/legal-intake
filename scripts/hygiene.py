#!/usr/bin/env python3
"""Hygiene tests for code quality.

Runs:
1. pytest - all unit tests must pass
2. ruff - linting
3. black - formatting check
4. ty - type analysis
5. radon - complexity analysis (no methods with complexity C or worse)
"""

import subprocess
import sys


def run_command(cmd: list[str], description: str) -> bool:
    """Run a command and return True if successful."""
    print(f"\n{'=' * 60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print("=" * 60)

    result = subprocess.run(cmd, capture_output=False)

    if result.returncode == 0:
        print(f"✓ {description} passed")
        return True
    else:
        print(f"✗ {description} failed")
        return False


def check_complexity() -> bool:
    """Check that no methods have complexity C or worse."""
    print(f"\n{'=' * 60}")
    print("Running: Complexity analysis (radon)")
    print("Command: radon cc src/ -nc")
    print("=" * 60)

    result = subprocess.run(
        ["radon", "cc", "src/", "-nc"],
        capture_output=True,
        text=True,
    )

    if result.stdout.strip():
        print("Found methods with complexity C or worse:")
        print(result.stdout)
        print("✗ Complexity check failed - refactor these methods")
        return False
    else:
        print("✓ No methods with complexity C or worse")
        return True


def main() -> int:
    """Run all hygiene checks."""
    checks = [
        (["uv", "run", "pytest", "tests/", "-v"], "Unit tests"),
        (["uv", "run", "ruff", "check", "src/", "tests/"], "Ruff linting"),
        (["uv", "run", "black", "src/", "tests/", "--check"], "Black formatting"),
        (["uv", "run", "ty", "check", "src/"], "Type analysis (ty)"),
    ]

    all_passed = True

    for cmd, description in checks:
        if not run_command(cmd, description):
            all_passed = False

    if not check_complexity():
        all_passed = False

    print(f"\n{'=' * 60}")
    if all_passed:
        print("✓ All hygiene checks passed!")
        return 0
    else:
        print("✗ Some hygiene checks failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
