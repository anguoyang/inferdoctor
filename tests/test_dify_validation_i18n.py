import json

import pytest

from inferdoctor import cli
from inferdoctor.cli import main
from inferdoctor.core.dify import export_dify_template, render_dify_validation, validate_dify_kit


def _validation_rich():
    return {
        "schema_version": "inferdoctor.dify.validation.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "path": "/tmp/demo-kit",
        "status": "WARN",
        "readiness_score": 83,
        "validation_level": "current_dify_structural_compatibility_validated",
        "checks": [
            {"status": "PASS", "item": "file:manifest.yaml", "detail": "required kit file"},
            {"status": "FAIL", "item": "secret scan", "detail": "Possible API key in README.md"},
            {"status": "WARN", "item": "unresolved configuration", "detail": "Variable MODEL_NAME has no default"},
        ],
        "top_fixes": ["Fix secret scan: Possible API key in README.md"],
        "warnings": ["Variable MODEL_NAME has no default"],
    }


def _validation_min():
    return {
        "schema_version": "inferdoctor.dify.validation.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "path": "/tmp/empty-kit",
        "status": "PASS",
        "readiness_score": 100,
        "validation_level": "package_structure_validated",
        "checks": [],
        "top_fixes": ["No release-blocking kit issues found by offline validation."],
        "warnings": [],
    }


_EXPECTED_VALIDATION_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Kit Validation",
        "=" * 57,
        "Status: WARN",
        "Readiness: 83 / 100",
        "Validation level: current_dify_structural_compatibility_validated",
        "",
        "Checks:",
        "- PASS  file:manifest.yaml: required kit file",
        "- FAIL  secret scan: Possible API key in README.md",
        "- WARN  unresolved configuration: Variable MODEL_NAME has no default",
        "",
        "Top fixes:",
        "- Fix secret scan: Possible API key in README.md",
        "",
        "Note: Offline validation does not prove live import into Dify.",
    ]
)


_EXPECTED_VALIDATION_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Kit Validation",
        "",
        "- Status: `WARN`",
        "- Readiness: `83/100`",
        "",
        "## Checks",
        "- `PASS` file:manifest.yaml: required kit file",
        "- `FAIL` secret scan: Possible API key in README.md",
        "- `WARN` unresolved configuration: Variable MODEL_NAME has no default",
    ]
)


_EXPECTED_VALIDATION_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Kit Validation",
        "=" * 57,
        "Status: PASS",
        "Readiness: 100 / 100",
        "Validation level: package_structure_validated",
        "",
        "Checks:",
        "",
        "Top fixes:",
        "- No release-blocking kit issues found by offline validation.",
        "",
        "Note: Offline validation does not prove live import into Dify.",
    ]
)


_EXPECTED_VALIDATION_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Kit Validation",
        "",
        "- Status: `PASS`",
        "- Readiness: `100/100`",
        "",
        "## Checks",
    ]
)


def test_dify_validation_english_output_is_byte_identical(monkeypatch):
    assert render_dify_validation(_validation_rich(), "console", language="en") == _EXPECTED_VALIDATION_RICH_CONSOLE_EN
    assert render_dify_validation(_validation_rich(), "markdown", language="en") == _EXPECTED_VALIDATION_RICH_MARKDOWN_EN
    assert render_dify_validation(_validation_min(), "console", language="en") == _EXPECTED_VALIDATION_MIN_CONSOLE_EN
    assert render_dify_validation(_validation_min(), "markdown", language="en") == _EXPECTED_VALIDATION_MIN_MARKDOWN_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_validation(_validation_rich(), "console") == _EXPECTED_VALIDATION_RICH_CONSOLE_EN
    assert render_dify_validation(_validation_rich(), "markdown") == _EXPECTED_VALIDATION_RICH_MARKDOWN_EN


def test_dify_validation_json_is_byte_identical_in_every_language():
    # The result dict is a versioned machine-readable contract: the JSON
    # rendering must not depend on the requested language at all.
    for result in (_validation_rich(), _validation_min()):
        expected = json.dumps(result, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_validation(result, "json", language=language) == expected


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 套件验证",
                "状态: WARN",
                "就绪度: 83 / 100",
                "验证级别: current_dify_structural_compatibility_validated",
                "检查：",
                "首要修复：",
                "注：离线验证不能证明可成功导入 Dify。",
            ],
        ),
        (
            "ja",
            [
                "Dify キット検証",
                "ステータス: WARN",
                "準備度: 83 / 100",
                "検証レベル: current_dify_structural_compatibility_validated",
                "チェック:",
                "優先修正:",
                "注記: オフライン検証は、Dify へ実際にインポートできることを証明するものではありません。",
            ],
        ),
    ],
)
def test_dify_validation_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_validation(_validation_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer text stays verbatim in every language.
    assert "- PASS  file:manifest.yaml: required kit file" in rendered
    assert "- FAIL  secret scan: Possible API key in README.md" in rendered
    assert "- WARN  unresolved configuration: Variable MODEL_NAME has no default" in rendered
    assert "- Fix secret scan: Possible API key in README.md" in rendered


@pytest.mark.parametrize(
    "language, title, status_label, readiness_label, checks_heading",
    [
        ("zh", "# Dify 套件验证", "- 状态: `WARN`", "- 就绪度: `83/100`", "## 检查"),
        ("ja", "# Dify キット検証", "- ステータス: `WARN`", "- 準備度: `83/100`", "## チェック"),
    ],
)
def test_dify_validation_markdown_frame_is_localized(language, title, status_label, readiness_label, checks_heading):
    rendered = render_dify_validation(_validation_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert status_label in rendered
    assert readiness_label in rendered
    assert checks_heading in rendered
    # Check items and details are data and stay verbatim.
    assert "- `FAIL` secret scan: Possible API key in README.md" in rendered


@pytest.mark.parametrize(
    "locale, title",
    [
        ("zh_CN.UTF-8", "Dify 套件验证"),
        ("ja_JP.UTF-8", "Dify キット検証"),
    ],
)
def test_dify_validation_auto_language_follows_locale(monkeypatch, locale, title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_dify_validation(_validation_rich(), "console", language="auto").startswith(title)


def _patch_validate(monkeypatch):
    monkeypatch.setattr(cli, "validate_dify_kit", lambda path: _validation_rich())


def test_dify_validate_cli_accepts_language_flag(monkeypatch, capsys):
    _patch_validate(monkeypatch)

    exit_code = main(["dify", "validate", "some-kit", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 套件验证" in output
    # Data-layer text stays verbatim.
    assert "Possible API key in README.md" in output


def test_dify_validate_cli_accepts_global_language_flag(monkeypatch, capsys):
    _patch_validate(monkeypatch)

    exit_code = main(["--language", "ja", "dify", "validate", "some-kit"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify キット検証" in output


def test_dify_validate_cli_uses_config_language(monkeypatch, tmp_path, capsys):
    _patch_validate(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "validate", "some-kit", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 套件验证" in output


def test_dify_validate_cli_language_flag_overrides_config(monkeypatch, tmp_path, capsys):
    _patch_validate(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "validate", "some-kit", "--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify キット検証" in output


def test_dify_validate_cli_end_to_end_localizes_frame(tmp_path, capsys):
    kit = tmp_path / "kit"
    export_dify_template("local-private-rag", kit)
    expected = validate_dify_kit(kit)

    exit_code = main(["dify", "validate", str(kit), "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == (1 if expected["status"] == "FAIL" else 0)
    assert "Dify 套件验证" in output
    assert "状态: {0}".format(expected["status"]) in output
