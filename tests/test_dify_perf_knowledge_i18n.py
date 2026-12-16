import json

import pytest

from inferdoctor import cli
from inferdoctor.cli import main
from inferdoctor.core.dify import render_dify_knowledge, render_dify_perf


def _perf_rich():
    return {
        "schema_version": "inferdoctor.dify.perf.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "endpoint": "http://127.0.0.1:5001/v1",
        "app_mode": "advanced-chat",
        "successful_runs": 3,
        "failed_runs": 1,
        "metrics": {"ttft_seconds": 0.42, "total_latency_seconds": 1.87},
        "experience_read": {"category": "READY", "reason": "First visible text arrived quickly."},
        "errors": ["run 2 timed out"],
    }


def _perf_min():
    return {
        "schema_version": "inferdoctor.dify.perf.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "endpoint": "http://127.0.0.1:5001/v1",
        "app_mode": None,
        "successful_runs": 0,
        "failed_runs": 0,
        "metrics": {},
        "experience_read": {"category": "UNKNOWN", "reason": "No successful runs."},
        "errors": [],
    }


def _knowledge_rich():
    return {
        "schema_version": "inferdoctor.dify.knowledge.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "status": "PASS",
        "endpoint": "http://127.0.0.1:5001/v1",
        "dataset_id_present": True,
        "result_count": 4,
        "score_min": 0.51,
        "score_max": 0.93,
        "retrieval_latency_seconds": 0.123,
        "content_retained": True,
        "content_preview": ["chunk text"],
        "warnings": ["Retrieved content preview was shown because --show-content was used."],
        "errors": ["one chunk failed scoring"],
    }


def _knowledge_min():
    return {
        "schema_version": "inferdoctor.dify.knowledge.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "status": "FAIL",
        "endpoint": "http://127.0.0.1:5001/v1",
        "dataset_id_present": False,
        "result_count": 0,
        "score_min": None,
        "score_max": None,
        "retrieval_latency_seconds": None,
        "content_retained": False,
        "content_preview": None,
        "warnings": [],
        "errors": [],
    }


_EXPECTED_PERF_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Performance Smoke Test",
        "=" * 57,
        "Endpoint: http://127.0.0.1:5001/v1",
        "App mode: advanced-chat",
        "Successful runs: 3",
        "Failed runs: 1",
        "Median first visible text / TTFT: 0.42",
        "Median total latency: 1.87",
        "Readiness: READY",
        "Reason: First visible text arrived quickly.",
        "",
        "Next: inferdoctor perf baseline create --report dify-perf.json --name dify-before",
        "Note: This is a smoke test, not a benchmark.",
        "",
        "Errors:",
        "- run 2 timed out",
    ]
)


_EXPECTED_PERF_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Performance Smoke Test",
        "",
        "- Endpoint: `http://127.0.0.1:5001/v1`",
        "- Successful runs: `3`",
        "- Readiness: **READY**",
    ]
)


_EXPECTED_PERF_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Performance Smoke Test",
        "=" * 57,
        "Endpoint: http://127.0.0.1:5001/v1",
        "App mode: unknown",
        "Successful runs: 0",
        "Failed runs: 0",
        "Median first visible text / TTFT: None",
        "Median total latency: None",
        "Readiness: UNKNOWN",
        "Reason: No successful runs.",
        "",
        "Next: inferdoctor perf baseline create --report dify-perf.json --name dify-before",
        "Note: This is a smoke test, not a benchmark.",
    ]
)


_EXPECTED_PERF_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Performance Smoke Test",
        "",
        "- Endpoint: `http://127.0.0.1:5001/v1`",
        "- Successful runs: `0`",
        "- Readiness: **UNKNOWN**",
    ]
)


_EXPECTED_KNOWLEDGE_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Knowledge Retrieval Check",
        "=" * 57,
        "Status: PASS",
        "Results: 4",
        "Retrieval latency: 0.123",
        "Content retained: yes",
        "",
        "Errors:",
        "- one chunk failed scoring",
        "",
        "Notes:",
        "- Retrieved content preview was shown because --show-content was used.",
    ]
)


_EXPECTED_KNOWLEDGE_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Knowledge Retrieval Check",
        "",
        "- Status: `PASS`",
        "- Results: `4`",
    ]
)


_EXPECTED_KNOWLEDGE_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Knowledge Retrieval Check",
        "=" * 57,
        "Status: FAIL",
        "Results: 0",
        "Retrieval latency: None",
        "Content retained: no",
    ]
)


_EXPECTED_KNOWLEDGE_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Knowledge Retrieval Check",
        "",
        "- Status: `FAIL`",
        "- Results: `0`",
    ]
)


