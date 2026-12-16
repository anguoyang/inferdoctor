# Data-layer i18n for the RAG advisor (design doc
# INFERDOCTOR_I18N_DATA_LAYER_DESIGN, slice 7): advise_rag generates its
# situation value phrases, stage names, bottleneck sentences, quick-win
# body text, and caveats through TRANSLATIONS, mirroring the
# advise_endpoint slice. The situation field labels and the quick-win
# block labels (Observation:/Impact:/Action:/Next:/Limitation:) stay
# English as structural prefixes, commands and supplied values stay
# literal, and the generator default is pinned to English so unwired
# callers are byte-identical in every locale. The CLI dispatch keeps its
# strict resolution: only an explicit --language or a non-"auto" config
# language reaches the generator.
import pytest

from inferdoctor.cli import main
from inferdoctor.core.optimize import advise_rag, render_optimization_report
from inferdoctor.i18n import TRANSLATIONS

DATA_KEYS = {k for k in TRANSLATIONS["en"] if k.startswith("optimize_rag_data_")}

_RICH = dict(
    docs=1000,
    chunks=5000,
    top_k=8,
    rerank=True,
    retrieval_ms=900,
    rerank_ms=1500,
    embedding_ms=120,
    filter_ms=30,
    doc_load_ms=200,
    context_build_ms=80,
    generation_ms=3000,
    ttft=2.5,
    streaming=True,
    model_size="14b",
    vram_gib=8,
)

_EXPECTED_SITUATION_EN = [
    "Documents: 1000",
    "Chunks: 5000",
    "top_k: 8",
    "Rerank: enabled",
    "Retrieval latency: 900ms",
    "Rerank latency: 1500ms",
    "Embedding/query encoding latency: 120ms",
    "Metadata filtering latency: 30ms",
    "Document loading latency: 200ms",
    "Context assembly latency: 80ms",
    "Generation completion latency: 3000ms",
    "Observed TTFT: 2.5s",
    "Streaming: enabled",
    "Model size: 14b",
    "VRAM: 8 GiB",
    "Latency budget (user-provided): streamed generation / completion 36%, LLM TTFT 30%, rerank 18%, vector retrieval 11%, document loading 2%, query preprocessing / embedding 1%, context assembly 1%, metadata filtering 0%",
]

_EXPECTED_BOTTLENECKS_EN = [
    "streamed generation / completion is the largest supplied stage at 3000ms.",
    "Retrieval latency is noticeable before generation begins.",
    "Reranking is adding significant pre-generation delay.",
    "top_k is high; too many chunks can inflate prompt size and hurt TTFT.",
    "Large chunk counts can slow retrieval if the index is not optimized or cached.",
    "Generation TTFT is high after retrieval.",
    "The generation model may be large for the available VRAM.",
]

_EXPECTED_CAVEATS_EN = [
    "This command does not run retrieval, embeddings, rerankers, or model inference.",
    "RAG UX depends on corpus shape, chunking, index type, reranker, prompt budget, model runtime, and UI progress events.",
]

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


def _clear_locale(monkeypatch, lang):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", lang)


def test_advise_rag_data_keys_aligned_across_languages():
    assert len(DATA_KEYS) == 56
    for language in ("en", "zh", "ja"):
        assert DATA_KEYS <= set(TRANSLATIONS[language])


def test_advise_rag_english_fields_are_byte_identical():
    report = advise_rag(**_RICH)

    assert report.title == "RAG UX Optimization Advice"
    assert report.situation == _EXPECTED_SITUATION_EN
    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN
    assert report.caveats == _EXPECTED_CAVEATS_EN
    assert report.quick_wins[0] == (
        "Observation: streamed generation / completion dominates the user-provided latency budget.\n"
        "Impact: Users feel this delay before or during answer generation.\n"
        "Action: Add stage-level progress messages and optimize this stage first.\n"
        "Next: inferdoctor optimize rag --retrieval-ms 900 --ttft 2.5\n"
        "Limitation: These percentages use only values supplied by the user; InferDoctor did not profile the pipeline."
    )
    assert report.next_commands[-1] == "inferdoctor template create local-doc-qa --output ./local-doc-qa-demo"


def test_advise_rag_default_language_is_pinned_to_english(monkeypatch):
    _clear_locale(monkeypatch, "zh_CN.UTF-8")

    report = advise_rag(**_RICH)

    assert report.situation == _EXPECTED_SITUATION_EN
    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN
    assert report.caveats == _EXPECTED_CAVEATS_EN


def test_advise_rag_auto_language_follows_locale(monkeypatch):
    _clear_locale(monkeypatch, "en_US.UTF-8")

    report = advise_rag(language="auto", **_RICH)

    assert report.bottlenecks == _EXPECTED_BOTTLENECKS_EN


