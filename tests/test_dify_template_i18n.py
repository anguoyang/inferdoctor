from pathlib import Path

import pytest

from inferdoctor.cli import main
from inferdoctor.core.dify import (
    export_dify_template,
    get_dify_template,
    render_dify_template_export,
    render_dify_template_list,
    render_dify_template_show,
)


_EXPECTED_LIST_EN = "\n".join(
    [
        "InferDoctor Dify Templates",
        "=" * 57,
        "- local-private-rag: A read-only starter kit for manually importing a Dify RAG app and measuring UX safely.",
        "",
        "Next: inferdoctor dify template show local-private-rag",
    ]
)


_EXPECTED_SHOW_EN = "\n".join(
    [
        "Local / Private RAG Starter Kit for Dify",
        "=" * 57,
        "Name: local-private-rag",
        "Aliases: local-rag, private-rag",
        "Intended app mode: advanced-chat",
        "Validation level: static_compatibility_validated",
        "",
        "A read-only starter kit for manually importing a Dify RAG app and measuring UX safely.",
        "",
        "Files exported:",
        "- .env.example",
        "- README.md",
        "- dify_app.yaml",
        "- experience_profile.yaml",
        "- manifest.yaml",
        "- optimization_notes.md",
        "- performance_guidance.yaml",
        "- preflight.yaml",
        "- sample_docs/return_policy.md",
        "- smoke_cases.yaml",
        "",
        "Export: inferdoctor dify template export local-private-rag --output ./dify-local-private-rag",
    ]
)


def _export_render(language="en"):
    return render_dify_template_export(
        "local-private-rag",
        "./dify-local-private-rag",
        [Path("a.yaml"), Path("b.yaml")],
        language=language,
    )


_EXPECTED_EXPORT_EN = "\n".join(
    [
        "Dify template exported",
        "=" * 57,
        "Template: local-private-rag",
        "Output: ./dify-local-private-rag",
        "Files written: 2",
        "Validation level: package-structure and static DSL checks only",
        "",
        "Next steps:",
        "1. inferdoctor dify validate ./dify-local-private-rag",
        "2. inferdoctor dify smoke --kit ./dify-local-private-rag --dry-run",
        "3. Manually review and import dify_app.yaml into Dify.",
    ]
)


def test_dify_template_english_output_is_byte_identical(monkeypatch):
    assert render_dify_template_list(language="en") == _EXPECTED_LIST_EN
    assert render_dify_template_show("local-private-rag", language="en") == _EXPECTED_SHOW_EN
    assert _export_render("en") == _EXPECTED_EXPORT_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_template_list() == _EXPECTED_LIST_EN
    assert render_dify_template_show("local-private-rag") == _EXPECTED_SHOW_EN
    assert render_dify_template_export(
        "local-private-rag", "./dify-local-private-rag", [Path("a.yaml"), Path("b.yaml")]
    ) == _EXPECTED_EXPORT_EN


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "InferDoctor Dify 模板",
                # Data-layer description stays verbatim.
                "- local-private-rag: A read-only starter kit for manually importing a Dify RAG app and measuring UX safely.",
                "下一步: inferdoctor dify template show local-private-rag",
            ],
        ),
        (
            "ja",
            [
                "InferDoctor Dify テンプレート",
                "- local-private-rag: A read-only starter kit for manually importing a Dify RAG app and measuring UX safely.",
                "次の対応: inferdoctor dify template show local-private-rag",
            ],
        ),
    ],
)
def test_dify_template_list_frame_is_localized(language, expected_lines):
    rendered = render_dify_template_list(language=language)

    for line in expected_lines:
        assert line in rendered


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "名称: local-private-rag",
                "别名: local-rag, private-rag",
                "预期应用模式: advanced-chat",
                "验证级别: static_compatibility_validated",
                "导出的文件：",
                "导出: inferdoctor dify template export local-private-rag --output ./dify-local-private-rag",
            ],
        ),
        (
            "ja",
            [
                "名前: local-private-rag",
                "エイリアス: local-rag, private-rag",
                "想定アプリモード: advanced-chat",
                "検証レベル: static_compatibility_validated",
                "エクスポートされるファイル:",
                "エクスポート: inferdoctor dify template export local-private-rag --output ./dify-local-private-rag",
            ],
        ),
    ],
)
def test_dify_template_show_frame_is_localized(language, expected_lines):
    rendered = render_dify_template_show("local-private-rag", language=language)

    for line in expected_lines:
        assert line in rendered
    # Data-layer title, description, and file paths stay verbatim.
    assert rendered.splitlines()[0] == "Local / Private RAG Starter Kit for Dify"
    assert "A read-only starter kit for manually importing a Dify RAG app and measuring UX safely." in rendered
    assert "- dify_app.yaml" in rendered