def test_dify_perf_english_output_is_byte_identical(monkeypatch):
    assert render_dify_perf(_perf_rich(), "console", language="en") == _EXPECTED_PERF_RICH_CONSOLE_EN
    assert render_dify_perf(_perf_rich(), "markdown", language="en") == _EXPECTED_PERF_RICH_MARKDOWN_EN
    assert render_dify_perf(_perf_min(), "console", language="en") == _EXPECTED_PERF_MIN_CONSOLE_EN
    assert render_dify_perf(_perf_min(), "markdown", language="en") == _EXPECTED_PERF_MIN_MARKDOWN_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_perf(_perf_rich(), "console") == _EXPECTED_PERF_RICH_CONSOLE_EN
    assert render_dify_perf(_perf_rich(), "markdown") == _EXPECTED_PERF_RICH_MARKDOWN_EN


def test_dify_knowledge_english_output_is_byte_identical(monkeypatch):
    assert render_dify_knowledge(_knowledge_rich(), "console", language="en") == _EXPECTED_KNOWLEDGE_RICH_CONSOLE_EN
    assert render_dify_knowledge(_knowledge_rich(), "markdown", language="en") == _EXPECTED_KNOWLEDGE_RICH_MARKDOWN_EN
    assert render_dify_knowledge(_knowledge_min(), "console", language="en") == _EXPECTED_KNOWLEDGE_MIN_CONSOLE_EN
    assert render_dify_knowledge(_knowledge_min(), "markdown", language="en") == _EXPECTED_KNOWLEDGE_MIN_MARKDOWN_EN
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_knowledge(_knowledge_rich(), "console") == _EXPECTED_KNOWLEDGE_RICH_CONSOLE_EN
    assert render_dify_knowledge(_knowledge_rich(), "markdown") == _EXPECTED_KNOWLEDGE_RICH_MARKDOWN_EN


