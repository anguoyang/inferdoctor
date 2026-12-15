import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.setup import recommend_setup, render_setup_plan


def _plan():
    return recommend_setup("chatbot", "easiest")


_EXPECTED_EN = "\n".join(
    [
        "InferDoctor Guided Setup",
        "=" * 57,
        "Goal: chatbot",
        "Preference: easiest",
        "Existing runtime: not-sure",
        "",
        "Plain-English recommendation:",
        "  Start with Ollama.",
        "  Use the ollama-chat template.",
        "  This path keeps setup simple and uses a local OpenAI-compatible endpoint.",
        "",
        "Step-by-step next actions:",
        "  1. Check this machine: inferdoctor check",
        "  2. Inspect the template: inferdoctor template show ollama-chat",
        "  3. Create the starter: inferdoctor template create ollama-chat --output ./ollama-chat-demo",
        "  4. Edit the generated .env or config.yaml for your local endpoint.",
        "  5. Follow the generated README to run the demo.",
        "",
        "Safety: init is advisory. It does not install runtimes, download models, run inference, or modify system settings.",
    ]
)


def test_setup_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_setup_plan(_plan(), language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_setup_plan(_plan())
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, goal_line, start_line, template_line, safety_prefix",
    [
        (
            "en",
            "InferDoctor Guided Setup",
            "Goal: chatbot",
            "  Start with Ollama.",
            "  Use the ollama-chat template.",
            "Safety: init is advisory.",
        ),
        (
            "zh",
            "InferDoctor 引导式设置",
            "目标：chatbot",
            "  从 Ollama 开始。",
            "  使用 ollama-chat 模板。",
            "安全：init 仅提供建议。",
        ),
        (
            "ja",
            "InferDoctor ガイド付きセットアップ",
            "目標: chatbot",
            "  Ollama から始めてください。",
            "  ollama-chat テンプレートを使用します。",
            "安全性: init は助言のみです。",
        ),
    ],
)
def test_setup_localization_and_data_preservation(
    language, title, goal_line, start_line, template_line, safety_prefix
):
    plan = _plan()
    original = copy.deepcopy(plan)

    rendered = render_setup_plan(plan, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert goal_line in rendered
    assert start_line in rendered
    assert template_line in rendered
    # The reason text is data-layer content and stays verbatim.
    assert "  This path keeps setup simple and uses a local OpenAI-compatible endpoint." in rendered
    # Command lines stay literal in every language.
    assert "inferdoctor template create ollama-chat --output ./ollama-chat-demo" in rendered
    assert safety_prefix in rendered
    assert plan == original


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 引导式设置"),
        ("ja_JP.UTF-8", "InferDoctor ガイド付きセットアップ"),
    ],
)
def test_setup_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_setup_plan(_plan())

    assert rendered.startswith(expected_title)


def test_setup_cli_accepts_language_flag(capsys):
    exit_code = main(["init", "--goal", "chatbot", "--preference", "easiest", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 引导式设置" in output
    assert "目标：chatbot" in output


def test_setup_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "init", "--goal", "chatbot"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor ガイド付きセットアップ" in output


def test_setup_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["init", "--goal", "chatbot", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 引导式设置" in output


def test_setup_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["init", "--goal", "chatbot", "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor ガイド付きセットアップ" in output
