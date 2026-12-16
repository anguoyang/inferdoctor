"""Data-layer i18n for checkers (issue #5 slice 5, hub ruling CLAUDE-20261216-OSS-03).

Contract under test:
- Generation is language-independent: the same mocked environment yields a
  byte-identical ``to_dict()`` (English text fields plus stable message
  code/args) no matter what ``config.language`` says, so check JSON is
  language-neutral in en/zh/ja.
- Localization happens only in the console/markdown/profile renderers,
  which resolve message codes through TRANSLATIONS and fall back to the
  English original for missing codes or passthrough text.
"""
from __future__ import annotations

import json
import subprocess
from unittest.mock import patch

import pytest

from inferdoctor.checkers.cuda import CudaChecker
from inferdoctor.checkers.dify import DifyChecker
from inferdoctor.checkers.docker import DockerChecker
from inferdoctor.checkers.nvidia import NvidiaChecker
from inferdoctor.checkers.ollama import OllamaChecker
from inferdoctor.checkers.system import SystemChecker
from inferdoctor.checkers.vllm import VLLMChecker
from inferdoctor.core.config import Config
from inferdoctor.core.health import recommend_fixes
from inferdoctor.core.http import HTTPCheckError, HTTPResponse
from inferdoctor.core.models import CheckResult, MessageText, Status
from inferdoctor.core.profile import render_profile_json, render_profile_markdown
from inferdoctor.core.runner import run_checks
from inferdoctor.i18n import TRANSLATIONS, translate_message
from inferdoctor.reporters import render_console, render_dashboard, render_markdown


def _vllm_offline(config: Config) -> CheckResult:
    with patch(
        "inferdoctor.checkers.openai_compatible.get_url",
        side_effect=HTTPCheckError("connection refused"),
    ):
        return VLLMChecker().run(config)


def _vllm_ready(config: Config) -> CheckResult:
    response = HTTPResponse(
        url="http://127.0.0.1:8000/v1/models",
        status=200,
        body='{"object": "list", "data": [{"id": "a"}, {"id": "b"}]}',
        json_data={"object": "list", "data": [{"id": "a"}, {"id": "b"}]},
    )
    with patch(
        "inferdoctor.checkers.openai_compatible.get_url", return_value=response
    ):
        return VLLMChecker().run(config)


def _dify_offline(config: Config) -> CheckResult:
    with patch(
        "inferdoctor.checkers.endpoint.get_url",
        side_effect=HTTPCheckError("connection refused"),
    ):
        return DifyChecker().run(config)


def _ollama_offline(config: Config) -> CheckResult:
    with patch("inferdoctor.checkers.ollama.shutil.which", return_value=None):
        with patch(
            "inferdoctor.checkers.ollama.get_url",
            side_effect=HTTPCheckError("connection refused"),
        ):
            return OllamaChecker().run(config)


def _nvidia_missing(config: Config) -> CheckResult:
    with patch("inferdoctor.checkers.nvidia.shutil.which", return_value=None):
        return NvidiaChecker().run(config)


def _nvidia_ready(config: Config) -> CheckResult:
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="NVIDIA GeForce RTX 4090, 24564, 550.54.14\n",
        stderr="",
    )
    with patch(
        "inferdoctor.checkers.nvidia.shutil.which",
        return_value="/usr/bin/nvidia-smi",
    ):
        with patch(
            "inferdoctor.checkers.nvidia.run_command", return_value=completed
        ):
            return NvidiaChecker().run(config)


def _docker_missing(config: Config) -> CheckResult:
    with patch("inferdoctor.checkers.docker.shutil.which", return_value=None):
        return DockerChecker().run(config)


def _docker_ready(config: Config) -> CheckResult:
    completed = subprocess.CompletedProcess(
        args=[], returncode=0, stdout="24.0.7\n", stderr=""
    )
    with patch(
        "inferdoctor.checkers.docker.shutil.which", return_value="/usr/bin/docker"
    ):
        with patch(
            "inferdoctor.checkers.docker.run_command", return_value=completed
        ):
            return DockerChecker().run(config)


