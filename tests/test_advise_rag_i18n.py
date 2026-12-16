# Data-layer i18n for the RAG advisor (design doc
# INFERDOCTOR_I18N_DATA_LAYER_DESIGN, slice 7): advise_rag generates its
# situation value phrases, stage names, bottleneck sentences, quick-win
# body text, and caveats through TRANSLATIONS, mirroring the
# advise_endpoint slice. The situation field labels and the quick-win
# block labels (Observation:/Impact:/Action:/Next:/Limitation:) localize
# through the same table (hub Issue #42 ruling, question 3 / design
# section 7-5): the labels are presentation-only, the five block
# sections keep a fixed order and count, and nothing parses a block back
# by its label text. Commands and supplied values stay literal, and the
# generator default is pinned to English so unwired callers are
# byte-identical in every locale. The CLI dispatch keeps its strict
# resolution: only an explicit --language or a non-"auto" config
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
    assert len(DATA_KEYS) == 68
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
    "language, enabled, breakdown, largest_bottleneck, caveat, "
    "label_documents, label_rerank, label_streaming, label_budget, label_observation, label_next",
    [
        (
            "zh",
            "已启用",
            "流式生成 / 补全 36%, LLM TTFT 30%, 重排序 18%, 向量检索 11%, 文档加载 2%, 查询预处理 / 嵌入 1%, 上下文组装 1%, 元数据过滤 0%",
            "流式生成 / 补全 是所提供阶段中最大的一个，为 3000ms。",
            "此命令不运行检索、嵌入、重排序器或模型推理。",
            "文档数：",
            "重排序：",
            "流式传输：",
            "延迟预算（用户提供）：",
            "观察：",
            "下一步：",
        ),
        (
            "ja",
            "有効",
            "ストリーミング生成 / 補完 36%, LLM TTFT 30%, リランク 18%, ベクトル検索 11%, ドキュメント読み込み 2%, クエリ前処理 / 埋め込み 1%, コンテキスト組み立て 1%, メタデータフィルタリング 0%",
            "ストリーミング生成 / 補完 は提供されたステージの中で最大で、3000ms です。",
            "このコマンドは検索、埋め込み、リランカー、モデル推論を実行しません。",
            "ドキュメント数: ",
            "リランク: ",
            "ストリーミング: ",
            "レイテンシ予算（ユーザー提供）: ",
            "観察: ",
            "次の対応: ",
        ),
    ],
)
def test_advise_rag_localized_fields(
    language,
    enabled,
    breakdown,
    largest_bottleneck,
    caveat,
    label_documents,
    label_rerank,
    label_streaming,
    label_budget,
    label_observation,
    label_next,
):
    report = advise_rag(language=language, **_RICH)

    # Supplied values stay literal; field labels, value phrases, and
    # stage names localize.
    assert report.situation[0] == "{0}1000".format(label_documents)
    assert report.situation[3] == "{0}{1}".format(label_rerank, enabled)
    assert report.situation[12] == "{0}{1}".format(label_streaming, enabled)
    assert report.situation[15] == "{0}{1}".format(label_budget, breakdown)
    # Generated body text and block labels localize; commands do not.
    assert report.bottlenecks[0] == largest_bottleneck
    assert report.caveats[0] == caveat
    first_block = report.quick_wins[0]
    assert first_block.startswith(label_observation)
    assert "\n{0}inferdoctor optimize rag --retrieval-ms 900 --ttft 2.5\n".format(label_next) in first_block
    assert report.next_commands[-1] == "inferdoctor template create local-doc-qa --output ./local-doc-qa-demo"


