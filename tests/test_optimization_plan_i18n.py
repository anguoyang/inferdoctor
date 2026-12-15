import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.optimization_plan import render_optimization_plan


def _plan():
    return {
        "schema_version": "inferdoctor.optimize.plan.v1",
        "goal": "faster chat",
        "runtime": "vllm",
        "model_size": "14b",
        "vram_gib": 24,
        "observations": [
            "Loaded performance smoke-test report for model local-model.",
            "Readiness category: ready.",
        ],
        "actions": [
            {
                "priority": "Do now",
                "observation": "TTFT is above 2 seconds.",
                "action": "Warm the endpoint.",
                "verify": "inferdoctor perf streaming",
                "expected_impact": "Targets the delay.",
                "limitation": "Depends on cache state.",
                "evidence_level": "Likely",
            },
            {
                "priority": "Test next",
                "observation": "Retrieval latency is high.",
                "action": "Reduce top_k.",
                "verify": "inferdoctor optimize rag",
                "expected_impact": "Improves responsiveness.",
                "limitation": "User-provided timing.",
            },
            {
                "priority": "Consider later",
                "observation": "Model size may be ambitious.",
                "action": "Use a smaller model.",
                "verify": "inferdoctor model fit",
                "expected_impact": "Reduces memory pressure.",
                "limitation": "Depends on runtime overhead.",
            },
            {
                "priority": "Not enough evidence",
                "observation": "No concrete bottleneck was supplied.",
                "action": "Collect one smoke-test report.",
                "verify": "inferdoctor perf streaming",
                "expected_impact": "Factual starting point.",
                "limitation": "Not a benchmark.",
            },
        ],
        "limitations": [
            "This plan is heuristic and does not promise exact speedups.",
        ],
    }


def _bare_plan():
    plan = _plan()
    plan.update(
        {
            "goal": None,
            "runtime": None,
            "model_size": None,
            "vram_gib": None,
        }
    )
    return plan


_EXPECTED_CONSOLE_EN = "\n".join(
    [
        "InferDoctor Optimization Plan",
        "=" * 57,
        "Goal: faster chat",
        "Runtime: vllm",
        "Model size: 14b",
        "VRAM: 24 GiB",
        "",
        "Observations:",
        "- Loaded performance smoke-test report for model local-model.",
        "- Readiness category: ready.",
        "",
        "Do now:",
        "- Evidence: Likely",
        "  Observation: TTFT is above 2 seconds.",
        "  Action: Warm the endpoint.",
        "  Verify: inferdoctor perf streaming",
        "  Expected impact: Targets the delay.",
        "  Limitation: Depends on cache state.",
        "",
        "Test next:",
        "- Evidence: Possible",
        "  Observation: Retrieval latency is high.",
        "  Action: Reduce top_k.",
        "  Verify: inferdoctor optimize rag",
        "  Expected impact: Improves responsiveness.",
        "  Limitation: User-provided timing.",
        "",
        "Consider later:",
        "- Evidence: Possible",
        "  Observation: Model size may be ambitious.",
        "  Action: Use a smaller model.",
        "  Verify: inferdoctor model fit",
        "  Expected impact: Reduces memory pressure.",
        "  Limitation: Depends on runtime overhead.",
        "",
        "Not enough evidence:",
        "- Evidence: Possible",
        "  Observation: No concrete bottleneck was supplied.",
        "  Action: Collect one smoke-test report.",
        "  Verify: inferdoctor perf streaming",
        "  Expected impact: Factual starting point.",
        "  Limitation: Not a benchmark.",
        "",
        "Limitations:",
        "- This plan is heuristic and does not promise exact speedups.",
    ]
)


_EXPECTED_MARKDOWN_EN = "\n".join(
    [
        "# InferDoctor Optimization Plan",
        "",
        "- Goal: `faster chat`",
        "- Runtime: `vllm`",
        "- Model size: `14b`",
        "- VRAM: `24 GiB`",
        "",
        "## Observations",
        "",
        "- Loaded performance smoke-test report for model local-model.",
        "- Readiness category: ready.",
        "",
        "## Do now",
        "",
        "- Evidence: Likely",
        "  Observation: TTFT is above 2 seconds.",
        "  Action: Warm the endpoint.",
        "  Verify: inferdoctor perf streaming",
        "  Expected impact: Targets the delay.",
        "  Limitation: Depends on cache state.",
        "",
        "## Test next",
        "",
        "- Evidence: Possible",
        "  Observation: Retrieval latency is high.",
        "  Action: Reduce top_k.",
        "  Verify: inferdoctor optimize rag",
        "  Expected impact: Improves responsiveness.",
        "  Limitation: User-provided timing.",
        "",
        "## Consider later",
        "",
        "- Evidence: Possible",
        "  Observation: Model size may be ambitious.",
        "  Action: Use a smaller model.",
        "  Verify: inferdoctor model fit",
        "  Expected impact: Reduces memory pressure.",
        "  Limitation: Depends on runtime overhead.",
        "",
        "## Not enough evidence",
        "",
        "- Evidence: Possible",
        "  Observation: No concrete bottleneck was supplied.",
        "  Action: Collect one smoke-test report.",
        "  Verify: inferdoctor perf streaming",
        "  Expected impact: Factual starting point.",
        "  Limitation: Not a benchmark.",
        "",
        "## Limitations",
        "",
        "- This plan is heuristic and does not promise exact speedups.",
    ]
)


