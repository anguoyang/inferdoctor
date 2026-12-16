import pytest

from inferdoctor.cli import main
from inferdoctor.core.optimize import advise_endpoint, advise_rag, render_optimization_report


_EXPECTED_RAG_EN = "\n".join(
    [
        "RAG UX Optimization Advice",
        "=" * 57,
        "Current situation:",
        "- Documents: 1000",
        "- Chunks: 5000",
        "- top_k: 8",
        "- Rerank: not provided / disabled",
        "- Retrieval latency: not provided",
        "- Rerank latency: not provided",
        "- Embedding/query encoding latency: not provided",
        "- Metadata filtering latency: not provided",
        "- Document loading latency: not provided",
        "- Context assembly latency: not provided",
        "- Generation completion latency: not provided",
        "- Observed TTFT: 2.5s",
        "- Streaming: enabled",
        "- Model size: not provided",
        "- VRAM: not provided",
        "- Latency budget (user-provided): LLM TTFT 100%",
        "",
        "Likely bottlenecks:",
        "- LLM TTFT is the largest supplied stage at 2500ms.",
        "- top_k is high; too many chunks can inflate prompt size and hurt TTFT.",
        "- Large chunk counts can slow retrieval if the index is not optimized or cached.",
        "- Generation TTFT is high after retrieval.",
        "",
        "Recommended quick wins:",
        "1. Observation: LLM TTFT dominates the user-provided latency budget.",
        "   Impact: Users feel this delay before or during answer generation.",
        "   Action: Add stage-level progress messages and optimize this stage first.",
        "   Next: inferdoctor optimize rag --retrieval-ms 0 --ttft 2.5",
        "   Limitation: These percentages use only values supplied by the user; InferDoctor did not profile the pipeline.",
        "2. Observation: top_k is high.",
        "   Impact: Too many chunks inflate prompt size, citations, and TTFT.",
        "   Action: Start with top_k=4 or top_k=5, then increase only if answer quality needs it.",
        "   Next: inferdoctor optimize rag --top-k 4 --streaming",
        "   Limitation: Some corpora need higher recall; validate answer quality.",
        "3. Observation: Chunk count is large.",
        "   Impact: Retrieval and duplicate/noisy chunks can slow context construction.",
        "   Action: Check chunk size, deduplicate chunks, cache the index, and avoid too many citations.",
        "   Next: inferdoctor optimize rag --chunks 5000 --top-k 8",
        "   Limitation: Chunk count alone does not prove retrieval is slow.",
        "4. Observation: LLM TTFT is high after retrieval.",
        "   Impact: Users may wait silently after documents are found.",
        "   Action: Reduce context budget and prompt size, warm up the endpoint, and stream generation.",
        "   Next: inferdoctor optimize endpoint --streaming --ttft 2.5",
        "   Limitation: TTFT depends on runtime cache state, model size, and prompt length.",
        "",
        "Safe next commands:",
        "- inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
        "- inferdoctor optimize endpoint --streaming --ttft 2.5",
        "- inferdoctor template create local-doc-qa --output ./local-doc-qa-demo",
        "",
        "What InferDoctor cannot know yet:",
        "- This command does not run retrieval, embeddings, rerankers, or model inference.",
        "- RAG UX depends on corpus shape, chunking, index type, reranker, prompt budget, model runtime, and UI progress events.",
    ]
)


_RAG_CLI_ARGS = [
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
]


def _rag_report():
    return advise_rag(docs=1000, chunks=5000, top_k=8, ttft=2.5, streaming=True)


def _clear_locale(monkeypatch, lang):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", lang)


def test_optimize_rag_english_output_is_byte_identical(monkeypatch):
    assert render_optimization_report(_rag_report(), language="en") == _EXPECTED_RAG_EN
    # The default call (no language) must stay byte-identical too: the shared
    # renderer's default is pinned to English.
    assert render_optimization_report(_rag_report()) == _EXPECTED_RAG_EN

    _clear_locale(monkeypatch, "zh_CN.UTF-8")
    assert render_optimization_report(_rag_report()) == _EXPECTED_RAG_EN


