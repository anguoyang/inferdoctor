from __future__ import annotations

import shutil
import subprocess

from inferdoctor.core.checker import Checker
from inferdoctor.core.commands import run_command
from inferdoctor.core.config import Config
from inferdoctor.core.models import CheckResult, MessageText, Status


class DockerChecker(Checker):
    name = "docker"

    def run(self, config: Config) -> CheckResult:
        del config
        executable = shutil.which("docker")
        if executable is None:
            return CheckResult(
                name=self.name,
                status=Status.SKIP,
                summary="Docker CLI was not found",
                details=["docker is not available on PATH."],
                suggestions=[
                    "No action is needed if you do not run local AI services in containers.",
                    "Install Docker only if your local stack depends on containers.",
                ],
                raw_data={"docker_path": None, "daemon_reachable": False},
                summary_msg=MessageText("check_docker_cli_not_found"),
                detail_msgs=[MessageText("check_docker_not_on_path")],
                suggestion_msgs=[
                    MessageText("check_docker_no_action_containers"),
                    MessageText("check_docker_install_if_needed"),
                ],
            )

        try:
            completed = run_command([executable, "info", "--format", "{{.ServerVersion}}"])
        except subprocess.TimeoutExpired:
            return CheckResult(
                name=self.name,
                status=Status.WARN,
                summary="Docker daemon check timed out",
                suggestions=["Run docker info directly and check whether the daemon is responsive."],
                raw_data={"docker_path": executable, "daemon_reachable": False},
                summary_msg=MessageText("check_docker_timeout"),
                suggestion_msgs=[MessageText("check_docker_run_info")],
            )
        except OSError as exc:
            return CheckResult(
                name=self.name,
                status=Status.WARN,
                summary="Docker CLI could not be executed",
                details=[str(exc)],
                suggestions=["Check the Docker CLI installation."],
                raw_data={"docker_path": executable, "daemon_reachable": False},
                summary_msg=MessageText("check_docker_exec_failed"),
                suggestion_msgs=[MessageText("check_docker_check_install")],
            )

        version = completed.stdout.strip()
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            return CheckResult(
                name=self.name,
                status=Status.WARN,
                summary="Docker CLI is installed but the daemon is not reachable",
                details=[detail or "docker info exited with a non-zero status."],
                suggestions=[
                    "Start Docker Desktop or the Docker daemon if your local AI stack uses containers.",
                    "No containers are started by InferDoctor.",
                ],
                raw_data={
                    "docker_path": executable,
                    "daemon_reachable": False,
                    "returncode": completed.returncode,
                },
                summary_msg=MessageText("check_docker_daemon_unreachable"),
                detail_msgs=[
                    None if detail else MessageText("check_docker_info_nonzero")
                ],
                suggestion_msgs=[
                    MessageText("check_docker_start_daemon"),
                    MessageText("check_docker_no_containers_started"),
                ],
            )

        return CheckResult(
            name=self.name,
            status=Status.PASS,
            summary="Docker CLI and daemon are reachable",
            details=["Docker daemon version: {0}".format(version or "unknown")],
            raw_data={
                "docker_path": executable,
                "daemon_reachable": True,
                "server_version": version or None,
            },
            summary_msg=MessageText("check_docker_ready"),
            detail_msgs=[
                MessageText(
                    "check_detail_docker_version", {"version": version or "unknown"}
                )
            ],
        )
