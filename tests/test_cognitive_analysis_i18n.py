import json

import pytest

from inferdoctor.cli import main
from inferdoctor.core.cognitive import (
    COGNITIVE_TRACE_SCHEMA_VERSION,
    analyze_cognitive_trace,
    render_cognitive_analysis,
)
from inferdoctor.core.cognitive_semantics import (
    COGNITIVE_CASE_SCHEMA_VERSION,
    evaluate_cognitive_case,
    semantic_value_sha256,
)


def _observation(layer, node_type, status, decision=None):
    item = {"layer": layer, "node_type": node_type, "status": status}
    if decision is not None:
        item["decision_sha256"] = semantic_value_sha256(decision)
    return item


def _trace_a():
    # Every observed layer passes; no markers; nothing established.
    return {
        "schema_version": COGNITIVE_TRACE_SCHEMA_VERSION,
        "observations": [
            _observation("intent", "question-classifier", "succeeded", "refund"),
            _observation("route", "if-else", "succeeded", "refund-route"),
            _observation("generation", "llm", "succeeded"),
        ],
    }


def _trace_b():
    # Route fails execution, so it carries the first-execution-failure marker.
    return {
        "schema_version": COGNITIVE_TRACE_SCHEMA_VERSION,
        "observations": [
            _observation("intent", "question-classifier", "succeeded", "refund"),
            _observation("route", "if-else", "failed", "refund-route"),
            _observation("generation", "llm", "succeeded"),
        ],
    }


def _case_c():
    return {
        "schema_version": COGNITIVE_CASE_SCHEMA_VERSION,
        "case_id": "case-1",
        "expected_intent": "refund",
        "expected_route": "refund-route",
    }


def _trace_c():
    # Route executes but decides wrong, so it is the first semantic broken
    # layer in the evaluated (diagnose) result.
    return {
        "schema_version": COGNITIVE_TRACE_SCHEMA_VERSION,
        "observations": [
            _observation("intent", "question-classifier", "succeeded", "refund"),
            _observation("route", "if-else", "succeeded", "wrong-route"),
        ],
    }


def _analysis_a():
    return analyze_cognitive_trace(_trace_a())


def _analysis_b():
    return analyze_cognitive_trace(_trace_b())


def _analysis_c():
    return evaluate_cognitive_case(_case_c(), _trace_c())


_EXPECTED_A_EN = "\n".join(
    [
        "Cognitive Path Analysis",
        "=======================",
        "execution_status: PASS",
        "semantic_status: NOT_EVALUATED",
        "",
        "Layers:",
        "- intent: execution=PASS, semantic=UNKNOWN",
        "- route: execution=PASS, semantic=UNKNOWN",
        "- plan: execution=UNKNOWN, semantic=UNKNOWN",
        "- action: execution=UNKNOWN, semantic=UNKNOWN",
        "- retrieval: execution=UNKNOWN, semantic=UNKNOWN",
        "- context: execution=UNKNOWN, semantic=UNKNOWN",
        "- generation: execution=PASS, semantic=UNKNOWN",
        "- postprocessing: execution=UNKNOWN, semantic=UNKNOWN",
        "",
        "Semantic first broken layer: not established",
        "Note: a node that executed successfully may still have made the wrong semantic decision.",
    ]
)


_EXPECTED_B_EN = "\n".join(
    [
        "Cognitive Path Analysis",
        "=======================",
        "execution_status: FAIL",
        "semantic_status: NOT_EVALUATED",
        "",
        "Layers:",
        "- intent: execution=PASS, semantic=UNKNOWN",
        "- route: execution=FAIL, semantic=UNKNOWN  <-- FIRST EXECUTION FAILURE",
        "- plan: execution=UNKNOWN, semantic=UNKNOWN",
        "- action: execution=UNKNOWN, semantic=UNKNOWN",
        "- retrieval: execution=UNKNOWN, semantic=UNKNOWN",
        "- context: execution=UNKNOWN, semantic=UNKNOWN",
        "- generation: execution=PASS, semantic=UNKNOWN",
        "- postprocessing: execution=UNKNOWN, semantic=UNKNOWN",
        "",
        "Semantic first broken layer: not established",
        "Note: a node that executed successfully may still have made the wrong semantic decision.",
    ]
)


_EXPECTED_C_EN = "\n".join(
    [
        "Cognitive Path Analysis",
        "=======================",
        "execution_status: PASS",
        "semantic_status: FAIL",
        "",
        "Layers:",
        "- intent: execution=PASS, semantic=PASS",
        "- route: execution=PASS, semantic=FAIL  <-- FIRST SEMANTIC BROKEN",
        "- plan: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "- action: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "- retrieval: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "- context: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "- generation: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "- postprocessing: execution=UNKNOWN, semantic=NOT_EVALUATED",
        "",
        "Semantic first broken layer: route",
        "Note: a node that executed successfully may still have made the wrong semantic decision.",
    ]
)


def test_cognitive_analysis_english_output_is_byte_identical():
    assert render_cognitive_analysis(_analysis_a(), language="en") == _EXPECTED_A_EN
    assert render_cognitive_analysis(_analysis_b(), language="en") == _EXPECTED_B_EN
    assert render_cognitive_analysis(_analysis_c(), language="en") == _EXPECTED_C_EN
    # The default call (no language) is pinned to English: this renderer is
    # shared with the dify trace capture output, which has no --language.
    assert render_cognitive_analysis(_analysis_a()) == _EXPECTED_A_EN
    assert render_cognitive_analysis(_analysis_b()) == _EXPECTED_B_EN
    assert render_cognitive_analysis(_analysis_c()) == _EXPECTED_C_EN


