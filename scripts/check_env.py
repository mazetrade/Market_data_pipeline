"""Check that the project environment is ready.

Run from the project root:  python scripts/check_env.py
"""
import sqlite3
import sys
from importlib.metadata import PackageNotFoundError, version

REQUIRED_PACKAGES = ["pandas", "numpy", "yfinance", "pyarrow", "streamlit", "pytest"]


def main() -> int:
    all_ok = True

    print(f"Python     : {sys.version.split()[0]}")
    print(f"Executable : {sys.executable}")

    in_venv = sys.prefix != sys.base_prefix
    print(f"Virtualenv : {'yes' if in_venv else 'NO - activate .venv first!'}")
    if not in_venv:
        all_ok = False

    print(f"SQLite     : {sqlite3.sqlite_version} (built into Python)")

    for package in REQUIRED_PACKAGES:
        try:
            print(f"{package:<11}: {version(package)}")
        except PackageNotFoundError:
            print(f"{package:<11}: MISSING - run: python -m pip install -r requirements.txt")
            all_ok = False

    print()
    print("Environment OK" if all_ok else "Environment NOT ready - see messages above")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())