def test_optimization_plan_english_output_is_byte_identical(monkeypatch):
    assert render_optimization_plan(_plan(), "console", language="en") == _EXPECTED_CONSOLE_EN
    assert render_optimization_plan(_plan(), "markdown", language="en") == _EXPECTED_MARKDOWN_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_optimization_plan(_plan(), "console") == _EXPECTED_CONSOLE_EN
    assert render_optimization_plan(_plan(), "markdown") == _EXPECTED_MARKDOWN_EN


@pytest.mark.parametrize(
    "language, title, goal_line, do_now_header, evidence_prefix, limitations_header",
    [
        (
            "en",
            "InferDoctor Optimization Plan",
            "Goal: faster chat",
            "Do now:",
            "- Evidence: ",
            "Limitations:",
        ),
        (
            "zh",
            "InferDoctor 优化计划",
            "目标：faster chat",
            "立即执行：",
            "- 证据级别：",
            "限制说明：",
        ),
        (
            "ja",
            "InferDoctor 最適化プラン",
            "目標: faster chat",
            "今すぐ実行:",
            "- 証拠レベル: ",
            "制限事項:",
        ),
    ],
)
def test_optimization_plan_console_localization_and_data_preservation(
    language, title, goal_line, do_now_header, evidence_prefix, limitations_header
):
    plan = _plan()
    original = copy.deepcopy(plan)

    rendered = render_optimization_plan(plan, "console", language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert goal_line in rendered
    assert do_now_header in rendered
    assert "{0}Likely".format(evidence_prefix) in rendered
    assert limitations_header in rendered
    # Observations, action text, and limitations are data-layer content
    # and stay verbatim in every language.
    assert "- Loaded performance smoke-test report for model local-model." in rendered
    assert "TTFT is above 2 seconds." in rendered
    assert "Warm the endpoint." in rendered
    assert "- This plan is heuristic and does not promise exact speedups." in rendered
    assert plan == original


@pytest.mark.parametrize(
    "language, markdown_title, do_now_header, limitations_header",
    [
        ("en", "# InferDoctor Optimization Plan", "## Do now", "## Limitations"),
        ("zh", "# InferDoctor 优化计划", "## 立即执行", "## 限制说明"),
        ("ja", "# InferDoctor 最適化プラン", "## 今すぐ実行", "## 制限事項"),
    ],
)
def test_optimization_plan_markdown_localization(
    language, markdown_title, do_now_header, limitations_header
):
    rendered = render_optimization_plan(_plan(), "markdown", language=language)

    assert rendered.startswith(markdown_title)
    assert do_now_header in rendered
    assert limitations_header in rendered
    assert "TTFT is above 2 seconds." in rendered


@pytest.mark.parametrize(
    "language, goal_line, runtime_line, vram_line",
    [
        ("en", "Goal: not specified", "Runtime: not specified", "VRAM: not specified"),
        ("zh", "目标：未指定", "运行时：未指定", "显存：未指定"),
        ("ja", "目標: 未指定", "ランタイム: 未指定", "VRAM: 未指定"),
    ],
)
def test_optimization_plan_localizes_render_fallbacks(language, goal_line, runtime_line, vram_line):
    rendered = render_optimization_plan(_bare_plan(), "console", language=language)

    assert goal_line in rendered
    assert runtime_line in rendered
    assert vram_line in rendered


def test_optimization_plan_json_output_is_language_neutral():
    rendered_en = render_optimization_plan(_plan(), "json", language="en")
    rendered_zh = render_optimization_plan(_plan(), "json", language="zh")
    rendered_ja = render_optimization_plan(_plan(), "json", language="ja")

    assert rendered_en == rendered_zh == rendered_ja


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 优化计划"),
        ("ja_JP.UTF-8", "InferDoctor 最適化プラン"),
    ],
)
def test_optimization_plan_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_optimization_plan(_plan(), "console")

    assert rendered.startswith(expected_title)


def test_optimize_plan_cli_accepts_language_flag(capsys):
    exit_code = main(["optimize", "plan", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 优化计划" in output


def test_optimize_plan_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "optimize", "plan"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 最適化プラン" in output


def test_optimize_plan_cli_markdown_uses_language_flag(capsys):
    exit_code = main(["optimize", "plan", "--format", "markdown", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "# InferDoctor 优化计划" in output
    assert "## 立即执行" in output


def test_optimize_plan_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["optimize", "plan", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 优化计划" in output


def test_optimize_plan_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["optimize", "plan", "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 最適化プラン" in output
