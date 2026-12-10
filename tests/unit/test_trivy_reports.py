# -*- coding: utf-8 -*-
"""
    The reports of Trivy reach the Security tab (HIG-257). From 2026-11-05 to 2026-12-09 the SARIF of the images was
    written into the repository mounted read-only: Trivy failed, a `|| true` kept it quiet, and the upload was skipped
    because there was no file. Nothing failed, and nothing arrived.
"""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
MOUNT = re.compile(r'-v\s+"?[^"\s]+:(/[\w./-]+)(:ro)?"?')
OUTPUT = re.compile(r'--output\s+"?(/[^"\s]+)"?')
EXPRESSION = re.compile(r"\$\{\{\s*([^}]*?)\s*\}\}")


def plain(text: str) -> str:
    """`${{ matrix.imagen }}` as `<matrix.imagen>`: without the spaces that would cut a path in two."""
    return EXPRESSION.sub(lambda match: f"<{match.group(1)}>", text)


def steps_of(workflow: Path) -> list[tuple[str, dict]]:
    config = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    return [(f"{workflow.name}:{job}:{index}", step)
            for job, body in (config.get("jobs") or {}).items()
            for index, step in enumerate(body.get("steps") or [])]


STEPS = [each for workflow in WORKFLOWS for each in steps_of(workflow)]
RUNS = [(where, plain(step["run"])) for where, step in STEPS if "run" in step and "$TRIVY" in step["run"]]


@pytest.mark.parametrize("where, run", RUNS, ids=[where for where, _ in RUNS])
def test_trivy_writes_its_files_only_where_it_is_mounted_with_write_access(where, run):
    mounts = {target: bool(read_only) for target, read_only in MOUNT.findall(run)}

    for output in OUTPUT.findall(run):
        target = next((each for each in mounts if output.startswith(each + "/")), None)
        assert target is not None, f"{where}: {output} is not on any mount"
        assert not mounts[target], f"{where}: {output} is on {target}, mounted read-only"


@pytest.mark.parametrize("where, run", RUNS, ids=[where for where, _ in RUNS])
def test_no_trivy_failure_is_kept_quiet(where, run):
    # Without --exit-code Trivy only fails when it could not scan, and that has to be seen.
    assert "|| true" not in run, where


def test_every_sarif_uploaded_is_the_one_the_report_writes():
    by_job = {}
    for where, step in STEPS:
        by_job.setdefault(where.rsplit(":", 1)[0], []).append(step)
    uploads = 0
    for job, steps in by_job.items():
        written = {output for step in steps if "$TRIVY" in step.get("run", "")
                   for output in OUTPUT.findall(plain(step["run"])) if output.endswith(".sarif")}
        for step in steps:
            if "upload-sarif" not in step.get("uses", "") or not step["with"]["category"].startswith("trivy-"):
                continue
            uploads += 1
            # informe/ in the workspace is /informe in the container of Trivy.
            assert "/" + plain(step["with"]["sarif_file"]) in written, job
            # The upload goes when the report did; a condition on the file would hide it again if it went missing.
            assert "if" not in step, job

    assert uploads >= 1