def test_dify_template_show_localizes_the_none_fallback(monkeypatch):
    template = {
        "name": "local-private-rag",
        "aliases": [],
        "title": "Local / Private RAG Starter Kit for Dify",
        "description": "A read-only starter kit.",
        "app_mode": "advanced-chat",
        "validation_level": "static_compatibility_validated",
        "files": {"dify_app.yaml": "yaml"},
    }
    monkeypatch.setattr(
        "inferdoctor.core.dify.get_dify_template", lambda name: template
    )

    assert "别名: 无" in render_dify_template_show("local-private-rag", language="zh")
    assert "Aliases: none" in render_dify_template_show("local-private-rag", language="en")


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 模板已导出",
                "模板: local-private-rag",
                "输出目录: ./dify-local-private-rag",
                "写入文件数: 2",
                "验证级别：仅包结构与静态 DSL 检查",
                "后续步骤：",
                # Follow-up commands stay literal in every language.
                "1. inferdoctor dify validate ./dify-local-private-rag",
                "2. inferdoctor dify smoke --kit ./dify-local-private-rag --dry-run",
                "3. 手动检查后将 dify_app.yaml 导入 Dify。",
            ],
        ),
        (
            "ja",
            [
                "Dify テンプレートをエクスポートしました",
                "テンプレート: local-private-rag",
                "出力先: ./dify-local-private-rag",
                "書き込んだファイル数: 2",
                "検証レベル: パッケージ構造と静的 DSL チェックのみ",
                "次のステップ:",
                "1. inferdoctor dify validate ./dify-local-private-rag",
                "2. inferdoctor dify smoke --kit ./dify-local-private-rag --dry-run",
                "3. 内容を確認し、dify_app.yaml を Dify にインポートしてください。",
            ],
        ),
    ],
)
def test_dify_template_export_frame_is_localized(language, expected_lines):
    rendered = _export_render(language)

    for line in expected_lines:
        assert line in rendered


@pytest.mark.parametrize(
    "locale, title",
    [
        ("zh_CN.UTF-8", "InferDoctor Dify 模板"),
        ("ja_JP.UTF-8", "InferDoctor Dify テンプレート"),
    ],
)
def test_dify_template_auto_language_follows_locale(monkeypatch, locale, title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_dify_template_list(language="auto").startswith(title)


def test_dify_template_exported_kit_files_are_language_neutral(tmp_path):
    # The exported kit files are data-exchange artifacts for Dify import:
    # their bytes must be exactly the template payload in every language.
    expected = get_dify_template("local-private-rag")["files"]
    for label, extra in (("en", []), ("zh", ["--language", "zh"]), ("ja", ["--language", "ja"])):
        root = tmp_path / label
        exit_code = main(
            ["dify", "template", "export", "local-private-rag", "--output", str(root)] + extra
        )
        assert exit_code == 0
        for relative, content in expected.items():
            assert (root / relative).read_text(encoding="utf-8") == content


def test_dify_template_cli_accepts_language_flag(capsys):
    exit_code = main(["dify", "template", "list", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor Dify 模板" in output
    # Data-layer description stays verbatim.
    assert "A read-only starter kit for manually importing a Dify RAG app" in output


def test_dify_template_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "dify", "template", "show", "local-private-rag"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "名前: local-private-rag" in output


def test_dify_template_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "template", "list", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor Dify 模板" in output


def test_dify_template_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["dify", "template", "list", "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor Dify テンプレート" in output


def test_dify_template_cli_export_frame_is_localized(tmp_path, capsys):
    root = tmp_path / "kit"

    exit_code = main(
        ["dify", "template", "export", "local-private-rag", "--output", str(root), "--language", "zh"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 模板已导出" in output
    assert "模板: local-private-rag" in output
    written = export_dify_template("local-private-rag", tmp_path / "again")
    assert len(written) == len(get_dify_template("local-private-rag")["files"])


def test_dify_trace_still_rejects_language(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--language", "zh", "dify", "trace", "capture", "--query", "q", "--output", "out.json"])

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
