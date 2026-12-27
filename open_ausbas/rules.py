"""Load ATO rate tables from rules.json (data, not code)."""
import json

from . import paths

RULES_PATH = paths.resource_path("rules.json")


def load(path=None):
    with open(path or RULES_PATH, encoding="utf-8") as f:
        return json.load(f)


def fy_label(fy_end):
    """tax_year 2024 -> '2023-24'"""
    return f"{fy_end - 1}-{str(fy_end)[2:]}"


def super_rate(fy_end, rules=None):
    rules = rules or load()
    return rules["financial_years"].get(fy_label(fy_end), {}).get("super_rate")


def gst_rate(rules=None):
    return (rules or load())["gst_rate"]
