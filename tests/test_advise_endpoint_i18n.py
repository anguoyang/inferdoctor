# Data-layer i18n for the endpoint advisor (design doc
# INFERDOCTOR_I18N_DATA_LAYER_DESIGN, slice 6): advise_endpoint generates
# its observation/impact/action/limitation text, fallback advice, caveats,
# and situation value phrases through TRANSLATIONS. The situation field
# labels and the quick-win block labels (Observation:/Impact:/Action:/
# Next:/Limitation:) localize through the same table (hub Issue #42
# ruling, question 3 / design section 7-5): the labels are
# presentation-only, the five block sections keep a fixed order and
# count, and nothing parses a block back by its label text. Commands and
# supplied values stay literal, and the generator default is pinned to
# English so unwired callers are byte-identical in every locale.
import pytest

from inferdoctor.cli import main
from inferdoctor.core.optimize import advise_endpoint, render_optimization_report
from inferdoctor.i18n import TRANSLATIONS

DATA_KEYS = {k for k in TRANSLATIONS["en"] if k.startswith("optimize_data_")}

_RICH = dict(
    runtime="ollama",
    vram_gib=24,
    model_size="7b",
    quant="q8",
    streaming=False,
    ttft=3.0,
    tps=10,
    latency=9.5,
    context_tokens=9000,
    ttft_variance=2.5,
    containerized=True,
    cold_start=True,
    cpu_fallback_suspected=True,
)

_EXPECTED_SITUATION_EN = [
    "Runtime: ollama",
    "VRAM: 24 GiB",
    "Model size: 7b",
    "Quantization: q8",
    "Streaming: not provided / possibly disabled",
    "Observed TTFT: 3s",
    "Observed TPS: 10 tok/s",
    "Observed total latency: 9.5s",
    "Context tokens: 9000",
    "TTFT variance: 2.5x",
    "Containerized: yes",
    "Docker involved: not provided / no",
    "Cold start observed: yes",
    "CPU fallback suspected: yes",
]

_EXPECTED_BOTTLENECKS_EN = [
    "Streaming is not confirmed.",
    "TTFT is above 2 seconds.",
    "Cold-start behavior was observed.",
    "TTFT varied by 2x or more across runs.",
    "Total latency is high for an interactive flow.",
    "Output speed is below 20 tokens/sec.",
    "Context size is large.",
    "CPU fallback is suspected.",
    "Docker or container networking is involved.",
    "Ollama is selected as the runtime.",
]

_EXPECTED_CAVEATS_EN = [
    "This advice is heuristic and based only on supplied metrics; it is not a benchmark.",
    "Each recommendation is based only on supplied facts; omitted facts are not assumed.",
    "InferDoctor cannot see model architecture, KV cache settings, context length, batching, Docker networking, or GPU utilization from this command alone.",
]


def test_advise_endpoint_data_keys_aligned_across_languages():
    assert len(DATA_KEYS) == 92
    for language in ("en", "zh", "ja"):
        assert DATA_KEYS <= set(TRANSLATIONS[language])


def test_advise_endpoint_english_fields_are_byte_identical():
    report = advise_endpoint(**_RICH)

    assert report.title == "Endpoint UX Optimization Advice"
    assert report.situation == _EXPECTED_SITUATION_EN
    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN
    assert report.caveats == _EXPECTED_CAVEATS_EN
    assert report.quick_wins[0] == (
        "Observation: Streaming is not confirmed.\n"
        "Impact: Users may stare at a blank UI while the model is working.\n"
        "Action: Enable streaming in the app and validate stream=true before a demo.\n"
        "Next: inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
        "Limitation: InferDoctor does not know whether your frontend actually renders chunks as they arrive."
    )
    assert report.next_commands[-1] == "inferdoctor model fit --size 7b --quant q8 --vram 24"


