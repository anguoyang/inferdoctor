import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.quickstart import build_quickstart_plan, render_quickstart_plan


def _plan():
    return build_quickstart_plan(goal="customer-service", preference="easiest")


_EXPECTED_EN = "\n".join(
    [
        "InferDoctor Quickstart",
        "=" * 57,
        "Goal: customer-service",
        "Preference: easiest",
        "Endpoint location: local",
        "Hardware: auto",
        "Existing runtime: not-sure",
        "",
        "Recommended path:",
        "- Runtime: ollama or another OpenAI-compatible local endpoint",
        "- Template: customer-service",
        "",
        "Endpoint configuration guidance:",
        "- Use an OpenAI-compatible endpoint when possible; templates read it from .env or config.yaml.",
        "- For Ollama OpenAI-compatible mode, use the endpoint your Ollama version exposes and validate it first.",
        "- For vLLM or SGLang, the base URL usually ends with /v1.",
        "",
        "Build and validate:",
        "1. inferdoctor",
        "2. inferdoctor stack plan --goal customer-service",
        "3. inferdoctor template create customer-service --output ./customer-service-demo",
        "4. inferdoctor template validate ./customer-service-demo",
        "5. inferdoctor template smoke-test ./customer-service-demo",
        "",
        "Measure and optimize after the app starts:",
        "1. inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model --format json --output before.json",
        "2. inferdoctor perf baseline create --report before.json --name before",
        "3. inferdoctor optimize plan --report before.json --goal customer-service",
        "4. inferdoctor perf compare before.json after.json",
        "",
        "Safety notes:",
        "- quickstart is advisory; it does not install runtimes, download models, start services, or send private documents.",
        "- Performance commands are tiny smoke tests, not benchmarks.",
        "- Use harmless prompts and avoid sending sensitive data to endpoints you do not control.",
    ]
)


def test_quickstart_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_quickstart_plan(_plan(), language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_quickstart_plan(_plan())
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, goal_line, runtime_line, guidance_label, safety_label",
    [
        (
            "en",
            "InferDoctor Quickstart",
            "Goal: customer-service",
            "- Runtime: ollama or another OpenAI-compatible local endpoint",
            "Endpoint configuration guidance:",
            "Safety notes:",
        ),
        (
            "zh",
            "InferDoctor 快速入门",
            "目标：customer-service",
            "- 运行时：ollama or another OpenAI-compatible local endpoint",
            "端点配置指南：",
            "安全注意事项：",
        ),
        (
            "ja",
            "InferDoctor クイックスタート",
            "目標: customer-service",
            "- ランタイム: ollama or another OpenAI-compatible local endpoint",
            "エンドポイント設定ガイダンス:",
            "安全に関する注意:",
        ),
    ],
)
def test_quickstart_localization_and_data_preservation(
    language, title, goal_line, runtime_line, guidance_label, safety_label
):
    plan = _plan()
    original = copy.deepcopy(plan)

    rendered = render_quickstart_plan(plan, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert goal_line in rendered
    # The recommended runtime is data-layer content and stays verbatim.
    assert runtime_line in rendered
    assert guidance_label in rendered
    # Guidance, commands, and safety notes are data-layer content.
    assert "- Use an OpenAI-compatible endpoint when possible; templates read it from .env or config.yaml." in rendered
    assert "3. inferdoctor template create customer-service --output ./customer-service-demo" in rendered
    assert safety_label in rendered
    assert "- Performance commands are tiny smoke tests, not benchmarks." in rendered
    assert plan == original


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 快速入门"),
        ("ja_JP.UTF-8", "InferDoctor クイックスタート"),
    ],
)
def test_quickstart_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_quickstart_plan(_plan())

    assert rendered.startswith(expected_title)


def test_quickstart_cli_accepts_language_flag(capsys):
    exit_code = main(["quickstart", "customer-service", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 快速入门" in output
    assert "目标：customer-service" in output


def test_quickstart_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "quickstart", "customer-service"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor クイックスタート" in output


def test_quickstart_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["quickstart", "customer-service", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 快速入门" in output


def test_quickstart_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["quickstart", "customer-service", "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor クイックスタート" in output
