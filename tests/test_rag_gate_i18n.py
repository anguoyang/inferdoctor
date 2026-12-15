import copy
from unittest.mock import patch

import pytest

from inferdoctor.cli import main
from inferdoctor.core.rag_gate import render_rag_gate


def _pass_result():
    return {
        "status": "PASS",
        "summary": {
            "total_cases": 1,
            "improved": 0,
            "unchanged": 1,
            "regressed": 0,
            "unresolved": 0,
            "input_issues": 0,
        },
        "cases": [],
        "input_issues": [],
    }


def _blocked_result():
    return {
        "status": "BLOCKED",
        "summary": {
            "total_cases": 3,
            "improved": 1,
            "unchanged": 0,
            "regressed": 1,
            "unresolved": 1,
            "input_issues": 25,
        },
        "cases": [
            {
                "case_id": "case-a",
                "verdict": "regressed",
                "after_first_broken_layer": "retrieval",
                "after_evidence_sufficiency": {"status": "SUFFICIENT"},
                "minimal_next_probe": {
                    "probe_type": "CONTROLLED_REPLAY",
                    "action": "Replay the case.",
                },
            },
            {"case_id": "case-b", "verdict": "regressed"},
            {
                "verdict": "inconclusive",
                "compatibility_warnings": ["Trace schema differs."],
            },
            {"case_id": "case-d", "verdict": "incompatible"},
        ],
        "input_issues": [
            {"message": "issue {0}".format(index), "case_id": "case-x"}
            for index in range(25)
        ],
    }


_EXPECTED_PASS_CONSOLE_EN = "\n".join(
    [
        "InferDoctor RAG Quality Gate",
        "=" * 76,
        "{0:<18}{1:>6}".format("Cases:", 1),
        "{0:<18}{1:>6}".format("Improved:", 0),
        "{0:<18}{1:>6}".format("Unchanged:", 1),
        "{0:<18}{1:>6}".format("Regressed:", 0),
        "{0:<18}{1:>6}".format("Inconclusive:", 0),
        "",
        "QUALITY GATE: PASS",
        "Safe to proceed from the available evaluated Cases and evidence.",
    ]
)

_EXPECTED_PASS_MARKDOWN_EN = "\n".join(
    [
        "# InferDoctor RAG Quality Gate",
        "",
        "**QUALITY GATE: PASS**",
        "",
        "| Result | Count |",
        "| --- | ---: |",
        "| Cases | 1 |",
        "| Improved | 0 |",
        "| Unchanged | 1 |",
        "| Regressed | 0 |",
        "| Inconclusive | 0 |",
    ]
)


def test_rag_gate_english_output_is_byte_identical(monkeypatch):
    assert render_rag_gate(_pass_result(), "console", language="en") == _EXPECTED_PASS_CONSOLE_EN
    assert render_rag_gate(_pass_result(), "markdown", language="en") == _EXPECTED_PASS_MARKDOWN_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_rag_gate(_pass_result(), "console") == _EXPECTED_PASS_CONSOLE_EN
    assert render_rag_gate(_pass_result(), "markdown") == _EXPECTED_PASS_MARKDOWN_EN


@pytest.mark.parametrize(
    "language, title, verdict_line, note, regressions_header, layer_line, fallback_layer_line, omitted_line",
    [
        (
            "en",
            "InferDoctor RAG Quality Gate",
            "QUALITY GATE: BLOCKED",
            "At least one established quality regression blocks this change.",
            "Regressions",
            "  First broken layer: retrieval",
            "  First broken layer: not established",
            "- 5 additional input issues omitted from console output.",
        ),
        (
            "zh",
            "InferDoctor RAG 质量门",
            "质量门：BLOCKED",
            "至少有一项已确认的质量退化阻止了此次变更。",
            "退化项",
            "  首个失效层：retrieval",
            "  首个失效层：未确定",
            "- 另有 5 条输入问题未在控制台输出中显示。",
        ),
        (
            "ja",
            "InferDoctor RAG 品質ゲート",
            "品質ゲート: BLOCKED",
            "確認済みの品質退化が少なくとも 1 件あり、この変更はブロックされます。",
            "退化",
            "  最初に壊れたレイヤー: retrieval",
            "  最初に壊れたレイヤー: 未特定",
            "- 他に 5 件の入力の問題がコンソール出力から省略されています。",
        ),
    ],
)
def test_rag_gate_console_localization_and_data_preservation(
    language,
    title,
    verdict_line,
    note,
    regressions_header,
    layer_line,
    fallback_layer_line,
    omitted_line,
):
    result = _blocked_result()
    original = copy.deepcopy(result)

    rendered = render_rag_gate(result, "console", language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 76))
    assert verdict_line in rendered
    # The gate status value itself stays language-neutral.
    assert "BLOCKED" in verdict_line
    assert note in rendered
    assert regressions_header in rendered
    assert layer_line in rendered
    assert fallback_layer_line in rendered
    # Probe types, actions, warnings, and issue messages are data-layer
    # content and stay verbatim in every language.
    assert "CONTROLLED_REPLAY" in rendered
    assert "Replay the case." in rendered
    assert "Trace schema differs." in rendered
    assert "- issue 0 (case-x)" in rendered
    assert omitted_line in rendered
    assert result == original


