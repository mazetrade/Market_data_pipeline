"""Smoke tests: is the project set up correctly?"""
import sys


def test_running_inside_virtualenv():
    assert sys.prefix != sys.base_prefix, "Activate .venv before running pytest"


def test_core_libraries_import():
    import pandas
    import pyarrow
    import yfinance


def test_project_package_importable():
    import market_data