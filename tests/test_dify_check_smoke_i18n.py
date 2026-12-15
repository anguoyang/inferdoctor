import json

import pytest

from inferdoctor import cli
from inferdoctor.cli import main
from inferdoctor.core.dify import export_dify_template, render_dify_check, render_dify_smoke


def _check_rich():
    return {
        "schema_version": "inferdoctor.dify.check.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "endpoint": "http://127.0.0.1:5001/v1",
        "endpoint_category": "local",
        "endpoint_allowed": True,
        "authenticated": True,
        "app_info": {"name": "Demo App", "mode": "advanced-chat"},
        "app_mode": "advanced-chat",
        "supported_operations": ["check", "smoke", "perf", "optimize"],
        "status": "PASS",
        "warnings": ["Application API inspection skipped because DIFY_APP_API_KEY is not set."],
        "errors": ["Connection refused by the app endpoint."],
    }


def _check_min():
    return {
        "schema_version": "inferdoctor.dify.check.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "endpoint": "http://127.0.0.1:5001/v1",
        "endpoint_category": "local",
        "endpoint_allowed": True,
        "authenticated": False,
        "app_info": {"name": None},
        "app_mode": None,
        "supported_operations": [],
        "status": "WARN",
        "warnings": [],
        "errors": [],
    }


def _smoke_rich():
    return {
        "schema_version": "inferdoctor.dify.smoke.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "mode": "live-app-api",
        "status": "WARN",
        "endpoint": "http://127.0.0.1:5001/v1",
        "app_mode": "advanced-chat",
        "request_sent": True,
        "metrics": {
            "ttft_seconds": 0.8,
            "total_latency_seconds": 2.4,
            "event_count": 3,
            "completion_status": "completed",
        },
        "warnings": ["Answer content is suppressed by default."],
        "errors": ["One node timed out."],
    }


def _smoke_min():
    return {
        "schema_version": "inferdoctor.dify.smoke.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "mode": None,
        "status": "FAIL",
        "endpoint": None,
        "app_mode": None,
        "request_sent": False,
        "metrics": {},
        "warnings": [],
        "errors": [],
    }


_EXPECTED_CHECK_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Application Check",
        "=" * 57,
        "Status: PASS",
        "Endpoint: http://127.0.0.1:5001/v1",
        "Endpoint class: local",
        "Authenticated: yes",
        "App mode: advanced-chat",
        "Supported operations: check, smoke, perf, optimize",
        "App: Demo App",
        "",
        "Errors:",
        "- Connection refused by the app endpoint.",
        "",
        "Warnings:",
        "- Application API inspection skipped because DIFY_APP_API_KEY is not set.",
        "",
        "Next: inferdoctor dify template export local-private-rag --output ./dify-rag",
    ]
)


_EXPECTED_CHECK_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Check",
        "",
        "- Status: `PASS`",
        "- Endpoint: `http://127.0.0.1:5001/v1`",
        "- App mode: `advanced-chat`",
    ]
)


_EXPECTED_CHECK_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Application Check",
        "=" * 57,
        "Status: WARN",
        "Endpoint: http://127.0.0.1:5001/v1",
        "Endpoint class: local",
        "Authenticated: no",
        "App mode: unknown",
        "Supported operations: check only",
        "App: unnamed",
        "",
        "Next: inferdoctor dify template export local-private-rag --output ./dify-rag",
    ]
)


_EXPECTED_CHECK_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Check",
        "",
        "- Status: `WARN`",
        "- Endpoint: `http://127.0.0.1:5001/v1`",
        "- App mode: `unknown`",
    ]
)


_EXPECTED_SMOKE_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Smoke Test",
        "=" * 57,
        "Status: WARN",
        "Mode: live-app-api",
        "Request sent: yes",
        "App mode: advanced-chat",
        "First visible text / TTFT: 0.8",
        "Total latency: 2.4",
        "Events: 3",
        "Completion: completed",
        "",
        "Errors:",
        "- One node timed out.",
        "",
        "Notes:",
        "- Answer content is suppressed by default.",
        "",
        "Note: This is a bounded smoke test, not a benchmark.",
    ]
)


_EXPECTED_SMOKE_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Smoke Test",
        "",
        "- Status: `WARN`",
        "- Mode: `live-app-api`",
        "- Request sent: `True`",
    ]
)


_EXPECTED_SMOKE_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Smoke Test",
        "=" * 57,
        "Status: FAIL",
        "Mode: unknown",
        "Request sent: no",
        "App mode: unknown",
        "First visible text / TTFT: None",
        "Total latency: None",
        "Events: 0",
        "Completion: unknown",
        "",
        "Note: This is a bounded smoke test, not a benchmark.",
    ]
)