@pytest.mark.parametrize(
    "language, enabled, breakdown, largest_bottleneck, caveat",
    [
        (
            "zh",
            "已启用",
            "流式生成 / 补全 36%, LLM TTFT 30%, 重排序 18%, 向量检索 11%, 文档加载 2%, 查询预处理 / 嵌入 1%, 上下文组装 1%, 元数据过滤 0%",
            "流式生成 / 补全 是所提供阶段中最大的一个，为 3000ms。",
            "此命令不运行检索、嵌入、重排序器或模型推理。",
        ),
        (
            "ja",
            "有効",
            "ストリーミング生成 / 補完 36%, LLM TTFT 30%, リランク 18%, ベクトル検索 11%, ドキュメント読み込み 2%, クエリ前処理 / 埋め込み 1%, コンテキスト組み立て 1%, メタデータフィルタリング 0%",
            "ストリーミング生成 / 補完 は提供されたステージの中で最大で、3000ms です。",
            "このコマンドは検索、埋め込み、リランカー、モデル推論を実行しません。",
        ),
    ],
)
def test_advise_rag_localized_fields(language, enabled, breakdown, largest_bottleneck, caveat):
    report = advise_rag(language=language, **_RICH)

    # Supplied values and field labels stay literal; value phrases and
    # stage names localize.
    assert report.situation[0] == "Documents: 1000"
    assert report.situation[3] == "Rerank: {0}".format(enabled)
    assert report.situation[12] == "Streaming: {0}".format(enabled)
    assert report.situation[15] == "Latency budget (user-provided): {0}".format(breakdown)
    # Generated body text localizes; block labels and commands do not.
    assert report.bottlenecks[0] == largest_bottleneck
    assert report.caveats[0] == caveat
    first_block = report.quick_wins[0]
    assert first_block.startswith("Observation: ")
    assert "\nNext: inferdoctor optimize rag --retrieval-ms 900 --ttft 2.5\n" in first_block
    assert report.next_commands[-1] == "inferdoctor template create local-doc-qa --output ./local-doc-qa-demo"


@pytest.mark.parametrize(
    "language, not_provided, rerank_value, streaming_value",
    [
        ("zh", "未提供", "未提供 / 已禁用", "未提供 / 可能已禁用"),
        ("ja", "未提供", "未提供 / 無効", "未提供 / 無効の可能性"),
    ],
)
def test_advise_rag_missing_value_phrases_localize(language, not_provided, rerank_value, streaming_value):
    report = advise_rag(language=language)

    assert report.situation[0] == "Documents: {0}".format(not_provided)
    assert report.situation[3] == "Rerank: {0}".format(rerank_value)
    assert report.situation[4] == "Retrieval latency: {0}".format(not_provided)
    assert report.situation[12] == "Streaming: {0}".format(streaming_value)
    assert report.situation[13] == "Model size: {0}".format(not_provided)
    assert report.situation[14] == "VRAM: {0}".format(not_provided)


def test_advise_rag_streaming_block_localizes():
    report = advise_rag(language="zh")

    assert report.bottlenecks == ["在检索和生成期间，用户可能只能面对空白等待。"]
    assert report.quick_wins == [
        "Observation: 未确认已启用流式输出/进度提示。\n"
        "Impact: 在检索和生成期间，用户可能只能面对空白等待。\n"
        "Action: 启用 SSE/流式输出，并在生成开始前展示检索进度。\n"
        "Next: inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
        "Limitation: 此命令无法验证你的前端进度 UI。"
    ]


def test_advise_rag_fallback_advice_localizes():
    report = advise_rag(streaming=True, language="ja")

    assert report.bottlenecks == [
        "提供された指標からは明らかな RAG のボトルネックは見えません。検索と生成を分けて測定してください。"
    ]
    assert report.quick_wins == [
        "Observation: ステージごとの指標が不足しています。\n"
        "Impact: 検索、リランク、コンテキスト組み立て、生成のどれが遅いのか分かりにくいです。\n"
        "Action: 検索、リランク、プロンプト組み立て、TTFT、総回答レイテンシの周りにタイムスタンプを追加してください。\n"
        "Next: inferdoctor optimize rag --retrieval-ms 700 --ttft 2.5 --streaming\n"
        "Limitation: InferDoctor はあなたが提供した値だけを使います。"
    ]


def test_advise_rag_fallback_advice_english_baseline():
    report = advise_rag(streaming=True)

    assert report.bottlenecks == [
        "No obvious RAG bottleneck from supplied metrics; measure retrieval and generation separately."
    ]
    assert report.quick_wins == [
        "Observation: Stage metrics are missing.\n"
        "Impact: It is hard to know whether retrieval, rerank, context assembly, or generation is slow.\n"
        "Action: Add timestamps around retrieval, rerank, prompt assembly, TTFT, and total answer latency.\n"
        "Next: inferdoctor optimize rag --retrieval-ms 700 --ttft 2.5 --streaming\n"
        "Limitation: InferDoctor only uses the values you provide."
    ]


def test_advise_rag_cli_localizes_generated_body(capsys):
    exit_code = main(_RAG_CLI_ARGS + ["--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "RAG UX 优化建议" in output
    assert "- LLM TTFT 是所提供阶段中最大的一个，为 2500ms。" in output
    assert "1. Observation: LLM TTFT 在用户提供的延迟预算中占主导。" in output
    assert "- Documents: 1000" in output
    assert "Next: inferdoctor optimize rag --retrieval-ms 0 --ttft 2.5" in output


def test_advise_rag_cli_uses_config_language_for_body(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: ja\n", encoding="utf-8")

    exit_code = main(_RAG_CLI_ARGS + ["--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "- LLM TTFT は提供されたステージの中で最大で、2500ms です。" in output


def test_advise_rag_cli_without_explicit_language_keeps_english_body(monkeypatch, capsys):
    # Generator-side regression guard: with no --language and no config
    # language, the CLI passes "en" to the generator, so the body stays
    # byte-identical English in every locale.
    _clear_locale(monkeypatch, "zh_CN.UTF-8")

    exit_code = main(_RAG_CLI_ARGS)

    output = capsys.readouterr().out
    assert exit_code == 0
    assert output == render_optimization_report(advise_rag(docs=1000, chunks=5000, top_k=8, ttft=2.5, streaming=True)) + "\n"
    assert "- LLM TTFT is the largest supplied stage at 2500ms." in output