@pytest.mark.parametrize(
    "language, title, table_header, cases_row, regressions_header, layer_line, probe_line",
    [
        (
            "en",
            "# InferDoctor RAG Quality Gate",
            "| Result | Count |",
            "| Cases | 3 |",
            "## Regressions",
            "- First broken layer: `retrieval`",
            "- Minimal next probe: `CONTROLLED_REPLAY`",
        ),
        (
            "zh",
            "# InferDoctor RAG 质量门",
            "| 结果 | 数量 |",
            "| 案例 | 3 |",
            "## 退化项",
            "- 首个失效层：`retrieval`",
            "- 最小下一步探针：`CONTROLLED_REPLAY`",
        ),
        (
            "ja",
            "# InferDoctor RAG 品質ゲート",
            "| 結果 | 件数 |",
            "| ケース | 3 |",
            "## 退化",
            "- 最初に壊れたレイヤー: `retrieval`",
            "- 最小の次のプローブ: `CONTROLLED_REPLAY`",
        ),
    ],
)
def test_rag_gate_markdown_localization(
    language, title, table_header, cases_row, regressions_header, layer_line, probe_line
):
    result = _blocked_result()
    original = copy.deepcopy(result)

    rendered = render_rag_gate(result, "markdown", language=language)

    assert rendered.startswith(title)
    assert "**" in rendered and "BLOCKED" in rendered
    assert table_header in rendered
    assert cases_row in rendered
    assert regressions_header in rendered
    assert layer_line in rendered
    assert probe_line in rendered
    assert result == original


def test_rag_gate_json_output_stays_language_neutral():
    rendered_en = render_rag_gate(_pass_result(), "json", language="en")
    rendered_zh = render_rag_gate(_pass_result(), "json", language="zh")

    assert rendered_en == rendered_zh


def test_rag_gate_cli_accepts_language_flag(capsys):
    with patch("inferdoctor.cli.run_rag_gate", return_value=_pass_result()):
        exit_code = main(
            ["rag", "gate", "--cases", "cases.jsonl", "--before", "before", "--after", "after", "--language", "zh"]
        )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor RAG 质量门" in output
    assert "质量门：PASS" in output


def test_rag_gate_cli_accepts_global_language_flag(capsys):
    with patch("inferdoctor.cli.run_rag_gate", return_value=_pass_result()):
        exit_code = main(
            ["--language", "ja", "rag", "gate", "--cases", "cases.jsonl", "--before", "before", "--after", "after"]
        )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor RAG 品質ゲート" in output


def test_rag_gate_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    with patch("inferdoctor.cli.run_rag_gate", return_value=_pass_result()):
        exit_code = main(
            ["rag", "gate", "--cases", "cases.jsonl", "--before", "before", "--after", "after", "--config", str(config_path)]
        )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor RAG 质量门" in output


def test_rag_gate_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    with patch("inferdoctor.cli.run_rag_gate", return_value=_pass_result()):
        exit_code = main(
            [
                "rag",
                "gate",
                "--cases",
                "cases.jsonl",
                "--before",
                "before",
                "--after",
                "after",
                "--config",
                str(config_path),
                "--language",
                "ja",
            ]
        )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor RAG 品質ゲート" in output


def test_other_rag_subcommands_still_reject_language():
    with pytest.raises(SystemExit):
        main(["rag", "diagnose", "--case", "case.json", "--trace", "trace.json", "--language", "zh"])
