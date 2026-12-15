from unittest.mock import patch

import pytest

from inferdoctor.cli import main
from inferdoctor.core.config import Config
from inferdoctor.core.models import CheckResult, Status
from inferdoctor.core.perf import PerfResult


def _sample_result():
    return CheckResult(
        name="system",
        status=Status.PASS,
        summary="System information collected",
    )


def _run_for_language(target=None, config_path=None, timeout=None, endpoint=None, language=None):
    config = Config()
    if language is not None:
        config.language = language
    return [_sample_result()], config


def _check_result():
    return {
        "status": "UNKNOWN",
        "provider": {"id": "orcarouter", "display_name": "OrcaRouter"},
        "endpoint": "https://api.orcarouter.ai/v1",
        "model": None,
        "api_key_env": None,
        "api_key_present": False,
        "checks": [
            {"status": "PASS", "name": "connectivity", "summary": "Endpoint replied."}
        ],
        "metrics": {"ttft_ms": None, "total_latency_ms": 12.5},
        "pricing": {"status": "UNKNOWN"},
    }


def _perf_result():
    return PerfResult(
        mode="endpoint",
        endpoint="http://127.0.0.1:8000/v1",
        model="local-model",
        reachable=True,
        openai_compatible="yes",
        user_experience="Good for interactive demo",
    )


@patch("inferdoctor.cli._results_for_target", side_effect=_run_for_language)
def test_scenario_command_accepts_language_flag(results, capsys):
    exit_code = main(["scenario", "--language", "ja", "cpu-only-fallback"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor シナリオ準備状況" in output
    assert "CPU-only fallback:" in output
    assert "  ステータス: 成功" in output
    results.assert_called_once_with(None, None, None, None, "ja")


@patch("inferdoctor.cli._results_for_target", side_effect=_run_for_language)
def test_scenario_command_accepts_global_language_flag(results, capsys):
    exit_code = main(["--language", "ja", "scenario", "cpu-only-fallback"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor シナリオ準備状況" in output
    assert "  ステータス: 成功" in output
    results.assert_called_once_with(None, None, None, None, "ja")


@patch("inferdoctor.cli._results_for_target", side_effect=_run_for_language)
def test_profile_command_accepts_language_flag(results, capsys):
    exit_code = main(["profile", "--language", "ja", "--format", "markdown"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "# InferDoctor 安全診断プロファイル" in output
    results.assert_called_once_with(None, None, None, None, "ja")


@patch("inferdoctor.cli._results_for_target", side_effect=_run_for_language)
def test_report_command_accepts_global_language_flag(results, capsys):
    exit_code = main(["--language", "zh", "report", "--format", "markdown"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "# InferDoctor 报告" in output
    results.assert_called_once_with(None, None, None, None, "zh")


@patch("inferdoctor.cli._results_for_target", side_effect=_run_for_language)
def test_check_command_accepts_global_language_flag(results, capsys):
    exit_code = main(["--language", "zh", "check", "system"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor - 本地 AI 堆栈健康检查" in output
    results.assert_called_once_with("system", None, None, None, "zh")


def test_provider_list_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["provider", "list", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 供应商预设列表" in output
    assert "  协议：" in output


def test_provider_list_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["provider", "list", "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor プロバイダープリセット一覧" in output


def test_provider_show_accepts_language_flag(capsys):
    exit_code = main(["provider", "show", "orcarouter", "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor プロバイダープリセット" in output


@patch("inferdoctor.cli.run_provider_check", return_value=_check_result())
def test_provider_check_accepts_language_flag(check, capsys):
    exit_code = main(["provider", "check", "--provider", "orcarouter", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 供应商检查" in output


@patch("inferdoctor.cli.run_endpoint_smoke")
def test_perf_endpoint_accepts_language_flag(smoke, capsys):
    smoke.return_value = _perf_result()

    exit_code = main([
        "perf",
        "endpoint",
        "--endpoint",
        "http://127.0.0.1:8000/v1",
        "--model",
        "local-model",
        "--language",
        "zh",
    ])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 性能体验冒烟测试" in output
    assert "模式：endpoint" in output


@patch("inferdoctor.cli.run_endpoint_smoke")
def test_perf_endpoint_markdown_uses_language_flag(smoke, tmp_path):
    smoke.return_value = _perf_result()
    output = tmp_path / "perf.md"

    exit_code = main([
        "perf",
        "endpoint",
        "--endpoint",
        "http://127.0.0.1:8000/v1",
        "--model",
        "local-model",
        "--format",
        "markdown",
        "--output",
        str(output),
        "--language",
        "ja",
    ])

    assert exit_code == 0
    assert "パフォーマンス" in output.read_text(encoding="utf-8")


def test_provider_compare_accepts_language_flag(capsys):
    # provider compare is localized now: the language flag must pass the
    # language gate and only fail later on the missing case file.
    exit_code = main([
        "--language",
        "zh",
        "provider",
        "compare",
        "--provider",
        "orcarouter",
        "--custom-endpoint",
        "http://127.0.0.1:8000/v1",
        "--custom-model",
        "local-model",
        "--case",
        "case.json",
    ])

    assert exit_code == 2
    err = capsys.readouterr().err
    assert "--language applies only to commands with localized output" not in err
    assert "inferdoctor:" in err