@pytest.mark.parametrize(
    "language, title, situation, bottlenecks, quick_wins, next_commands, caveats",
    [
        (
            "en",
            "RAG UX Optimization Advice",
            "Current situation:",
            "Likely bottlenecks:",
            "Recommended quick wins:",
            "Safe next commands:",
            "What InferDoctor cannot know yet:",
        ),
        (
            "zh",
            "RAG UX 优化建议",
            "当前情况：",
            "可能的瓶颈：",
            "推荐的快速改进：",
            "可安全执行的下一步命令：",
            "InferDoctor 目前尚不了解的情况：",
        ),
        (
            "ja",
            "RAG UX 最適化アドバイス",
            "現在の状況:",
            "考えられるボトルネック:",
            "推奨クイックウィン:",
            "安全な次のコマンド:",
            "InferDoctor がまだ把握できていないこと:",
        ),
    ],
)
def test_optimize_rag_localization_and_data_preservation(
    language, title, situation, bottlenecks, quick_wins, next_commands, caveats
):
    rendered = render_optimization_report(_rag_report(), language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert situation in rendered
    assert bottlenecks in rendered
    assert quick_wins in rendered
    assert next_commands in rendered
    assert caveats in rendered
    # Advisor-generated data text stays verbatim in every language.
    assert "- Documents: 1000" in rendered
    assert "- top_k is high; too many chunks can inflate prompt size and hurt TTFT." in rendered
    assert "1. Observation: LLM TTFT dominates the user-provided latency budget." in rendered
    assert "   Limitation: Chunk count alone does not prove retrieval is slow." in rendered
    assert "- inferdoctor template create local-doc-qa --output ./local-doc-qa-demo" in rendered
    assert "- This command does not run retrieval, embeddings, rerankers, or model inference." in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "RAG UX 优化建议"),
        ("ja_JP.UTF-8", "RAG UX 最適化アドバイス"),
    ],
)
def test_optimize_rag_auto_language_follows_locale(monkeypatch, locale, expected_title):
    _clear_locale(monkeypatch, locale)

    rendered = render_optimization_report(_rag_report(), language="auto")

    assert rendered.startswith(expected_title)


def test_optimize_rag_cli_accepts_language_flag(capsys):
    exit_code = main(_RAG_CLI_ARGS + ["--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 优化建议" in output
    assert "当前情况：" in output
    # Supplied values stay literal; advisor-generated data localizes
    # together with the frame under an explicit language, including the
    # situation field labels (Issue #42 ruling, Q3).
    assert "- 文档数：1000" in output
    assert "- 此命令不运行检索、嵌入、重排序器或模型推理。" in output


def test_optimize_rag_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja"] + _RAG_CLI_ARGS)

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 最適化アドバイス" in output


def test_optimize_rag_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(_RAG_CLI_ARGS + ["--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 优化建议" in output


def test_optimize_rag_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(_RAG_CLI_ARGS + ["--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 最適化アドバイス" in output


def test_optimize_rag_cli_without_language_is_byte_identical(monkeypatch, capsys):
    # Regression guard: with no --language and no config language, the RAG
    # report must render exactly as before in every locale (the shared
    # renderer's default is pinned to English).
    _clear_locale(monkeypatch, "zh_CN.UTF-8")

    exit_code = main(_RAG_CLI_ARGS)

    output = capsys.readouterr().out
    assert exit_code == 0
    assert output == _EXPECTED_RAG_EN + "\n"


def test_optimize_rag_cli_config_without_language_is_byte_identical(
    monkeypatch, tmp_path, capsys
):
    _clear_locale(monkeypatch, "zh_CN.UTF-8")
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("timeout: 5\n", encoding="utf-8")

    exit_code = main(_RAG_CLI_ARGS + ["--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert output == _EXPECTED_RAG_EN + "\n"


def test_optimize_rag_wiring_does_not_change_endpoint(capsys):
    # The shared renderer's endpoint path is unaffected: its default call
    # still renders the English frame and its CLI flag still localizes.
    endpoint_report = advise_endpoint(runtime="vllm", vram_gib=24, model_size="14b", quant="q4")
    assert render_optimization_report(endpoint_report).startswith(
        "Endpoint UX Optimization Advice\n"
    )
    assert render_optimization_report(_rag_report(), language="zh").startswith(
        "RAG UX 优化建议\n"
    )
    assert render_optimization_report(endpoint_report).startswith(
        "Endpoint UX Optimization Advice\n"
    )

    exit_code = main(["optimize", "endpoint", "--runtime", "vllm", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "端点 UX 优化建议" in output
