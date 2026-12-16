import pytest

from inferdoctor.cli import main
from inferdoctor.core.template_validation import (
    render_template_smoke_test,
    render_template_validation,
    smoke_test_template_project,
    validate_template_project,
)
from inferdoctor.core.templates import create_template_project


@pytest.fixture
def project(tmp_path):
    create_template_project("customer-service", str(tmp_path))
    return tmp_path


def test_template_validation_english_frame_is_unchanged(project, monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    report = validate_template_project(str(project))

    rendered = render_template_validation(report, language="en")
    assert rendered == render_template_validation(report)

    lines = rendered.splitlines()
    assert lines[0] == "InferDoctor Template Validation"
    assert lines[2] == "Path: {0}".format(project)
    assert lines[3] == "Detected template: customer-service"
    assert lines[4] == "Overall status: PASS"
    assert lines[5] == "Project Readiness: 100 / 100 (heuristic)"
    assert "Checks:" in rendered
    assert "Top fixes:" in rendered
    assert "  1. No fixes needed. Configure .env if you want to use a different local endpoint." in rendered
    assert "Next commands to try:" in rendered
    assert "Supported layouts: customer-service, restaurant-ordering, local-doc-qa." in rendered
    assert "This validation is read-only. It does not install dependencies, call endpoints, or run inference." in rendered


@pytest.mark.parametrize(
    "language, title, detected_line, checks_label, no_fixes_line, layouts_line",
    [
        (
            "zh",
            "InferDoctor 模板验证",
            "检测到的模板：customer-service",
            "检查项：",
            "  1. 无需修复。如需使用其他本地端点，请配置 .env。",
            "支持的布局：customer-service、restaurant-ordering、local-doc-qa。",
        ),
        (
            "ja",
            "InferDoctor テンプレート検証",
            "検出されたテンプレート: customer-service",
            "チェック:",
            "  1. 修正は不要です。別のローカルエンドポイントを使う場合は .env を設定してください。",
            "対応レイアウト: customer-service、restaurant-ordering、local-doc-qa。",
        ),
    ],
)
def test_template_validation_localization_and_data_preservation(
    project, language, title, detected_line, checks_label, no_fixes_line, layouts_line
):
    report = validate_template_project(str(project))

    rendered = render_template_validation(report, language=language)

    assert rendered.startswith(title)
    assert detected_line in rendered
    assert checks_label in rendered
    assert no_fixes_line in rendered
    assert layouts_line in rendered
    # Item names stay verbatim; summaries are data-layer text and are now
    # resolved in the requested language at render time (issue #5 slice 9).
    assert "secret scan" in rendered
    assert "No obvious secrets found in text files." not in rendered
    assert {
        "zh": "文本文件中未发现明显的密钥。",
        "ja": "テキストファイルに明らかな秘密情報は見つかりませんでした。",
    }[language] in rendered
    # Status values stay language-neutral, commands stay literal.
    assert "PASS" in rendered
    assert "python app.py --dry-run" in rendered
    assert "inferdoctor template smoke-test {0}".format(project) in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 模板验证"),
        ("ja_JP.UTF-8", "InferDoctor テンプレート検証"),
    ],
)
def test_template_validation_auto_language_follows_locale(project, monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)
    report = validate_template_project(str(project))

    rendered = render_template_validation(report)

    assert rendered.startswith(expected_title)


def test_template_smoke_english_frame_is_unchanged(project):
    report = smoke_test_template_project(str(project))

    rendered = render_template_smoke_test(report, language="en")

    lines = rendered.splitlines()
    assert lines[0] == "InferDoctor Template Smoke Test"
    assert lines[2] == "Path: {0}".format(project)
    assert lines[4] == "Overall status: PASS"
    assert "Safe commands:" in rendered
    assert "    Command: python app.py --help" in rendered
    assert "Top fixes:" in rendered
    assert "  1. No smoke-test fixes needed. Configure .env when you are ready to use a live endpoint." in rendered
    assert "Next steps:" in rendered
    assert "Smoke tests are read-only. They do not install dependencies, start services, call endpoints, or run model inference." in rendered


@pytest.mark.parametrize(
    "language, title, safe_label, command_prefix, next_steps_label, readonly_fragment",
    [
        (
            "zh",
            "InferDoctor 模板冒烟测试",
            "安全命令：",
            "    命令：python app.py --help",
            "后续步骤：",
            "不会安装依赖",
        ),
        (
            "ja",
            "InferDoctor テンプレートスモークテスト",
            "安全なコマンド:",
            "    コマンド: python app.py --help",
            "次のステップ:",
            "依存関係のインストール",
        ),
    ],
)
def test_template_smoke_localization_and_data_preservation(
    project, language, title, safe_label, command_prefix, next_steps_label, readonly_fragment
):
    report = smoke_test_template_project(str(project))

    rendered = render_template_smoke_test(report, language=language)

    assert rendered.startswith(title)
    assert safe_label in rendered
    # Command text itself stays literal; only the frame label is localized.
    assert command_prefix in rendered
    assert next_steps_label in rendered
    assert readonly_fragment in rendered
    # Item summaries are data-layer text and are now resolved in the
    # requested language at render time (issue #5 slice 9).
    assert "Command completed without contacting an endpoint." not in rendered
    assert {
        "zh": "命令已完成，未联系任何端点。",
        "ja": "コマンドが完了しました。エンドポイントへの接続は行われていません。",
    }[language] in rendered
    assert "PASS" in rendered


def test_template_validate_cli_accepts_language_flag(project, capsys):
    exit_code = main(["template", "validate", str(project), "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 模板验证" in output
    assert "检查项：" in output


def test_template_validate_cli_accepts_global_language_flag(project, capsys):
    exit_code = main(["--language", "ja", "template", "validate", str(project)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor テンプレート検証" in output


def test_template_validate_cli_uses_config_language(project, tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["template", "validate", str(project), "--config", str(config_path)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 模板验证" in output


def test_template_validate_cli_language_flag_overrides_config(project, tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "template",
            "validate",
            str(project),
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor テンプレート検証" in output


def test_template_smoke_cli_accepts_language_flag(project, capsys):
    exit_code = main(["template", "smoke-test", str(project), "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 模板冒烟测试" in output
    assert "安全命令：" in output
