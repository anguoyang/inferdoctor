from __future__ import annotations

import os
import re
import shutil
import subprocess

from inferdoctor.core.checker import Checker
from inferdoctor.core.commands import run_command
from inferdoctor.core.config import Config
from inferdoctor.core.models import CheckResult, MessageText, Status


CUDA_VERSION_RE = re.compile(r"release\s+([0-9]+(?:\.[0-9]+)*)", re.IGNORECASE)


class CudaChecker(Checker):
    name = "cuda"

    def run(self, config: Config) -> CheckResult:
        del config
        executable = shutil.which("nvcc")
        environment = {
            "CUDA_HOME": os.environ.get("CUDA_HOME"),
            "CUDA_PATH": os.environ.get("CUDA_PATH"),
            "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH"),
        }

        if executable is None:
            configured = [key for key, value in environment.items() if value]
            details = ["nvcc is not available on PATH."]
            detail_msgs = [MessageText("check_detail_nvcc_not_on_path")]
            if configured:
                details.append(
                    "CUDA-related environment variables set: {0}".format(
                        ", ".join(configured)
                    )
                )
                detail_msgs.append(
                    MessageText(
                        "check_detail_cuda_env_set",
                        {"names": ", ".join(configured)},
                    )
                )
            return CheckResult(
                name=self.name,
                status=Status.SKIP,
                summary="CUDA compiler was not found",
                details=details,
                suggestions=[
                    "No action is needed for CPU-only inference or many prebuilt runtimes such as Ollama.",
                    "Install CUDA toolkit only if you need nvcc for compilation or a runtime that requires it.",
                ],
                raw_data={"nvcc_path": None, "environment": environment},
                summary_msg=MessageText("check_cuda_not_found"),
                detail_msgs=detail_msgs,
                suggestion_msgs=[
                    MessageText("check_cuda_no_action"),
                    MessageText("check_cuda_install_toolkit"),
                ],
            )

        try:
            completed = run_command([executable, "--version"])
        except subprocess.TimeoutExpired:
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvcc timed out",
                suggestions=["Check the CUDA toolkit installation."],
                raw_data={"nvcc_path": executable, "environment": environment},
                summary_msg=MessageText("check_cuda_nvcc_timeout"),
                suggestion_msgs=[MessageText("check_cuda_check_toolkit")],
            )
        except OSError as exc:
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvcc could not be executed",
                details=[str(exc)],
                suggestions=["Repair the CUDA toolkit installation."],
                raw_data={"nvcc_path": executable, "environment": environment},
                summary_msg=MessageText("check_cuda_nvcc_exec_failed"),
                suggestion_msgs=[MessageText("check_cuda_repair_toolkit")],
            )

        output = "\n".join(
            part for part in (completed.stdout, completed.stderr) if part
        ).strip()
        if completed.returncode != 0:
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvcc reported an error",
                details=[output or "nvcc exited with a non-zero status."],
                suggestions=["Check the CUDA toolkit installation."],
                raw_data={
                    "nvcc_path": executable,
                    "environment": environment,
                    "returncode": completed.returncode,
                },
                summary_msg=MessageText("check_cuda_nvcc_error"),
                detail_msgs=[
                    None if output else MessageText("check_cuda_nvcc_nonzero")
                ],
                suggestion_msgs=[MessageText("check_cuda_check_toolkit")],
            )

        match = CUDA_VERSION_RE.search(output)
        version = match.group(1) if match else None
        status = Status.PASS if version else Status.WARN
        summary = (
            "CUDA toolkit {0} detected".format(version)
            if version
            else "nvcc is available but its CUDA version was not parsed"
        )
        suggestions = (
            []
            if version
            else ["Run 'nvcc --version' and verify the toolkit output."]
        )
        return CheckResult(
            name=self.name,
            status=status,
            summary=summary,
            details=["nvcc: {0}".format(executable)],
            suggestions=suggestions,
            raw_data={
                "nvcc_path": executable,
                "cuda_version": version,
                "environment": environment,
            },
            summary_msg=(
                MessageText("check_cuda_detected", {"version": version})
                if version
                else MessageText("check_cuda_version_unparsed")
            ),
            detail_msgs=[
                MessageText("check_detail_nvcc_path", {"path": executable})
            ],
            suggestion_msgs=(
                [] if version else [MessageText("check_cuda_run_nvcc_version")]
            ),
        )
