import json

import pytest

from inferdoctor.cli import main
from inferdoctor.core.cognitive import COGNITIVE_TRACE_SCHEMA_VERSION
from inferdoctor.core.cognitive_gold import (
    interpret_gold_context_probe,
    render_cognitive_gold_context,
)
from inferdoctor.core.cognitive_probes import (
    plan_next_cognitive_probe,
    render_probe_plan,
)
from inferdoctor.core.cognitive_replay import (
    compare_controlled_replay,
    render_replay_comparison,
)
from inferdoctor.core.cognitive_semantics import (
    COGNITIVE_CASE_SCHEMA_VERSION,
    semantic_value_sha256,
)


# ---------------------------------------------------------------------------
# Fixtures (mirroring tests/test_cognitive_probes.py, test_cognitive_replay.py,
# and test_cognitive_gold.py)
# ---------------------------------------------------------------------------


def _analysis(*, first=None, semantic="FAIL", execution="PASS", first_execution=None):
    layers = [
        {"layer": layer, "semantic_status": "NOT_EVALUATED"}
        for layer in (
            "intent",
            "route",
            "plan",
            "action",
            "retrieval",
            "context",
            "generation",
            "postprocessing",
        )
    ]
    return {
        "first_broken_layer": first,
        "semantic_status": semantic,
        "execution_status": execution,
        "first_execution_failure": first_execution,
        "layers": layers,
    }


def _plan_recommended():
    return plan_next_cognitive_probe(_analysis(first="intent"))


def _plan_none():
    return plan_next_cognitive_probe(_analysis(semantic="PASS"))


def _case():
    return {
        "schema_version": COGNITIVE_CASE_SCHEMA_VERSION,
        "case_id": "replay-case",
        "expected_intent": "refund",
        "expected_route": "refund-route",
        "expected_sources": ["doc-policy"],
    }


def _trace(*, route="refund-route", sources=None):
    observations = [
        {
            "layer": "intent",
            "node_type": "question-classifier",
            "status": "succeeded",
            "decision_sha256": semantic_value_sha256("refund"),
        },
        {
            "layer": "route",
            "node_type": "if-else",
            "status": "succeeded",
            "decision_sha256": semantic_value_sha256(route),
        },
    ]
    if sources is not None:
        observations.append(
            {
                "layer": "retrieval",
                "node_type": "retriever_resources",
                "status": "succeeded",
                "source_ids": sources,
            }
        )
    return {"schema_version": COGNITIVE_TRACE_SCHEMA_VERSION, "observations": observations}


def _replay_validated():
    return compare_controlled_replay(
        _case(),
        _trace(route="wrong-route", sources=["wrong-doc"]),
        _trace(route="refund-route", sources=["wrong-doc"]),
        target_layer="route",
        probe_name="gold_route",
    )


def _replay_invalid():
    return compare_controlled_replay(
        _case(),
        _trace(),
        _trace(),
        target_layer="route",
        probe_name=None,
    )


def _gold_result(*, overall, transport="pass", evaluation="pass"):
    return {
        "schema_version": "inferdoctor.rag.gold_context_probe.v1",
        "transport_status": transport,
        "evaluation_status": evaluation,
        "overall_status": overall,
        "deterministic_checks_available": True,
        "status": overall.upper(),
    }


def _gold_pass():
    return interpret_gold_context_probe(
        {"first_broken_layer": "retrieval", "semantic_status": "FAIL"},
        _gold_result(overall="pass"),
    )


def _gold_fail():
    return interpret_gold_context_probe(
        {"first_broken_layer": None, "semantic_status": "FAIL"},
        _gold_result(overall="fail", evaluation="fail"),
    )


# ---------------------------------------------------------------------------
# English baselines (byte-identical)
# ---------------------------------------------------------------------------


_EXPECTED_PLAN_RECOMMENDED_EN = "\n".join(
    [
        "Cognitive Probe Plan",
        "====================",
        "status: PROBE_RECOMMENDED",
        "next_probe: gold_intent",
        "target_layer: intent",
        "",
        "Reason:",
        "The earliest supported semantic failure is intent.",
        "",
        "Goal:",
        "Force or supply the known-good intent, then replay downstream processing without changing later layers.",
        "",
        "Rule: change exactly one controlled variable.",
        "",
        "Avoid:",
        "Do not blame downstream layers or model capability until the controlled replay moves the failure downstream or clears it.",
    ]
)


