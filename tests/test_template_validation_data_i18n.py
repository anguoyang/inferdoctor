"""Data-layer i18n for template validation (issue #5, slice 9).

Contract (hub ruling CLAUDE-20261216-OSS-03): generators keep the
original English summary/fix/detail text in the result objects and
attach a stable message key + interpolation args; only the console /
Markdown renderers resolve the key in the requested language. JSON and
other machine-readable renderings stay language-neutral, unknown keys
fall back to the stored English text, and passthrough content (command
output, secret-scan findings) is never localized.
"""

import copy
import dataclasses
import json

import pytest

from inferdoctor.core.dify import export_dify_template, render_dify_validation, validate_dify_kit
from inferdoctor.core.template_validation import (
    TemplateSmokeItem,
    TemplateSmokeReport,
    TemplateValidationItem,
    TemplateValidationReport,
    render_template_smoke_test,
    render_template_validation,
    smoke_test_template_project,
    validate_template_project,
)
from inferdoctor.core.templates import create_template_project
from inferdoctor.i18n import TRANSLATIONS, translate_message


@pytest.fixture
def project(tmp_path):
    create_template_project("customer-service", str(tmp_path))
    return tmp_path


def test_new_data_keys_are_aligned_across_languages():
    en, zh, ja = (set(TRANSLATIONS[language]) for language in ("en", "zh", "ja"))
    assert en == zh == ja
    new_keys = [key for key in en if "_data_" in key and ("template_validation" in key or "dify_validation" in key)]
    assert len(new_keys) == 56
    for key in new_keys:
        assert TRANSLATIONS["zh"][key] != TRANSLATIONS["en"][key]
        assert TRANSLATIONS["ja"][key] != TRANSLATIONS["en"][key]


def test_translate_message_resolution_rules():
    assert translate_message("", "zh", {}, fallback="English text") == "English text"
    assert translate_message("no_such_key_anywhere", "zh", {}, fallback="English text") == "English text"
    assert translate_message("template_validation_data_dir_missing", "zh", {}, fallback="unused") == "目录不存在。"
    assert translate_message("template_validation_data_dir_missing", "en", {}, fallback="unused") == "Directory does not exist."
    # Missing interpolation arg falls back instead of raising.
    assert translate_message("template_validation_data_missing_file", "zh", {}, fallback="Missing x.") == "Missing x."
    assert translate_message("template_validation_data_missing_file", "zh", {"relative": "a.py"}, fallback="unused") == "缺少 a.py。"


def test_validation_items_keep_english_text_and_carry_keys(project):
    report = validate_template_project(str(project))

    secret_item = next(item for item in report.items if item.name == "secret scan")
    assert secret_item.summary == "No obvious secrets found in text files."
    assert secret_item.summary_key == "template_validation_data_secrets_none"
    found_item = next(item for item in report.items if item.name == "README.md")
    assert found_item.summary == "Found README.md."
    assert found_item.summary_key == "template_validation_data_found_file"
    assert dict(found_item.summary_args) == {"relative": "README.md"}
    assert found_item.fix == "Regenerate the template or add README.md."
    assert found_item.fix_key == "template_validation_data_regen_or_add_fix"


@pytest.mark.parametrize(
    "language, secret_line, found_line",
    [
        ("zh", "文本文件中未发现明显的密钥。", "已找到 README.md。"),
        ("ja", "テキストファイルに明らかな秘密情報は見つかりませんでした。", "README.md が見つかりました。"),
    ],
)
def test_validation_summaries_localize_at_render(project, language, secret_line, found_line):
    report = validate_template_project(str(project))

    rendered = render_template_validation(report, language=language)

    assert secret_line in rendered
    assert found_line in rendered
    # Names, statuses and commands stay verbatim.
    assert "secret scan" in rendered
    assert "PASS" in rendered
    assert "python app.py --dry-run" in rendered


def test_validation_fixes_localize_at_render(tmp_path):
    create_template_project("customer-service", str(tmp_path))
    (tmp_path / "data" / "faq.md").unlink()
    report = validate_template_project(str(tmp_path))

    rendered_zh = render_template_validation(report, language="zh")
    assert "缺少 data/faq.md。" in rendered_zh
    assert "请在 data/faq.md 中添加 FAQ 内容。" in rendered_zh
    rendered_en = render_template_validation(report, language="en")
    assert "Missing data/faq.md." in rendered_en
    assert "Add FAQ content under data/faq.md." in rendered_en


def test_validation_english_rendering_is_unchanged_for_missing_dir(tmp_path):
    report = validate_template_project(str(tmp_path / "missing"))

    rendered = render_template_validation(report, language="en")

    assert "Directory does not exist." in rendered
    assert "Create a template project first." in rendered


