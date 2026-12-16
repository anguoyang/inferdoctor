from __future__ import annotations

import shutil
import subprocess
from typing import Dict, List

from inferdoctor.core.checker import Checker
from inferdoctor.core.commands import run_command
from inferdoctor.core.config import Config
from inferdoctor.core.models import CheckResult, MessageText, Status


class NvidiaChecker(Checker):
    name = "nvidia"

    def run(self, config: Config) -> CheckResult:
        del config
        executable = shutil.which("nvidia-smi")
        if executable is None:
            return CheckResult(
                name=self.name,
                status=Status.SKIP,
                summary="nvidia-smi was not found",
                details=["No NVIDIA management CLI is available on PATH."],
                suggestions=[
                    "If this machine has an NVIDIA GPU, install or repair its driver.",
                    "Skip this check on CPU-only or non-NVIDIA systems.",
                ],
                raw_data={"nvidia_smi_path": None},
                summary_msg=MessageText("check_nvidia_smi_not_found"),
                detail_msgs=[MessageText("check_nvidia_no_cli")],
                suggestion_msgs=[
                    MessageText("check_nvidia_install_driver"),
                    MessageText("check_nvidia_skip_cpu"),
                ],
            )

        command = [
            executable,
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader,nounits",
        ]
        try:
            completed = run_command(command)
        except subprocess.TimeoutExpired:
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvidia-smi timed out",
                suggestions=["Check whether the NVIDIA driver is responsive."],
                raw_data={"nvidia_smi_path": executable},
                summary_msg=MessageText("check_nvidia_smi_timeout"),
                suggestion_msgs=[MessageText("check_nvidia_driver_responsive")],
            )
        except OSError as exc:
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvidia-smi could not be executed",
                details=[str(exc)],
                suggestions=["Repair the NVIDIA driver installation."],
                raw_data={"nvidia_smi_path": executable},
                summary_msg=MessageText("check_nvidia_smi_exec_failed"),
                suggestion_msgs=[MessageText("check_nvidia_repair_driver")],
            )

        if completed.returncode != 0:
            error = (completed.stderr or completed.stdout).strip()
            return CheckResult(
                name=self.name,
                status=Status.FAIL,
                summary="nvidia-smi reported an error",
                details=[error or "nvidia-smi exited with a non-zero status."],
                suggestions=[
                    "Check that the NVIDIA kernel driver is loaded and matches user-space tools."
                ],
                raw_data={
                    "nvidia_smi_path": executable,
                    "returncode": completed.returncode,
                },
                summary_msg=MessageText("check_nvidia_smi_error"),
                detail_msgs=[
                    None if error else MessageText("check_nvidia_smi_nonzero")
                ],
                suggestion_msgs=[MessageText("check_nvidia_kernel_driver")],
            )

        gpus: List[Dict[str, object]] = []
        for line in completed.stdout.splitlines():
            fields = [field.strip() for field in line.split(",")]
            if len(fields) < 3:
                continue
            try:
                memory_mib = int(fields[1])
            except ValueError:
                memory_mib = None
            gpus.append(
                {
                    "name": fields[0],
                    "memory_total_mib": memory_mib,
                    "driver_version": fields[2],
                }
            )

        if not gpus:
            return CheckResult(
                name=self.name,
                status=Status.WARN,
                summary="nvidia-smi ran but no GPU data was parsed",
                details=[completed.stdout.strip() or "The command returned no output."],
                suggestions=["Run nvidia-smi directly and inspect its output."],
                raw_data={"nvidia_smi_path": executable},
                summary_msg=MessageText("check_nvidia_no_gpu_data"),
                detail_msgs=[
                    None
                    if completed.stdout.strip()
                    else MessageText("check_detail_no_output")
                ],
                suggestion_msgs=[MessageText("check_nvidia_run_directly")],
            )

        details = [
            "{0}: {1} MiB VRAM, driver {2}".format(
                gpu["name"],
                gpu["memory_total_mib"]
                if gpu["memory_total_mib"] is not None
                else "unknown",
                gpu["driver_version"],
            )
            for gpu in gpus
        ]
        detail_msgs = [
            MessageText(
                "check_detail_gpu_line",
                {
                    "name": gpu["name"],
                    "memory": gpu["memory_total_mib"]
                    if gpu["memory_total_mib"] is not None
                    else "unknown",
                    "driver": gpu["driver_version"],
                },
            )
            for gpu in gpus
        ]
        return CheckResult(
            name=self.name,
            status=Status.PASS,
            summary="{0} NVIDIA GPU(s) detected".format(len(gpus)),
            details=details,
            raw_data={"nvidia_smi_path": executable, "gpus": gpus},
            summary_msg=MessageText(
                "check_nvidia_gpus_detected", {"count": len(gpus)}
            ),
            detail_msgs=detail_msgs,
        )