_EXPECTED_PLAN_NONE_EN = "\n".join(
    [
        "Cognitive Probe Plan",
        "====================",
        "status: NO_PROBE_NEEDED",
        "next_probe: none",
        "target_layer: none",
        "",
        "Reason:",
        "All currently defined semantic expectations passed.",
        "",
        "Goal:",
        "Add expectations for later layers only if the application output is still unacceptable.",
    ]
)


_EXPECTED_REPLAY_VALIDATED_EN = "\n".join(
    [
        "Controlled Replay Comparison",
        "============================",
        "verdict: VALIDATED_UPSTREAM_BOTTLENECK",
        "confidence: high",
        "probe: gold_route",
        "target_layer: route",
        "",
        "Before:",
        "- first_broken_layer: route",
        "- target_status: FAIL",
        "",
        "After:",
        "- first_broken_layer: retrieval",
        "- target_status: PASS",
        "",
        "Conclusion:",
        "The target layer changed from FAIL to PASS and the first broken layer moved downstream. This supports the target as a validated upstream bottleneck for the evaluated expectations.",
        "",
        "Boundary:",
        "This comparison validates only the evaluated semantic expectations. It assumes the replay changed the declared target variable only; InferDoctor does not infer that experimental control from the two traces themselves.",
    ]
)


_EXPECTED_REPLAY_INVALID_EN = "\n".join(
    [
        "Controlled Replay Comparison",
        "============================",
        "verdict: INVALID_BASELINE",
        "confidence: high",
        "probe: unspecified",
        "target_layer: route",
        "",
        "Before:",
        "- first_broken_layer: none",
        "- target_status: PASS",
        "",
        "After:",
        "- first_broken_layer: none",
        "- target_status: PASS",
        "",
        "Conclusion:",
        "The replay target was not the baseline first broken layer, so this experiment cannot validate that layer as the upstream bottleneck.",
        "",
        "Boundary:",
        "This comparison validates only the evaluated semantic expectations. It assumes the replay changed the declared target variable only; InferDoctor does not infer that experimental control from the two traces themselves.",
    ]
)


_EXPECTED_GOLD_PASS_EN = "\n".join(
    [
        "Cognitive Gold Context Probe",
        "============================",
        "verdict: GOLD_CONTEXT_PASS",
        "confidence: high",
        "baseline_first_broken_layer: retrieval",
        "diagnostic_effect: UPSTREAM_EVIDENCE_PATH_SUPPORTED",
        "",
        "Conclusion:",
        "The model satisfied the deterministic answer checks when supplied known-good context and explicit grounding.",
        "",
        "Model capability:",
        "The model demonstrated that it can use known-good evidence for this case. Model size or raw reasoning capability should not be treated as the first suspect for this evaluated task.",
        "",
        "Attribution:",
        "The baseline failure was in the retrieval/context path, while the model passed with known-good evidence. This strengthens the hypothesis that the evidence-delivery path is upstream of the observed answer failure.",
        "",
        "Boundary:",
        "Gold Context is a capability-isolation probe, not a strict one-variable replay. It supplies known-good context and an explicit grounding prompt, so it does not by itself isolate retrieval, context selection, prompting, and grounding as separate causal variables.",
    ]
)


_EXPECTED_GOLD_FAIL_EN = "\n".join(
    [
        "Cognitive Gold Context Probe",
        "============================",
        "verdict: GOLD_CONTEXT_FAIL",
        "confidence: high",
        "baseline_first_broken_layer: none",
        "diagnostic_effect: DOWNSTREAM_LIMITATION_PERSISTS",
        "",
        "Conclusion:",
        "The model still failed the evaluated answer checks even with known-good context and explicit grounding.",
        "",
        "Model capability:",
        "A downstream generation, prompting, or model-capability limitation remains plausible.",
        "",
        "Attribution:",
        "The failure persists after bypassing normal retrieval/context construction. A downstream limitation remains supported.",
        "",
        "Boundary:",
        "Gold Context is a capability-isolation probe, not a strict one-variable replay. It supplies known-good context and an explicit grounding prompt, so it does not by itself isolate retrieval, context selection, prompting, and grounding as separate causal variables.",
    ]
)


