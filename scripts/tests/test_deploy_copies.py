# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""What the deploy job copies to the VM, and where it lands (Q54).

The documented backup must be on the host it backs up (Q54, ruled
2026-12-08): deploy copied only the compose file and deploy.sh, so
`scripts/backup.sh` and `scripts/restore.sh` were not on the VM until
someone copied them by hand. Deploy now copies both with the compose files,
into ~/culprit/scripts/, so their backups land in ~/culprit/backups. It
never copies an environment file: infra/.env.prod is made once, by hand,
on the VM. Deploy is paused; this reads the job, it never runs it.
"""

from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "ci-cd.yml"

EXPECTED = {
    "infra/docker-compose.prod.yml": "~/culprit/docker-compose.prod.yml",
    "infra/deploy.sh": "~/culprit/deploy.sh",
    "scripts/backup.sh": "~/culprit/scripts/backup.sh",
    "scripts/restore.sh": "~/culprit/scripts/restore.sh",
}


def copied() -> dict[str, str]:
    """Every file the deploy job's scp steps copy, and where it lands."""
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    landed: dict[str, str] = {}
    for step in jobs["deploy"]["steps"]:
        if not str(step.get("uses", "")).startswith("appleboy/scp-action@"):
            continue
        given = step["with"]
        strip = int(given.get("strip_components", 0))
        for source in str(given["source"]).split(","):
            source = source.strip()
            kept = PurePosixPath(*PurePosixPath(source).parts[strip:])
            landed[source] = f"{given['target'].rstrip('/')}/{kept}"
    return landed


def test_deploy_copies_the_compose_files_and_the_backup_scripts() -> None:
    assert copied() == EXPECTED


def test_every_copied_file_exists_and_none_is_an_env_file() -> None:
    for source in copied():
        assert (ROOT / source).is_file(), f"deploy copies {source}, which does not exist"
        assert ".env" not in PurePosixPath(source).name, f"deploy copies {source}"