def test_unknown_item_key_falls_back_to_english(tmp_path):
    item = TemplateValidationItem(
        "custom check",
        "WARN",
        "A one-off English summary.",
        "A one-off English fix.",
        summary_key="template_validation_data_no_such_key",
        fix_key="template_validation_data_no_such_key",
    )
    report = TemplateValidationReport(path=tmp_path, template_type="unknown", items=[item])

    for language in ("zh", "ja"):
        rendered = render_template_validation(report, language=language)
        assert "A one-off English summary." in rendered
        assert "A one-off English fix." in rendered


def test_secret_hit_summary_interpolates_unicode_filename(tmp_path):
    create_template_project("customer-service", str(tmp_path))
    (tmp_path / "秘密メモ.md").write_text("api_key = 'abcdefghijklmnopqrstuvwxyz'\n", encoding="utf-8")
    report = validate_template_project(str(tmp_path))
    secret_item = next(item for item in report.items if item.name == "secret scan")
    assert secret_item.status == "WARN"
    assert "秘密メモ.md" in secret_item.summary

    rendered = render_template_validation(report, language="zh")
    assert "在以下文件中发现疑似密钥文本：秘密メモ.md" in rendered
    assert "在分享或提交前请移除真实的密钥/令牌。" in rendered


def test_template_report_snapshot_is_language_independent(project):
    report = validate_template_project(str(project))
    before = json.dumps(dataclasses.asdict(report), sort_keys=True, default=str)

    for language in ("en", "zh", "ja"):
        render_template_validation(report, language=language)
        render_template_smoke_test(smoke_test_template_project(str(project)), language=language)

    after = json.dumps(dataclasses.asdict(report), sort_keys=True, default=str)
    assert after == before


def test_smoke_summary_and_fix_localize_at_render(project):
    report = smoke_test_template_project(str(project))

    rendered = render_template_smoke_test(report, language="ja")
    assert "コマンドが完了しました。エンドポイントへの接続は行われていません。" in rendered
    assert "    コマンド: python app.py --help" in rendered
    # Passthrough command output is never localized.
    assert all(item.output == "" or isinstance(item.output, str) for item in report.items)


def test_smoke_timeout_message_formats_number_like_english(tmp_path):
    item = TemplateSmokeItem(
        name="app help",
        status="FAIL",
        command=["python", "app.py", "--help"],
        summary="Command timed out after 2.5s.",
        fix="Check for blocking input or long-running endpoint calls.",
        summary_key="template_validation_data_smoke_timeout",
        summary_args=(("timeout", 2.5),),
        fix_key="template_validation_data_smoke_timeout_fix",
    )
    report = TemplateSmokeReport(path=tmp_path, template_type="customer-service", items=[item])

    assert "Command timed out after 2.5s." in render_template_smoke_test(report, language="en")
    assert "命令在 2.5 秒后超时。" in render_template_smoke_test(report, language="zh")
    assert "コマンドが 2.5 秒でタイムアウトしました。" in render_template_smoke_test(report, language="ja")


def test_smoke_missing_entrypoint_localizes(tmp_path):
    create_template_project("customer-service", str(tmp_path))
    (tmp_path / "app.py").unlink()
    report = smoke_test_template_project(str(tmp_path))

    rendered = render_template_smoke_test(report, language="zh")
    assert "缺少 app.py。" in rendered
    assert "请重新生成模板或恢复 app.py。" in rendered


# --- dify validate surface -------------------------------------------------


@pytest.fixture
def kit(tmp_path):
    output = tmp_path / "kit"
    export_dify_template("local-private-rag", output)
    return output


def test_dify_checks_carry_keys_and_keep_english_details(kit):
    result = validate_dify_kit(kit)

    dataset_check = next(
        check for check in result["checks"] if check["detail"].startswith("Knowledge dataset is unresolved")
    )
    assert dataset_check["detail_key"] == "dify_validation_data_dataset_unresolved"
    file_check = next(check for check in result["checks"] if check["item"] == "file:manifest.yaml")
    assert file_check["detail"] == "required kit file"
    assert file_check["detail_key"] == "dify_validation_data_required_kit_file"
    # The stored top fixes and warnings stay English.
    assert result["top_fixes"][0].startswith("Review unresolved configuration: Knowledge dataset")
    assert any(warning.startswith("Knowledge dataset is unresolved") for warning in result["warnings"])


def test_dify_json_is_deep_identical_in_every_language(kit):
    result = validate_dify_kit(kit)
    snapshot = copy.deepcopy(result)

    rendered_json = {language: render_dify_validation(result, "json", language=language) for language in ("en", "zh", "ja")}
    assert rendered_json["en"] == rendered_json["zh"] == rendered_json["ja"]
    assert json.loads(rendered_json["en"]) == snapshot
    # Rendering in any language does not mutate the result dict.
    for language in ("en", "zh", "ja"):
        render_dify_validation(result, "console", language=language)
        render_dify_validation(result, "markdown", language=language)
    assert result == snapshot


