#!/usr/bin/env python3
"""Print the release version used in artifact names.

    python3 packaging/version.py              [project] version from pyproject.toml, e.g. 0.11.0
    python3 packaging/version.py --tag v0.10.0  same, but fail unless the tag names that version
    python3 packaging/version.py --mobile     version of the mobile app (mobile/pubspec.yaml, no +build)

pyproject.toml is the single source of the desktop version; the release workflow passes the
pushed tag through --tag so a tag that disagrees with the code fails before anything is built.
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


def desktop_version(root=ROOT):
    in_project = False
    with open(os.path.join(root, "pyproject.toml"), encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped.startswith("["):
                in_project = stripped == "[project]"
                continue
            match = re.match(r'version\s*=\s*"([^"]+)"', stripped)
            if in_project and match:
                return match.group(1)
    raise SystemExit("version: no [project] version in pyproject.toml")


def runtime_version(root=ROOT):
    """The version the app reports (open_ausbas/__init__.py), used by the updater."""
    path = os.path.join(root, "open_ausbas", "__init__.py")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            match = re.match(r'__version__\s*=\s*"([^"]+)"', line.strip())
            if match:
                return match.group(1)
    raise SystemExit("version: no __version__ in open_ausbas/__init__.py")


def mobile_version(root=ROOT):
    with open(os.path.join(root, "mobile", "pubspec.yaml"), encoding="utf-8") as fh:
        for line in fh:
            match = re.match(r"^version:\s*([^\s#+]+)", line)
            if match:
                return match.group(1)
    raise SystemExit("version: no version: line in mobile/pubspec.yaml")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tag", help="a release tag such as v0.10.0 that must match")
    parser.add_argument("--mobile", action="store_true", help="print the mobile app version")
    args = parser.parse_args(argv)

    if args.mobile:
        print(mobile_version())
        return 0
    version = desktop_version()
    if runtime_version() != version:
        sys.stderr.write(
            f"version: open_ausbas/__init__.py reports {runtime_version()} but pyproject.toml "
            f"says {version}; set both to the same version\n"
        )
        return 1
    if args.tag is not None:
        match = TAG_RE.match(args.tag)
        if not match:
            sys.stderr.write(f"version: tag {args.tag!r} is not of the form vX.Y.Z[-prerelease][+build]\n")
            return 1
        if match.group(1) != version:
            sys.stderr.write(
                f"version: tag {args.tag} does not match pyproject.toml ({version}); "
                "bump [project] version first\n"
            )
            return 1
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