def test_dify_perf_json_is_byte_identical_in_every_language():
    # The report dict is a versioned machine-readable contract: the JSON
    # rendering must not depend on the requested language at all.
    for report in (_perf_rich(), _perf_min()):
        expected = json.dumps(report, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_perf(report, "json", language=language) == expected


def test_dify_knowledge_json_is_byte_identical_in_every_language():
    for result in (_knowledge_rich(), _knowledge_min()):
        expected = json.dumps(result, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_knowledge(result, "json", language=language) == expected


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 性能冒烟测试",
                "端点: http://127.0.0.1:5001/v1",
                "应用模式: advanced-chat",
                "成功运行次数: 3",
                "失败运行次数: 1",
                "首个可见文本中位数 / TTFT: 0.42",
                "总延迟中位数: 1.87",
                "就绪度: READY",
                "原因: First visible text arrived quickly.",
                "下一步: inferdoctor perf baseline create --report dify-perf.json --name dify-before",
                "注：这是冒烟测试，不是性能基准。",
                "错误：",
            ],
        ),
        (
            "ja",
            [
                "Dify パフォーマンススモークテスト",
                "エンドポイント: http://127.0.0.1:5001/v1",
                "アプリモード: advanced-chat",
                "成功回数: 3",
                "失敗回数: 1",
                "最初の表示テキスト中央値 / TTFT: 0.42",
                "合計レイテンシ中央値: 1.87",
                "準備度: READY",
                "理由: First visible text arrived quickly.",
                "次の対応: inferdoctor perf baseline create --report dify-perf.json --name dify-before",
                "注記: これはスモークテストであり、ベンチマークではありません。",
                "エラー:",
            ],
        ),
    ],
)
def test_dify_perf_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_perf(_perf_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer text stays verbatim in every language.
    assert "- run 2 timed out" in rendered


@pytest.mark.parametrize(
    "language, fallback_line",
    [
        ("zh", "应用模式: 未知"),
        ("ja", "アプリモード: 不明"),
    ],
)
def test_dify_perf_console_fallback_word_is_localized(language, fallback_line):
    rendered = render_dify_perf(_perf_min(), "console", language=language)

    assert fallback_line in rendered


@pytest.mark.parametrize(
    "language, title, endpoint_label, runs_label, readiness_label",
    [
        ("zh", "# Dify 性能冒烟测试", "- 端点: `http://127.0.0.1:5001/v1`", "- 成功运行次数: `3`", "- 就绪度: **READY**"),
        ("ja", "# Dify パフォーマンススモークテスト", "- エンドポイント: `http://127.0.0.1:5001/v1`", "- 成功回数: `3`", "- 準備度: **READY**"),
    ],
)
def test_dify_perf_markdown_frame_is_localized(language, title, endpoint_label, runs_label, readiness_label):
    rendered = render_dify_perf(_perf_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert endpoint_label in rendered
    assert runs_label in rendered
    assert readiness_label in rendered


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 知识检索检查",
                "状态: PASS",
                "结果数: 4",
                "检索延迟: 0.123",
                "保留内容: 是",
                "错误：",
                "说明：",
            ],
        ),
        (
            "ja",
            [
                "Dify ナレッジ検索チェック",
                "ステータス: PASS",
                "結果数: 4",
                "検索レイテンシ: 0.123",
                "コンテンツ保持: はい",
                "エラー:",
                "注記:",
            ],
        ),
    ],
)
def test_dify_knowledge_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_knowledge(_knowledge_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer text stays verbatim in every language.
    assert "- one chunk failed scoring" in rendered
    assert "- Retrieved content preview was shown because --show-content was used." in rendered


@pytest.mark.parametrize(
    "language, fallback_line",
    [
        ("zh", "保留内容: 否"),
        ("ja", "コンテンツ保持: いいえ"),
    ],
)
def test_dify_knowledge_console_fallback_word_is_localized(language, fallback_line):
    rendered = render_dify_knowledge(_knowledge_min(), "console", language=language)

    assert fallback_line in rendered


@pytest.mark.parametrize(
    "language, title, status_label, results_label",
    [
        ("zh", "# Dify 知识检索检查", "- 状态: `PASS`", "- 结果数: `4`"),
        ("ja", "# Dify ナレッジ検索チェック", "- ステータス: `PASS`", "- 結果数: `4`"),
    ],
)
def test_dify_knowledge_markdown_frame_is_localized(language, title, status_label, results_label):
    rendered = render_dify_knowledge(_knowledge_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert status_label in rendered
    assert results_label in rendered


@pytest.mark.parametrize(
    "locale, perf_title, knowledge_title",
    [
        ("zh_CN.UTF-8", "Dify 性能冒烟测试", "Dify 知识检索检查"),
        ("ja_JP.UTF-8", "Dify パフォーマンススモークテスト", "Dify ナレッジ検索チェック"),
    ],
)
def test_dify_perf_knowledge_auto_language_follows_locale(monkeypatch, locale, perf_title, knowledge_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_dify_perf(_perf_rich(), "console", language="auto").startswith(perf_title)
    assert render_dify_knowledge(_knowledge_rich(), "console", language="auto").startswith(knowledge_title)


def _patch_perf(monkeypatch):
    monkeypatch.setattr(cli, "run_dify_perf", lambda config, **kwargs: _perf_rich())


def _patch_knowledge(monkeypatch):
    monkeypatch.setattr(cli, "run_dify_knowledge_check", lambda config, **kwargs: _knowledge_rich())


def test_dify_perf_cli_accepts_language_flag(monkeypatch, capsys):
    _patch_perf(monkeypatch)

    exit_code = main(["dify", "perf", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 性能冒烟测试" in output
    # Data-layer text stays verbatim.
    assert "First visible text arrived quickly." in output


def test_dify_perf_cli_accepts_global_language_flag(monkeypatch, capsys):
    _patch_perf(monkeypatch)

    exit_code = main(["--language", "ja", "dify", "perf"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify パフォーマンススモークテスト" in output


def test_dify_perf_cli_uses_config_language(monkeypatch, tmp_path, capsys):
    _patch_perf(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "perf", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 性能冒烟测试" in output


def test_dify_perf_cli_language_flag_overrides_config(monkeypatch, tmp_path, capsys):
    _patch_perf(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "perf", "--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify パフォーマンススモークテスト" in output


def test_dify_knowledge_cli_accepts_language_flag(monkeypatch, capsys):
    _patch_knowledge(monkeypatch)

    exit_code = main(["dify", "knowledge", "check", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 知识检索检查" in output
    # Data-layer text stays verbatim.
    assert "one chunk failed scoring" in output


def test_dify_knowledge_cli_accepts_global_language_flag(monkeypatch, capsys):
    _patch_knowledge(monkeypatch)

    exit_code = main(["--language", "ja", "dify", "knowledge", "check"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify ナレッジ検索チェック" in output


def test_dify_knowledge_cli_uses_config_language(monkeypatch, tmp_path, capsys):
    _patch_knowledge(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "knowledge", "check", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 知识检索检查" in output


def test_dify_knowledge_cli_language_flag_overrides_config(monkeypatch, tmp_path, capsys):
    _patch_knowledge(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "knowledge", "check", "--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify ナレッジ検索チェック" in output


@pytest.mark.parametrize(
    "argv",
    [
        ["--language", "zh", "dify", "optimize"],
        ["--language", "zh", "dify", "template", "list"],
        ["--language", "zh", "dify", "trace", "capture", "--query", "q", "--output", "out.json"],
    ],
)
def test_dify_remaining_commands_still_reject_language(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        main(argv)

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