@pytest.mark.parametrize(
    "language, dataset_line, fix_line, markdown_line",
    [
        (
            "zh",
            "- WARN  unresolved configuration: 知识数据集尚未解析；导入后请选择一个 Dify 知识库。",
            "- 复查 unresolved configuration：知识数据集尚未解析；导入后请选择一个 Dify 知识库。",
            "- `WARN` unresolved configuration: 知识数据集尚未解析；导入后请选择一个 Dify 知识库。",
        ),
        (
            "ja",
            "- WARN  unresolved configuration: ナレッジデータセットが未解決です。インポート後に Dify のナレッジベースを選択してください。",
            "- 確認 unresolved configuration: ナレッジデータセットが未解決です。インポート後に Dify のナレッジベースを選択してください。",
            "- `WARN` unresolved configuration: ナレッジデータセットが未解決です。インポート後に Dify のナレッジベースを選択してください。",
        ),
    ],
)
def test_dify_details_and_top_fixes_localize_at_render(kit, language, dataset_line, fix_line, markdown_line):
    result = validate_dify_kit(kit)

    rendered = render_dify_validation(result, "console", language=language)
    assert dataset_line in rendered
    assert fix_line in rendered

    markdown = render_dify_validation(result, "markdown", language=language)
    assert markdown_line in markdown


def test_dify_structural_failures_localize(tmp_path):
    old = tmp_path / "old.yml"
    old.write_text(
        "app:\n  mode: advanced-chat\nworkflow:\n  graph:\n    nodes:\n    - id: start\n      type: start\n    edges: []\n",
        encoding="utf-8",
    )
    result = validate_dify_kit(old)

    rendered = render_dify_validation(result, "console", language="zh")
    assert "- FAIL  top-level kind: 当前 Dify 结构字段" in rendered
    assert "- 修复 top-level kind：当前 Dify 结构字段" in rendered
    rendered_en = render_dify_validation(result, "console", language="en")
    assert "- FAIL  top-level kind: current Dify structural field" in rendered_en
    assert "- Fix top-level kind: current Dify structural field" in rendered_en


def test_dify_unknown_nodes_arg_interpolates(tmp_path):
    dsl = tmp_path / "broken.yml"
    dsl.write_text(
        "app:\n  mode: advanced-chat\nworkflow:\n  graph:\n    nodes:\n      id: start\n    edges:\n"
        "      source: ghost-node\n      target: start\n",
        encoding="utf-8",
    )
    result = validate_dify_kit(dsl)
    edge_check = next(check for check in result["checks"] if check["item"] == "edge references")
    assert edge_check["detail"] == "unknown nodes: ghost-node"
    assert edge_check["detail_args"] == {"nodes": "ghost-node"}

    rendered = render_dify_validation(result, "console", language="zh")
    assert "未知节点：ghost-node" in rendered


def test_dify_keyless_dict_renders_verbatim_in_every_language():
    result = {
        "schema_version": "inferdoctor.dify.validation.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "path": "/tmp/demo-kit",
        "status": "FAIL",
        "readiness_score": 40,
        "validation_level": "yaml_parsed",
        "checks": [{"status": "FAIL", "item": "secret scan", "detail": "Possible API key in README.md"}],
        "top_fixes": ["Fix secret scan: Possible API key in README.md"],
        "warnings": [],
    }

    for language in ("zh", "ja"):
        rendered = render_dify_validation(result, "console", language=language)
        assert "- FAIL  secret scan: Possible API key in README.md" in rendered
        assert "- Fix secret scan: Possible API key in README.md" in rendered


def test_dify_no_blocking_issues_line_localizes_when_keyed():
    result = {
        "schema_version": "inferdoctor.dify.validation.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "path": "/tmp/ok-kit",
        "status": "PASS",
        "readiness_score": 100,
        "validation_level": "package_structure_validated",
        "checks": [
            {
                "status": "PASS",
                "item": "file:manifest.yaml",
                "detail": "required kit file",
                "detail_key": "dify_validation_data_required_kit_file",
            }
        ],
        "top_fixes": ["No release-blocking kit issues found by offline validation."],
        "warnings": [],
    }

    rendered = render_dify_validation(result, "console", language="zh")
    assert "- 离线验证未发现阻止发布的套件问题。" in rendered
    rendered_en = render_dify_validation(result, "console", language="en")
    assert "- No release-blocking kit issues found by offline validation." in rendered_en