def test_advise_endpoint_default_language_is_pinned_to_english(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")

    report = advise_endpoint(**_RICH)

    assert report.situation == _EXPECTED_SITUATION_EN
    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN
    assert report.caveats == _EXPECTED_CAVEATS_EN


def test_advise_endpoint_auto_language_follows_locale(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")

    report = advise_endpoint(language="auto", **_RICH)

    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN


@pytest.mark.parametrize(
    "language, streaming_value, yes_value, no_value, first_bottleneck, caveat, "
    "label_runtime, label_vram, label_streaming, label_containerized, label_docker, "
    "label_observation, label_impact, label_next",
    [
        (
            "zh",
            "未提供 / 可能已禁用",
            "是",
            "未提供 / 否",
            "未确认已启用流式输出。",
            "本建议是启发式的，仅基于提供的指标；它不是基准测试。",
            "运行时：",
            "显存：",
            "流式传输：",
            "容器化：",
            "涉及 Docker：",
            "观察：",
            "影响：",
            "下一步：",
        ),
        (
            "ja",
            "未提供 / 無効の可能性",
            "はい",
            "未提供 / いいえ",
            "ストリーミングが確認できていません。",
            "このアドバイスはヒューリスティクスであり、提供された指標だけに基づいています。ベンチマークではありません。",
            "ランタイム: ",
            "VRAM: ",
            "ストリーミング: ",
            "コンテナ化: ",
            "Docker の関与: ",
            "観察: ",
            "影響: ",
            "次の対応: ",
        ),
    ],
)
def test_advise_endpoint_localized_fields(
    language,
    streaming_value,
    yes_value,
    no_value,
    first_bottleneck,
    caveat,
    label_runtime,
    label_vram,
    label_streaming,
    label_containerized,
    label_docker,
    label_observation,
    label_impact,
    label_next,
):
    report = advise_endpoint(language=language, **_RICH)

    # Supplied values stay literal; field labels and value phrases localize.
    assert report.situation[0] == "{0}ollama".format(label_runtime)
    assert report.situation[1] == "{0}24 GiB".format(label_vram)
    assert report.situation[4] == "{0}{1}".format(label_streaming, streaming_value)
    assert report.situation[10] == "{0}{1}".format(label_containerized, yes_value)
    assert report.situation[11] == "{0}{1}".format(label_docker, no_value)
    # Generated body text and block labels localize; commands do not.
    assert report.bottlenecks[0] == first_bottleneck
    assert report.caveats[0] == caveat
    first_block = report.quick_wins[0]
    assert first_block.startswith("{0}{1}\n{2}".format(label_observation, first_bottleneck, label_impact))
    assert "\n{0}inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n".format(label_next) in first_block
    assert report.next_commands[-1] == "inferdoctor model fit --size 7b --quant q8 --vram 24"


def test_advise_endpoint_fallback_advice_localizes():
    report = advise_endpoint(runtime="custom-runtime", streaming=True, language="zh")

    assert report.bottlenecks == ["从提供的事实看不出明显瓶颈；先采集 TTFT、总延迟和流式行为。"]
    assert report.quick_wins == [
        "观察：没有提供具体的性能事实。\n"
        "影响：建议只能是泛泛而谈。\n"
        "行动：先运行一次有界的冒烟测试。\n"
        "下一步：inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
        "限制：冒烟测试不是正式基准测试。"
    ]


def test_advise_endpoint_fallback_advice_english_baseline():
    report = advise_endpoint(runtime="custom-runtime", streaming=True)

    assert report.bottlenecks == [
        "No obvious bottleneck from the supplied facts; collect TTFT, total latency, and streaming behavior first."
    ]
    assert report.quick_wins == [
        "Observation: No concrete performance fact was supplied.\n"
        "Impact: Advice would be generic.\n"
        "Action: Run a bounded smoke test first.\n"
        "Next: inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
        "Limitation: Smoke tests are not formal benchmarks."
    ]


def test_advise_endpoint_cli_localizes_generated_body(capsys):
    exit_code = main(["optimize", "endpoint", "--runtime", "vllm", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "端点 UX 优化建议" in output
    assert "- 未确认已启用流式输出。" in output
    assert "1. 观察：未确认已启用流式输出。" in output
    assert "- 运行时：vllm" in output
    assert "下一步：inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model" in output


def test_advise_endpoint_cli_uses_config_language_for_body(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: ja\n", encoding="utf-8")

    exit_code = main(["optimize", "endpoint", "--runtime", "vllm", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "- ストリーミングが確認できていません。" in output


def test_advise_rag_body_localizes_through_cli(capsys):
    # The RAG advisor has its own data-layer slice now: with an explicit
    # --language its generated body localizes together with the frame
    # (without an explicit language it stays English; that regression
    # guard lives in test_optimize_rag_i18n.py).
    exit_code = main(
        [
            "optimize",
            "rag",
            "--docs",
            "1000",
            "--chunks",
            "5000",
            "--top-k",
            "8",
            "--ttft",
            "2.5",
            "--streaming",
            "--language",
            "zh",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 优化建议" in output
    assert "- LLM TTFT 是所提供阶段中最大的一个，为 2500ms。" in output


_BLOCK_LABEL_PREFIXES = {
    "en": ["Observation: ", "Impact: ", "Action: ", "Next: ", "Limitation: "],
    "zh": ["观察：", "影响：", "行动：", "下一步：", "限制："],
    "ja": ["観察: ", "影響: ", "アクション: ", "次の対応: ", "制限: "],
}

_ENGLISH_LABELS = [
    "Observation:",
    "Impact:",
    "Action:",
    "Next:",
    "Limitation:",
    "Runtime:",
    "VRAM:",
    "Model size:",
    "Quantization:",
    "Streaming:",
    "Observed TTFT:",
    "Observed TPS:",
    "Observed total latency:",
    "Context tokens:",
    "TTFT variance:",
    "Containerized:",
    "Docker involved:",
    "Cold start observed:",
    "CPU fallback suspected:",
]


@pytest.mark.parametrize("language", ["en", "zh", "ja"])
def test_advise_endpoint_block_structure_is_fixed_across_languages(language):
    # Ruling acceptance: the five sections keep their order and count in
    # every language; only the label text changes.
    report = advise_endpoint(language=language, **_RICH)

    assert report.quick_wins
    for block in report.quick_wins:
        lines = block.splitlines()
        assert len(lines) == 5
        for line, prefix in zip(lines, _BLOCK_LABEL_PREFIXES[language]):
            assert line.startswith(prefix)


@pytest.mark.parametrize(
    "language, exempt",
    [
        # Japanese keeps "VRAM:" as the label, following the established
        # model-fit rendering; VRAM is a proper noun (an acronym), which
        # the ruling exempts from the no-residue rule.
        ("zh", []),
        ("ja", ["VRAM:"]),
    ],
)
def test_advise_endpoint_no_english_structural_labels_in_localized_output(language, exempt):
    report = advise_endpoint(language=language, **_RICH)
    rendered = render_optimization_report(report, language=language)

    for label in _ENGLISH_LABELS:
        if label in exempt:
            continue
        assert label not in rendered