_EXPECTED_SMOKE_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Smoke Test",
        "",
        "- Status: `FAIL`",
        "- Mode: `unknown`",
        "- Request sent: `False`",
    ]
)


def test_dify_check_english_output_is_byte_identical(monkeypatch):
    assert render_dify_check(_check_rich(), "console", language="en") == _EXPECTED_CHECK_RICH_CONSOLE_EN
    assert render_dify_check(_check_rich(), "markdown", language="en") == _EXPECTED_CHECK_RICH_MARKDOWN_EN
    assert render_dify_check(_check_min(), "console", language="en") == _EXPECTED_CHECK_MIN_CONSOLE_EN
    assert render_dify_check(_check_min(), "markdown", language="en") == _EXPECTED_CHECK_MIN_MARKDOWN_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_check(_check_rich(), "console") == _EXPECTED_CHECK_RICH_CONSOLE_EN
    assert render_dify_check(_check_rich(), "markdown") == _EXPECTED_CHECK_RICH_MARKDOWN_EN


def test_dify_smoke_english_output_is_byte_identical(monkeypatch):
    assert render_dify_smoke(_smoke_rich(), "console", language="en") == _EXPECTED_SMOKE_RICH_CONSOLE_EN
    assert render_dify_smoke(_smoke_rich(), "markdown", language="en") == _EXPECTED_SMOKE_RICH_MARKDOWN_EN
    assert render_dify_smoke(_smoke_min(), "console", language="en") == _EXPECTED_SMOKE_MIN_CONSOLE_EN
    assert render_dify_smoke(_smoke_min(), "markdown", language="en") == _EXPECTED_SMOKE_MIN_MARKDOWN_EN
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_smoke(_smoke_rich(), "console") == _EXPECTED_SMOKE_RICH_CONSOLE_EN
    assert render_dify_smoke(_smoke_rich(), "markdown") == _EXPECTED_SMOKE_RICH_MARKDOWN_EN


def test_dify_check_json_is_byte_identical_in_every_language():
    # The result dict is a versioned machine-readable contract: the JSON
    # rendering must not depend on the requested language at all.
    for result in (_check_rich(), _check_min()):
        expected = json.dumps(result, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_check(result, "json", language=language) == expected


def test_dify_smoke_json_is_byte_identical_in_every_language():
    for result in (_smoke_rich(), _smoke_min()):
        expected = json.dumps(result, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_smoke(result, "json", language=language) == expected


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 应用检查",
                "状态: PASS",
                "端点: http://127.0.0.1:5001/v1",
                "端点类别: local",
                "认证: 是",
                "应用模式: advanced-chat",
                "支持的操作: check, smoke, perf, optimize",
                "应用: Demo App",
                "错误：",
                "警告：",
                "下一步: inferdoctor dify template export local-private-rag --output ./dify-rag",
            ],
        ),
        (
            "ja",
            [
                "Dify アプリチェック",
                "ステータス: PASS",
                "エンドポイント: http://127.0.0.1:5001/v1",
                "エンドポイント種別: local",
                "認証: はい",
                "アプリモード: advanced-chat",
                "対応操作: check, smoke, perf, optimize",
                "アプリ: Demo App",
                "エラー:",
                "警告:",
                "次の対応: inferdoctor dify template export local-private-rag --output ./dify-rag",
            ],
        ),
    ],
)
def test_dify_check_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_check(_check_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer text stays verbatim in every language.
    assert "- Connection refused by the app endpoint." in rendered
    assert "- Application API inspection skipped because DIFY_APP_API_KEY is not set." in rendered


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        ("zh", ["认证: 否", "应用模式: 未知", "支持的操作: 仅检查", "应用: 未命名"]),
        ("ja", ["認証: いいえ", "アプリモード: 不明", "対応操作: チェックのみ", "アプリ: 名称なし"]),
    ],
)
def test_dify_check_console_fallbacks_are_localized(language, expected_lines):
    rendered = render_dify_check(_check_min(), "console", language=language)

    for line in expected_lines:
        assert line in rendered


