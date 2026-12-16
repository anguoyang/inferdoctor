import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.experience import get_profile, render_profile


_EXPECTED_EN = "\n".join(
    [
        "InferDoctor Experience Profile",
        "=" * 57,
        "Name: customer-service",
        "Title: Customer Service Assistant",
        "Description: A support-style assistant where perceived responsiveness and reliability matter more than raw throughput.",
        "",
        "What matters most:",
        "- TTFT",
        "- Streaming",
        "- Endpoint stability",
        "- Short, helpful answers",
        "- Clear fallback when unavailable",
        "",
        "Heuristic ranges:",
        "- TTFT under ~1.5s is usually comfortable for demos",
        "- Use progress messages if retrieval or policy lookup happens first",
        "",
        "Recommended progress feedback:",
        "- Show retrieval or policy-check phase",
        "- Stream answer text",
        "- Handle timeout with a friendly message",
        "",
        "Relevant templates:",
        "- customer-service",
        "",
        "Relevant InferDoctor commands:",
        "- inferdoctor template smoke-test",
        "- inferdoctor perf baseline create",
        "- inferdoctor perf compare",
        "",
        "Caveats:",
        "- Do not send real customer data in smoke tests.",
        "",
        "These ranges are heuristics, not universal SLA guarantees.",
    ]
)


def test_experience_profile_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_profile(get_profile("customer-service"), language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_profile(get_profile("customer-service"))
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, name_line, matters_label, commands_label, note, data_title, data_caveat",
    [
        (
            "en",
            "InferDoctor Experience Profile",
            "Name: customer-service",
            "What matters most:",
            "Relevant InferDoctor commands:",
            "These ranges are heuristics, not universal SLA guarantees.",
            "Customer Service Assistant",
            "Do not send real customer data in smoke tests.",
        ),
        (
            "zh",
            "InferDoctor 体验画像",
            "名称：customer-service",
            "最关键的因素：",
            "相关的 InferDoctor 命令：",
            "这些范围是经验值，并非通用的 SLA 保证。",
            "客户服务助手",
            "不要在冒烟测试中发送真实客户数据。",
        ),
        (
            "ja",
            "InferDoctor 体験プロファイル",
            "名前: customer-service",
            "最も重要なこと:",
            "関連する InferDoctor コマンド:",
            "これらの範囲はヒューリスティクスであり、普遍的な SLA 保証ではありません。",
            "カスタマーサービスアシスタント",
            "スモークテストで実際の顧客データを送信しないでください。",
        ),
    ],
)
def test_experience_profile_localization_and_data_preservation(
    language, title, name_line, matters_label, commands_label, note, data_title, data_caveat
):
    profile = get_profile("customer-service")
    original = copy.deepcopy(profile)

    rendered = render_profile(profile, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert name_line in rendered
    assert matters_label in rendered
    assert commands_label in rendered
    assert rendered.endswith(note)
    # Profile data text (title, guidance items, caveats) is localized from
    # the stored keys; ids and command strings stay literal.
    assert data_title in rendered
    assert "- TTFT" in rendered
    assert "- inferdoctor perf compare" in rendered
    assert "- {0}".format(data_caveat) in rendered
    if language != "en":
        assert "Customer Service Assistant" not in rendered
        assert "- Do not send real customer data in smoke tests." not in rendered
    assert profile == original


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 体验画像"),
        ("ja_JP.UTF-8", "InferDoctor 体験プロファイル"),
    ],
)
def test_experience_profile_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_profile(get_profile("rag"))

    assert rendered.startswith(expected_title)


def test_experience_profile_cli_accepts_language_flag(capsys):
    exit_code = main(["experience", "profile", "rag", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 体验画像" in output
    assert "名称：rag" in output
    # Profile data text is localized; command strings stay literal.
    assert "RAG 应用" in output
    assert "inferdoctor optimize rag" in output


def test_experience_profile_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "experience", "profile", "rag"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 体験プロファイル" in output


def test_experience_profile_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["experience", "profile", "rag", "--config", str(config_path)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 体验画像" in output


def test_experience_profile_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "experience",
            "profile",
            "rag",
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 体験プロファイル" in output
