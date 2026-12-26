# -*- coding: utf-8 -*-
"""
    What the Python images take out of their Debian base (HIG-265). The base brings a package manager, util-linux,
    bash and sqlite that nothing runs once the image is built, and on 2026-12-22 they had 14 of its 16 HIGH, none with
    a fix in Debian. The three images purge them in their last layer as root:

    * the three purge the same packages, so that a change in one is not forgotten in the others;
    * Hive's code does not import what loses its library with them: sqlite3, curses and readline. It would build,
      and fail when it runs.

    That Hive's dependencies do not import them either was checked inside the images on 2026-12-22, by importing
    every installed distribution; the end-to-end test runs the images as they are.
"""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILES = ["Dockerfile", "engine/Dockerfile", "portal/Dockerfile"]
CODE = ["src", "engine/src", "portal/src", "shared"]
# The modules of the standard library whose shared library goes with the purge.
WITHOUT_LIBRARY = {"sqlite3", "_sqlite3", "curses", "_curses", "readline"}
# What carries the HIGH of 2026-12-22: if one of these is no longer purged, the test says so.
MUST_GO = {"util-linux", "libsqlite3-0", "dpkg", "perl-base", "libsystemd0", "libudev1", "bash", "libtinfo6",
           "ncurses-base", "ncurses-bin", "libncursesw6"}


def purged(dockerfile: str) -> set[str]:
    """The packages that the `dpkg --purge` of a Dockerfile names, with its continuation lines joined."""
    text = re.sub(r"\\\n", " ", (ROOT / dockerfile).read_text(encoding="utf-8"))
    commands = [line for line in text.splitlines() if "dpkg --purge" in line]
    assert len(commands) == 1, f"{dockerfile}: expected one dpkg --purge, found {len(commands)}"
    after = commands[0].split("dpkg --purge", 1)[1].split("&&", 1)[0]
    return {word for word in after.split() if not word.startswith("-")}


@pytest.mark.parametrize("dockerfile", DOCKERFILES)
def test_the_image_purges_what_carries_the_unfixed_cves(dockerfile):
    assert MUST_GO <= purged(dockerfile)


@pytest.mark.parametrize("dockerfile", DOCKERFILES[1:])
def test_the_three_images_purge_the_same_packages(dockerfile):
    assert purged(dockerfile) == purged(DOCKERFILES[0])


@pytest.mark.parametrize("dockerfile", DOCKERFILES)
def test_the_purge_runs_after_everything_that_needs_the_system(dockerfile):
    """After useradd, in the last RUN: once the packages are gone, nothing else is run as root."""
    text = re.sub(r"\\\n", " ", (ROOT / dockerfile).read_text(encoding="utf-8"))
    runs = [line for line in text.splitlines() if line.startswith("RUN ")]
    assert "dpkg --purge" in runs[-1] and "useradd" in runs[-1]


def imported(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def test_hive_does_not_import_what_the_images_no_longer_can():
    offenders = {str(path.relative_to(ROOT)): sorted(imported(path) & WITHOUT_LIBRARY)
                 for folder in CODE for path in (ROOT / folder).rglob("*.py")
                 if imported(path) & WITHOUT_LIBRARY}
    assert offenders == {}