def _cuda_missing(config: Config, monkeypatch) -> CheckResult:
    for key in ("CUDA_HOME", "CUDA_PATH", "LD_LIBRARY_PATH"):
        monkeypatch.delenv(key, raising=False)
    with patch("inferdoctor.checkers.cuda.shutil.which", return_value=None):
        return CudaChecker().run(config)


def _system(config: Config) -> CheckResult:
    with patch(
        "inferdoctor.checkers.system._available_memory_bytes",
        return_value=8 * 1024**3,
    ):
        return SystemChecker().run(config)


BUILDERS = [
    _vllm_offline,
    _vllm_ready,
    _dify_offline,
    _ollama_offline,
    _nvidia_missing,
    _nvidia_ready,
    _docker_missing,
    _docker_ready,
    _system,
]


@pytest.mark.parametrize("builder", BUILDERS, ids=lambda fn: fn.__name__)
def test_generation_output_is_language_neutral(builder):
    """Same environment, three config languages -> deep-equal dicts and JSON."""
    dicts = [builder(Config(language=lang)).to_dict() for lang in ("en", "zh", "ja")]
    assert dicts[0] == dicts[1] == dicts[2]
    dumps = [json.dumps(item, sort_keys=True, ensure_ascii=False) for item in dicts]
    assert dumps[0] == dumps[1] == dumps[2]


def test_cuda_missing_is_language_neutral(monkeypatch):
    dicts = [
        _cuda_missing(Config(language=lang), monkeypatch).to_dict()
        for lang in ("en", "zh", "ja")
    ]
    assert dicts[0] == dicts[1] == dicts[2]