@pytest.mark.parametrize(
    "language, title, status_label, app_mode_label",
    [
        ("zh", "# Dify 检查", "- 状态: `PASS`", "- 应用模式: `advanced-chat`"),
        ("ja", "# Dify チェック", "- ステータス: `PASS`", "- アプリモード: `advanced-chat`"),
    ],
)
def test_dify_check_markdown_frame_is_localized(language, title, status_label, app_mode_label):
    rendered = render_dify_check(_check_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert status_label in rendered
    assert app_mode_label in rendered
    # The endpoint value is data and stays verbatim.
    assert "http://127.0.0.1:5001/v1" in rendered


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 冒烟测试",
                "状态: WARN",
                "模式: live-app-api",
                "已发送请求: 是",
                "应用模式: advanced-chat",
                "首个可见文本 / TTFT: 0.8",
                "总延迟: 2.4",
                "事件数: 3",
                "完成状态: completed",
                "错误：",
                "说明：",
                "注：这是有界的冒烟测试，不是性能基准。",
            ],
        ),
        (
            "ja",
            [
                "Dify スモークテスト",
                "ステータス: WARN",
                "モード: live-app-api",
                "リクエスト送信: はい",
                "アプリモード: advanced-chat",
                "最初の表示テキスト / TTFT: 0.8",
                "合計レイテンシ: 2.4",
                "イベント数: 3",
                "完了ステータス: completed",
                "エラー:",
                "注記:",
                "注記: これは範囲を限定したスモークテストであり、ベンチマークではありません。",
            ],
        ),
    ],
)
def test_dify_smoke_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_smoke(_smoke_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer text stays verbatim in every language.
    assert "- One node timed out." in rendered
    assert "- Answer content is suppressed by default." in rendered


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        ("zh", ["模式: 未知", "已发送请求: 否", "应用模式: 未知", "完成状态: 未知"]),
        ("ja", ["モード: 不明", "リクエスト送信: いいえ", "アプリモード: 不明", "完了ステータス: 不明"]),
    ],
)
def test_dify_smoke_console_fallbacks_are_localized(language, expected_lines):
    rendered = render_dify_smoke(_smoke_min(), "console", language=language)

    for line in expected_lines:
        assert line in rendered


@pytest.mark.parametrize(
    "language, title, status_label, mode_label, sent_label",
    [
        ("zh", "# Dify 冒烟测试", "- 状态: `WARN`", "- 模式: `live-app-api`", "- 已发送请求: `True`"),
        ("ja", "# Dify スモークテスト", "- ステータス: `WARN`", "- モード: `live-app-api`", "- リクエスト送信: `True`"),
    ],
)
def test_dify_smoke_markdown_frame_is_localized(language, title, status_label, mode_label, sent_label):
    rendered = render_dify_smoke(_smoke_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert status_label in rendered
    assert mode_label in rendered
    # The request_sent value is a raw data value and stays verbatim.
    assert sent_label in rendered


@pytest.mark.parametrize(
    "locale, check_title, smoke_title",
    [
        ("zh_CN.UTF-8", "Dify 应用检查", "Dify 冒烟测试"),
        ("ja_JP.UTF-8", "Dify アプリチェック", "Dify スモークテスト"),
    ],
)
def test_dify_check_smoke_auto_language_follows_locale(monkeypatch, locale, check_title, smoke_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_dify_check(_check_rich(), "console", language="auto").startswith(check_title)
    assert render_dify_smoke(_smoke_rich(), "console", language="auto").startswith(smoke_title)


def _patch_check(monkeypatch):
    monkeypatch.setattr(cli, "run_dify_check", lambda config: _check_rich())


def test_dify_check_cli_accepts_language_flag(monkeypatch, capsys):
    _patch_check(monkeypatch)

    exit_code = main(["dify", "check", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 应用检查" in output
    # Data-layer text stays verbatim.
    assert "Connection refused by the app endpoint." in output


def test_dify_check_cli_accepts_global_language_flag(monkeypatch, capsys):
    _patch_check(monkeypatch)

    exit_code = main(["--language", "ja", "dify", "check"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify アプリチェック" in output


def test_dify_check_cli_uses_config_language(monkeypatch, tmp_path, capsys):
    _patch_check(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "check", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 应用检查" in output


def test_dify_check_cli_language_flag_overrides_config(monkeypatch, tmp_path, capsys):
    _patch_check(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "check", "--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify アプリチェック" in output


def test_dify_smoke_cli_accepts_language_flag(tmp_path, capsys):
    kit = tmp_path / "kit"
    export_dify_template("local-private-rag", kit)

    exit_code = main(["dify", "smoke", "--kit", str(kit), "--dry-run", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 冒烟测试" in output
    assert "已发送请求: 否" in output
    # Data-layer text stays verbatim.
    assert "No Dify endpoint was contacted." in output


def test_dify_smoke_cli_uses_config_language(tmp_path, capsys):
    kit = tmp_path / "kit"
    export_dify_template("local-private-rag", kit)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: ja\n", encoding="utf-8")

    exit_code = main(["dify", "smoke", "--kit", str(kit), "--dry-run", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify スモークテスト" in output


@pytest.mark.parametrize(
    "argv",
    [
        ["--language", "zh", "dify", "perf"],
        ["--language", "zh", "dify", "validate", "some-kit"],
        ["--language", "zh", "dify", "template", "list"],
        ["--language", "zh", "dify", "optimize"],
        ["--language", "zh", "dify", "knowledge", "check"],
    ],
)
def test_dify_other_commands_still_reject_language(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        main(argv)

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