@pytest.mark.parametrize(
    "language, not_provided, rerank_value, streaming_value, "
    "label_documents, label_rerank, label_retrieval, label_streaming, label_model_size, label_vram",
    [
        (
            "zh",
            "未提供",
            "未提供 / 已禁用",
            "未提供 / 可能已禁用",
            "文档数：",
            "重排序：",
            "检索延迟：",
            "流式传输：",
            "模型大小：",
            "显存：",
        ),
        (
            "ja",
            "未提供",
            "未提供 / 無効",
            "未提供 / 無効の可能性",
            "ドキュメント数: ",
            "リランク: ",
            "検索レイテンシ: ",
            "ストリーミング: ",
            "モデルサイズ: ",
            "VRAM: ",
        ),
    ],
)
def test_advise_rag_missing_value_phrases_localize(
    language,
    not_provided,
    rerank_value,
    streaming_value,
    label_documents,
    label_rerank,
    label_retrieval,
    label_streaming,
    label_model_size,
    label_vram,
):
    report = advise_rag(language=language)

    assert report.situation[0] == "{0}{1}".format(label_documents, not_provided)
    assert report.situation[3] == "{0}{1}".format(label_rerank, rerank_value)
    assert report.situation[4] == "{0}{1}".format(label_retrieval, not_provided)
    assert report.situation[12] == "{0}{1}".format(label_streaming, streaming_value)
    assert report.situation[13] == "{0}{1}".format(label_model_size, not_provided)
    assert report.situation[14] == "{0}{1}".format(label_vram, not_provided)


def test_advise_rag_streaming_block_localizes():
    report = advise_rag(language="zh")

    assert report.bottlenecks == ["在检索和生成期间，用户可能只能面对空白等待。"]
    assert report.quick_wins == [
        "观察：未确认已启用流式输出/进度提示。\n"
        "影响：在检索和生成期间，用户可能只能面对空白等待。\n"
        "行动：启用 SSE/流式输出，并在生成开始前展示检索进度。\n"
        "下一步：inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
        "限制：此命令无法验证你的前端进度 UI。"
    ]


def test_advise_rag_fallback_advice_localizes():
    report = advise_rag(streaming=True, language="ja")

    assert report.bottlenecks == [
        "提供された指標からは明らかな RAG のボトルネックは見えません。検索と生成を分けて測定してください。"
    ]
    assert report.quick_wins == [
        "観察: ステージごとの指標が不足しています。\n"
        "影響: 検索、リランク、コンテキスト組み立て、生成のどれが遅いのか分かりにくいです。\n"
        "アクション: 検索、リランク、プロンプト組み立て、TTFT、総回答レイテンシの周りにタイムスタンプを追加してください。\n"
        "次の対応: inferdoctor optimize rag --retrieval-ms 700 --ttft 2.5 --streaming\n"
        "制限: InferDoctor はあなたが提供した値だけを使います。"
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
    assert "1. 观察：LLM TTFT 在用户提供的延迟预算中占主导。" in output
    assert "- 文档数：1000" in output
    assert "下一步：inferdoctor optimize rag --retrieval-ms 0 --ttft 2.5" in output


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
    "Documents:",
    "Chunks:",
    "top_k:",
    "Rerank:",
    "Retrieval latency:",
    "Rerank latency:",
    "Embedding/query encoding latency:",
    "Metadata filtering latency:",
    "Document loading latency:",
    "Context assembly latency:",
    "Generation completion latency:",
    "Observed TTFT:",
    "Streaming:",
    "Model size:",
    "VRAM:",
    "Latency budget (user-provided):",
]


@pytest.mark.parametrize("language", ["en", "zh", "ja"])
def test_advise_rag_block_structure_is_fixed_across_languages(language):
    # Ruling acceptance: the five sections keep their order and count in
    # every language; only the label text changes.
    report = advise_rag(language=language, **_RICH)

    assert report.quick_wins
    for block in report.quick_wins:
        lines = block.splitlines()
        assert len(lines) == 5
        for line, prefix in zip(lines, _BLOCK_LABEL_PREFIXES[language]):
            assert line.startswith(prefix)


@pytest.mark.parametrize(
    "language, exempt",
    [
        # Japanese keeps "VRAM:" and "top_k:" as labels: VRAM is an
        # acronym and top_k is a parameter name — proper nouns, which
        # the ruling exempts from the no-residue rule (the model-fit
        # rendering already keeps "VRAM:" in Japanese).
        ("zh", []),
        ("ja", ["VRAM:", "top_k:"]),
    ],
)
def test_advise_rag_no_english_structural_labels_in_localized_output(language, exempt):
    report = advise_rag(language=language, **_RICH)
    rendered = render_optimization_report(report, language=language)

    for label in _ENGLISH_LABELS:
        if label in exempt:
            continue
        assert label not in rendered