def test_cognitive_analysis_default_stays_english_in_any_locale(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")

    assert render_cognitive_analysis(_analysis_b()) == _EXPECTED_B_EN


@pytest.mark.parametrize(
    "locale, title",
    [
        ("zh_CN.UTF-8", "认知路径分析"),
        ("ja_JP.UTF-8", "認知パス分析"),
    ],
)
def test_cognitive_analysis_auto_language_follows_locale(monkeypatch, locale, title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_cognitive_analysis(_analysis_a(), language="auto").startswith(title)


@pytest.mark.parametrize(
    "language, expected_b_lines, expected_c_lines",
    [
        (
            "zh",
            [
                "认知路径分析",
                "层级：",
                "- route: execution=FAIL, semantic=UNKNOWN  <-- 首个执行失败",
                "语义首个失效层：未确定",
                "注意：执行成功的节点仍可能做出了错误的语义决策。",
            ],
            [
                "- route: execution=PASS, semantic=FAIL  <-- 首个语义失效",
                "语义首个失效层：route",
            ],
        ),
        (
            "ja",
            [
                "認知パス分析",
                "レイヤー:",
                "- route: execution=FAIL, semantic=UNKNOWN  <-- 最初の実行失敗",
                "セマンティックで最初に壊れたレイヤー: 未特定",
                "注: 正常に実行されたノードでも、意味的な判断を誤っている場合があります。",
            ],
            [
                "- route: execution=PASS, semantic=FAIL  <-- 最初のセマンティック障害",
                "セマンティックで最初に壊れたレイヤー: route",
            ],
        ),
    ],
)
def test_cognitive_analysis_frame_is_localized(language, expected_b_lines, expected_c_lines):
    rendered_b = render_cognitive_analysis(_analysis_b(), language=language)
    rendered_c = render_cognitive_analysis(_analysis_c(), language=language)

    for line in expected_b_lines:
        assert line in rendered_b
    for line in expected_c_lines:
        assert line in rendered_c
    # The field-name labels are the result dict's key names rendered
    # verbatim, and every value is data-layer text: both stay literal.
    assert "execution_status: FAIL" in rendered_b
    assert "semantic_status: NOT_EVALUATED" in rendered_b
    assert "- intent: execution=PASS, semantic=UNKNOWN" in rendered_b
    assert "execution_status: PASS" in rendered_c
    assert "semantic_status: FAIL" in rendered_c


def test_cognitive_analysis_result_dict_is_language_neutral():
    for build in (_analysis_a, _analysis_b, _analysis_c):
        analysis = build()
        before = json.dumps(analysis, indent=2, sort_keys=True, ensure_ascii=False)
        for language in ("en", "zh", "ja", "auto"):
            render_cognitive_analysis(analysis, language=language)
        after = json.dumps(analysis, indent=2, sort_keys=True, ensure_ascii=False)
        assert after == before


def _write_diagnose_files(tmp_path):
    case_path = tmp_path / "case.json"
    trace_path = tmp_path / "trace.json"
    case_path.write_text(json.dumps(_case_c()), encoding="utf-8")
    trace_path.write_text(json.dumps(_trace_c()), encoding="utf-8")
    return case_path, trace_path


def test_cognitive_diagnose_cli_accepts_language_flag(tmp_path, capsys):
    case_path, trace_path = _write_diagnose_files(tmp_path)

    exit_code = main(
        [
            "cognitive",
            "diagnose",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--language",
            "zh",
        ]
    )

    output = capsys.readouterr().out
    # The evaluated route decision is wrong, so diagnose exits 1.
    assert exit_code == 1
    assert "认知路径分析" in output
    assert "语义首个失效层：route" in output
    # Data-layer values stay literal.
    assert "semantic_status: FAIL" in output


def test_cognitive_diagnose_cli_accepts_global_language_flag(tmp_path, capsys):
    case_path, trace_path = _write_diagnose_files(tmp_path)

    exit_code = main(
        [
            "--language",
            "ja",
            "cognitive",
            "diagnose",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 1
    assert "認知パス分析" in output
    assert "セマンティックで最初に壊れたレイヤー: route" in output


def test_cognitive_diagnose_cli_uses_config_language(tmp_path, capsys):
    case_path, trace_path = _write_diagnose_files(tmp_path)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "cognitive",
            "diagnose",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--config",
            str(config_path),
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 1
    assert "认知路径分析" in output


def test_cognitive_diagnose_cli_language_flag_overrides_config(tmp_path, capsys):
    case_path, trace_path = _write_diagnose_files(tmp_path)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "cognitive",
            "diagnose",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 1
    assert "認知パス分析" in output


def test_cognitive_diagnose_cli_writes_localized_output_file(tmp_path):
    case_path, trace_path = _write_diagnose_files(tmp_path)
    output_path = tmp_path / "diagnosis.txt"

    exit_code = main(
        [
            "cognitive",
            "diagnose",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--language",
            "zh",
            "--output",
            str(output_path),
        ]
    )

    assert exit_code == 1
    content = output_path.read_text(encoding="utf-8")
    assert "认知路径分析" in content
    assert "语义首个失效层：route" in content


@pytest.mark.parametrize(
    "argv",
    [
        ["cognitive", "case", "validate", "case.json"],
        [
            "cognitive",
            "probe",
            "next",
            "--case",
            "case.json",
            "--trace",
            "trace.json",
        ],
        [
            "cognitive",
            "replay",
            "compare",
            "--case",
            "case.json",
            "--before",
            "before.json",
            "--after",
            "after.json",
            "--target-layer",
            "route",
        ],
    ],
)
def test_other_cognitive_surfaces_still_reject_language(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--language", "zh"] + argv)

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