_RENDERERS = [
    (render_probe_plan, _plan_recommended, _EXPECTED_PLAN_RECOMMENDED_EN),
    (render_probe_plan, _plan_none, _EXPECTED_PLAN_NONE_EN),
    (render_replay_comparison, _replay_validated, _EXPECTED_REPLAY_VALIDATED_EN),
    (render_replay_comparison, _replay_invalid, _EXPECTED_REPLAY_INVALID_EN),
    (render_cognitive_gold_context, _gold_pass, _EXPECTED_GOLD_PASS_EN),
    (render_cognitive_gold_context, _gold_fail, _EXPECTED_GOLD_FAIL_EN),
]


def test_surfaces_english_output_is_byte_identical():
    for renderer, build, expected in _RENDERERS:
        assert renderer(build(), language="en") == expected
        # The default call (no language) is pinned to English.
        assert renderer(build()) == expected


def test_surfaces_default_stays_english_in_any_locale(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")

    for renderer, build, expected in _RENDERERS:
        assert renderer(build()) == expected


@pytest.mark.parametrize(
    "locale, titles",
    [
        ("zh_CN.UTF-8", ["认知探针计划", "受控重放对比", "认知黄金上下文探针"]),
        ("ja_JP.UTF-8", ["認知プローブ計画", "制御付きリプレイ比較", "認知ゴールドコンテキストプローブ"]),
    ],
)
def test_surfaces_auto_language_follows_locale(monkeypatch, locale, titles):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_probe_plan(_plan_recommended(), language="auto").startswith(titles[0])
    assert render_replay_comparison(_replay_validated(), language="auto").startswith(titles[1])
    assert render_cognitive_gold_context(_gold_pass(), language="auto").startswith(titles[2])


@pytest.mark.parametrize(
    "language, plan_lines, replay_lines, gold_lines",
    [
        (
            "zh",
            [
                "认知探针计划",
                "原因：",
                "目标：",
                "规则：只改变一个受控变量。",
                "避免：",
            ],
            [
                "受控重放对比",
                "probe: 未指定",
                "- first_broken_layer: 无",
                "之前：",
                "之后：",
                "结论：",
                "边界：",
            ],
            [
                "认知黄金上下文探针",
                "baseline_first_broken_layer: 无",
                "结论：",
                "模型能力：",
                "归因：",
                "边界：",
            ],
        ),
        (
            "ja",
            [
                "認知プローブ計画",
                "理由:",
                "目標:",
                "ルール: 制御変数は1つだけ変更してください。",
                "避けるべきこと:",
            ],
            [
                "制御付きリプレイ比較",
                "probe: 未指定",
                "- first_broken_layer: なし",
                "変更前:",
                "変更後:",
                "結論:",
                "境界:",
            ],
            [
                "認知ゴールドコンテキストプローブ",
                "baseline_first_broken_layer: なし",
                "結論:",
                "モデル能力:",
                "帰属:",
                "境界:",
            ],
        ),
    ],
)
def test_surfaces_frame_is_localized(language, plan_lines, replay_lines, gold_lines):
    rendered_plan = render_probe_plan(_plan_recommended(), language=language)
    rendered_replay = render_replay_comparison(_replay_invalid(), language=language)
    rendered_gold = render_cognitive_gold_context(_gold_fail(), language=language)

    for line in plan_lines:
        assert line in rendered_plan
    for line in replay_lines:
        assert line in rendered_replay
    for line in gold_lines:
        assert line in rendered_gold

    # The field-name labels are the result dicts' key names rendered
    # verbatim, and every value is data-layer text: both stay literal.
    assert "status: PROBE_RECOMMENDED" in rendered_plan
    assert "next_probe: gold_intent" in rendered_plan
    assert "The earliest supported semantic failure is intent." in rendered_plan
    assert "verdict: INVALID_BASELINE" in rendered_replay
    assert "target_layer: route" in rendered_replay
    assert "The replay target was not the baseline first broken layer" in rendered_replay
    assert "verdict: GOLD_CONTEXT_FAIL" in rendered_gold
    assert "diagnostic_effect: DOWNSTREAM_LIMITATION_PERSISTS" in rendered_gold
    assert "A downstream generation, prompting, or model-capability limitation remains plausible." in rendered_gold


def test_surfaces_none_fallback_is_localized():
    rendered = render_probe_plan(_plan_none(), language="zh")
    assert "next_probe: 无" in rendered
    assert "target_layer: 无" in rendered

    rendered = render_probe_plan(_plan_none(), language="ja")
    assert "next_probe: なし" in rendered
    assert "target_layer: なし" in rendered


def test_surfaces_result_dicts_are_language_neutral():
    for renderer, build, _expected in _RENDERERS:
        result = build()
        before = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
        for language in ("en", "zh", "ja", "auto"):
            renderer(result, language=language)
        after = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
        assert after == before


# ---------------------------------------------------------------------------
# CLI wiring
# ---------------------------------------------------------------------------


def _write_case_and_trace(tmp_path, *, route="wrong-route"):
    case_path = tmp_path / "case.json"
    trace_path = tmp_path / "trace.json"
    case_path.write_text(json.dumps(_case()), encoding="utf-8")
    trace_path.write_text(json.dumps(_trace(route=route)), encoding="utf-8")
    return case_path, trace_path


def _write_config(tmp_path, language):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: {0}\n".format(language), encoding="utf-8")
    return config_path


def test_probe_next_cli_accepts_language_flag(tmp_path, capsys):
    case_path, trace_path = _write_case_and_trace(tmp_path)

    exit_code = main(
        [
            "cognitive",
            "probe",
            "next",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--language",
            "zh",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "认知探针计划" in output
    # Data-layer values stay literal.
    assert "status: PROBE_RECOMMENDED" in output
    assert "next_probe: gold_route" in output


def test_probe_next_cli_accepts_global_language_flag(tmp_path, capsys):
    case_path, trace_path = _write_case_and_trace(tmp_path)

    exit_code = main(
        [
            "--language",
            "ja",
            "cognitive",
            "probe",
            "next",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "認知プローブ計画" in output


def test_probe_next_cli_uses_config_language(tmp_path, capsys):
    case_path, trace_path = _write_case_and_trace(tmp_path)
    config_path = _write_config(tmp_path, "zh")

    exit_code = main(
        [
            "cognitive",
            "probe",
            "next",
            "--case",
            str(case_path),
            "--trace",
            str(trace_path),
            "--config",
            str(config_path),
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "认知探针计划" in output


def test_probe_next_cli_language_flag_overrides_config(tmp_path, capsys):
    case_path, trace_path = _write_case_and_trace(tmp_path)
    config_path = _write_config(tmp_path, "zh")

    exit_code = main(
        [
            "cognitive",
            "probe",
            "next",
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
    assert exit_code == 0
    assert "認知プローブ計画" in output


def test_probe_next_cli_json_is_identical_in_every_language(tmp_path, capsys):
    case_path, trace_path = _write_case_and_trace(tmp_path)

    outputs = []
    for language in ("en", "zh", "ja"):
        exit_code = main(
            [
                "cognitive",
                "probe",
                "next",
                "--case",
                str(case_path),
                "--trace",
                str(trace_path),
                "--format",
                "json",
                "--language",
                language,
            ]
        )
        assert exit_code == 0
        outputs.append(capsys.readouterr().out)

    assert outputs[0] == outputs[1] == outputs[2]
    assert json.loads(outputs[0])["next_probe"] == "gold_route"


def _write_replay_files(tmp_path):
    case_path = tmp_path / "case.json"
    before_path = tmp_path / "before.json"
    after_path = tmp_path / "after.json"
    case_path.write_text(json.dumps(_case()), encoding="utf-8")
    before_path.write_text(
        json.dumps(_trace(route="wrong-route", sources=["wrong-doc"])),
        encoding="utf-8",
    )
    after_path.write_text(
        json.dumps(_trace(route="refund-route", sources=["wrong-doc"])),
        encoding="utf-8",
    )
    return case_path, before_path, after_path


def _replay_argv(case_path, before_path, after_path, *extra):
    return [
        "cognitive",
        "replay",
        "compare",
        "--case",
        str(case_path),
        "--before",
        str(before_path),
        "--after",
        str(after_path),
        "--target-layer",
        "route",
        "--probe-name",
        "gold_route",
        *extra,
    ]


def test_replay_compare_cli_accepts_language_flag(tmp_path, capsys):
    case_path, before_path, after_path = _write_replay_files(tmp_path)

    exit_code = main(_replay_argv(case_path, before_path, after_path, "--language", "zh"))

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "受控重放对比" in output
    assert "之前：" in output
    assert "之后：" in output
    # Data-layer values stay literal.
    assert "verdict: VALIDATED_UPSTREAM_BOTTLENECK" in output
    assert "- first_broken_layer: route" in output


def test_replay_compare_cli_uses_config_language(tmp_path, capsys):
    case_path, before_path, after_path = _write_replay_files(tmp_path)
    config_path = _write_config(tmp_path, "ja")

    exit_code = main(
        _replay_argv(case_path, before_path, after_path, "--config", str(config_path))
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "制御付きリプレイ比較" in output


def test_replay_compare_cli_json_is_identical_in_every_language(tmp_path, capsys):
    case_path, before_path, after_path = _write_replay_files(tmp_path)

    outputs = []
    for language in ("en", "zh", "ja"):
        exit_code = main(
            _replay_argv(
                case_path,
                before_path,
                after_path,
                "--format",
                "json",
                "--language",
                language,
            )
        )
        assert exit_code == 0
        outputs.append(capsys.readouterr().out)

    assert outputs[0] == outputs[1] == outputs[2]
    assert json.loads(outputs[0])["verdict"] == "VALIDATED_UPSTREAM_BOTTLENECK"


def _gold_cli_fixture(tmp_path, monkeypatch):
    case_path = tmp_path / "cognitive-case.json"
    trace_path = tmp_path / "cognitive-trace.json"
    rag_case_path = tmp_path / "rag-case.json"
    context_path = tmp_path / "gold.txt"

    case_path.write_text(
        json.dumps(
            {
                "schema_version": COGNITIVE_CASE_SCHEMA_VERSION,
                "case_id": "gold-cli",
                "expected_intent": "refund",
                "expected_route": "refund-route",
            }
        ),
        encoding="utf-8",
    )
    trace_path.write_text(json.dumps(_trace(route="wrong-route")), encoding="utf-8")
    rag_case_path.write_text("{}", encoding="utf-8")
    context_path.write_text("synthetic gold evidence", encoding="utf-8")

    monkeypatch.setattr(
        "inferdoctor.cli.load_case",
        lambda path: {"case_id": "rag-case"},
    )

    def fake_probe(analysis, rag_case, **kwargs):
        return {
            "verdict": "DRY_RUN",
            "confidence": "none",
            "baseline_first_broken_layer": "route",
            "diagnostic_effect": "NO_ATTRIBUTION_UPDATE",
            "conclusion": "Dry run only.",
            "model_capability_interpretation": "No capability conclusion.",
            "attribution_interpretation": "No attribution update.",
            "causal_boundary": "Capability isolation only.",
        }

    monkeypatch.setattr(
        "inferdoctor.cli.run_cognitive_gold_context_probe",
        fake_probe,
    )

    return [
        "cognitive",
        "probe",
        "gold-context",
        "--cognitive-case",
        str(case_path),
        "--cognitive-trace",
        str(trace_path),
        "--rag-case",
        str(rag_case_path),
        "--context-file",
        str(context_path),
        "--endpoint",
        "http://127.0.0.1:8000/v1",
        "--model",
        "local-model",
        "--dry-run",
    ]


def test_gold_context_cli_accepts_language_flag(tmp_path, monkeypatch, capsys):
    argv = _gold_cli_fixture(tmp_path, monkeypatch)

    exit_code = main(argv + ["--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "认知黄金上下文探针" in output
    assert "模型能力：" in output
    # Data-layer values stay literal.
    assert "verdict: DRY_RUN" in output
    assert "Dry run only." in output


def test_gold_context_cli_uses_config_language(tmp_path, monkeypatch, capsys):
    argv = _gold_cli_fixture(tmp_path, monkeypatch)
    config_path = _write_config(tmp_path, "ja")

    exit_code = main(argv + ["--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "認知ゴールドコンテキストプローブ" in output


def test_gold_context_cli_json_is_identical_in_every_language(tmp_path, monkeypatch, capsys):
    argv = _gold_cli_fixture(tmp_path, monkeypatch)

    outputs = []
    for language in ("en", "zh", "ja"):
        exit_code = main(argv + ["--format", "json", "--language", language])
        assert exit_code == 0
        outputs.append(capsys.readouterr().out)

    assert outputs[0] == outputs[1] == outputs[2]
    assert json.loads(outputs[0])["verdict"] == "DRY_RUN"


def test_dify_trace_capture_still_rejects_language(capsys):
    # The dify trace surface is a cross-run exchange contract: it writes a
    # trace JSON file and prints the shared cognitive analysis renderer,
    # which stays pinned to English on that path (see the S7 slice). It
    # has no localizable presentation frame of its own.
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "--language",
                "zh",
                "dify",
                "trace",
                "capture",
                "--query",
                "hello",
                "--output",
                "trace.json",
            ]
        )

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
