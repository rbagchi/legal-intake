#!/usr/bin/env python3
"""Run a Jupyter notebook and save output with timestamp.

Usage:
    python scripts/run_notebook.py <notebook_name>
    python scripts/run_notebook.py 05_agents_demo.ipynb
    python scripts/run_notebook.py notebooks/05_agents_demo.ipynb

Output is saved to notebooks/output/<name>_<YYYYMMDD_HHMMSS>.ipynb
"""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run_notebook(notebook_path: str) -> Path:
    """Run a notebook and save output with timestamp.

    Args:
        notebook_path: Path to the notebook file

    Returns:
        Path to the output notebook
    """
    notebook_path = Path(notebook_path)

    if not notebook_path.exists():
        print(f"Error: Notebook not found: {notebook_path}")
        sys.exit(1)

    if not notebook_path.suffix == ".ipynb":
        print(f"Error: File must be a .ipynb notebook: {notebook_path}")
        sys.exit(1)

    output_dir = Path("notebooks/output")
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = notebook_path.stem
    output_path = output_dir / f"{stem}_{timestamp}.ipynb"

    print(f"Running: {notebook_path}")
    print(f"Output:  {output_path}")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "papermill",
            str(notebook_path),
            str(output_path),
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print(f"\nError running notebook:")
        print(result.stderr)
        sys.exit(1)

    print(f"\nSuccess! Output saved to: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Run a Jupyter notebook with timestamped output",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/run_notebook.py 05_agents_demo.ipynb
    python scripts/run_notebook.py notebooks/05_agents_demo.ipynb
        """,
    )
    parser.add_argument(
        "notebook",
        help="Path to the notebook to run",
    )

    args = parser.parse_args()

    notebook_path = Path(args.notebook)

    if not notebook_path.exists():
        notebooks_dir = Path("notebooks")
        alt_path = notebooks_dir / args.notebook
        if alt_path.exists():
            notebook_path = alt_path
        else:
            print(f"Error: Notebook not found: {args.notebook}")
            sys.exit(1)

    run_notebook(notebook_path)


if __name__ == "__main__":
    main()