def test_english_fields_match_pre_change_fixtures():
    """Old English fields, compared field by field (the JSON contract)."""
    result = _vllm_offline(Config())
    assert result.summary == "vLLM endpoint is not reachable"
    assert result.details == [
        "http://127.0.0.1:8000/v1/models: Connection refused. The endpoint is "
        "not reachable; the service may not be running or may be listening on "
        "another port."
    ]
    assert result.suggestions == [
        "Start vLLM or verify endpoints.vllm.",
        "Retry with: inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    ]

    result = _vllm_ready(Config())
    assert result.summary == "vLLM OpenAI-compatible API is ready"
    assert result.details == [
        "http://127.0.0.1:8000/v1/models returned HTTP 200 with 2 model(s)."
    ]
    assert result.suggestions == []

    result = _dify_offline(Config())
    assert result.summary == "Dify endpoint is not reachable"
    assert result.suggestions == [
        "Dify is optional. Add endpoints.dify to inferdoctor.yaml if you want to diagnose Dify connectivity.",
        "If Dify is running, check its service status and container port mappings.",
    ]

    result = _nvidia_ready(Config())
    assert result.summary == "1 NVIDIA GPU(s) detected"
    assert result.details == [
        "NVIDIA GeForce RTX 4090: 24564 MiB VRAM, driver 550.54.14"
    ]

    result = _docker_ready(Config())
    assert result.summary == "Docker CLI and daemon are reachable"
    assert result.details == ["Docker daemon version: 24.0.7"]


def test_message_codes_attached_where_authored():
    result = _vllm_offline(Config())
    data = result.to_dict()
    assert data["summary_msg"] == {
        "code": "check_endpoint_not_reachable",
        "args": {"service": "vLLM"},
    }
    # The only detail is a passthrough error description: no codes attached.
    assert "detail_msgs" not in data
    # First suggestion is authored, second is a literal command: [code, None].
    assert data["suggestion_msgs"] == [
        {
            "code": "check_openai_start_or_verify",
            "args": {"service": "vLLM", "endpoint_name": "vllm"},
        },
        None,
    ]

    result = _vllm_ready(Config())
    data = result.to_dict()
    assert data["detail_msgs"] == [
        {
            "code": "check_detail_models_count",
            "args": {"url": "http://127.0.0.1:8000/v1/models", "count": 2},
        }
    ]
    assert "suggestion_msgs" not in data


def test_console_and_markdown_localize_checker_text():
    result = _vllm_offline(Config())

    console_zh = render_console([result], language="zh")
    assert "vLLM 端点无法访问" in console_zh
    assert "启动 vLLM，或检查 endpoints.vllm 的配置。" in console_zh
    # Command suggestion and passthrough error text stay literal.
    assert (
        "Retry with: inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1"
        in console_zh
    )
    assert "Connection refused." in console_zh

    markdown_ja = render_markdown([result], language="ja")
    assert "vLLM エンドポイントに到達できません" in markdown_ja
    assert "vLLM を起動するか、endpoints.vllm を確認してください。" in markdown_ja

    console_en = render_console([result], language="en")
    assert "[SKIP] vllm       vLLM endpoint is not reachable" in console_en


def test_dashboard_and_profile_localize_summary():
    result = _system(Config())

    dashboard_zh = render_dashboard([result], Config(), language="zh")
    assert "系统信息已收集" in dashboard_zh

    profile_md_zh = render_profile_markdown([result], Config(language="zh"))
    assert "系统信息已收集" in profile_md_zh
    profile_json = render_profile_json([result], Config(language="zh"))
    assert "System information collected" in profile_json


def test_dashboard_fix_issue_uses_checker_message_code():
    config = Config()
    result = _vllm_offline(config)
    fixes = recommend_fixes([result], config)
    assert fixes[0].issue == "vLLM endpoint is not reachable"
    assert fixes[0].issue_msg is not None
    assert fixes[0].issue_msg.code == "check_endpoint_not_reachable"
    dashboard_ja = render_dashboard([result], config, language="ja")
    assert "vLLM エンドポイントに到達できません" in dashboard_ja


def test_runner_fallback_result_carries_message_code():
    class BoomChecker:
        name = "boom"

        def run(self, config):
            raise RuntimeError("kaput")

    results = run_checks([BoomChecker()], Config())
    assert results[0].summary == "Checker failed unexpectedly"
    assert results[0].to_dict()["summary_msg"]["code"] == (
        "check_runner_unexpected_failure"
    )
    console_zh = render_console(results, language="zh")
    assert "检查器意外失败" in console_zh
    # Exception detail is passthrough and stays literal.
    assert "RuntimeError: kaput" in console_zh


def test_unknown_code_and_bad_args_fall_back_to_english():
    result = CheckResult(
        name="custom",
        status=Status.WARN,
        summary="Custom English summary",
        details=["Custom English detail"],
        summary_msg=MessageText("check_code_that_does_not_exist"),
        detail_msgs=[MessageText("check_nvidia_gpus_detected", {})],
    )
    console_zh = render_console([result], language="zh")
    assert "Custom English summary" in console_zh
    assert "Custom English detail" in console_zh
    assert "check_code_that_does_not_exist" not in console_zh


def test_translate_message_interpolation_and_unicode():
    assert (
        translate_message(
            "check_detail_gpu_line",
            "zh",
            {"name": "英伟达显卡 🚀", "memory": 24564, "driver": "550.54.14"},
            fallback="FB",
        )
        == "英伟达显卡 🚀：24564 MiB 显存，驱动 550.54.14"
    )
    assert (
        translate_message("check_missing_code", "ja", {}, fallback="FB") == "FB"
    )
    assert (
        translate_message("check_nvidia_gpus_detected", "en", {}, fallback="FB")
        == "FB"
    )


def test_check_message_keys_aligned_across_languages():
    check_keys = [key for key in TRANSLATIONS["en"] if key.startswith("check_")]
    assert len(check_keys) >= 90
    for language in ("zh", "ja"):
        for key in check_keys:
            assert key in TRANSLATIONS[language]
