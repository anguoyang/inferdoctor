import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.model_fit import ModelFitResult, render_model_fit


def _result():
    return ModelFitResult(
        size_b=14.0,
        quant="q4",
        runtime="vllm",
        vram_gib=24.0,
        estimated_memory_gib=9.5,
        fit="LIKELY OK",
        reason="Available VRAM is several GiB above the simple memory estimate.",
        easiest_path=(
            "Try Ollama or LM Studio first with a quantized model size class "
            "that fits this estimate."
        ),
        performance_path=(
            "Use vLLM or SGLang only after endpoint and VRAM checks pass; "
            "tune context and concurrency carefully."
        ),
        caveat=(
            "There appears to be memory headroom, but context length and "
            "runtime settings still matter."
        ),
        unknowns=(
            "This estimate does not know exact model architecture, context "
            "length, KV cache size, batch size, or runtime flags."
        ),
        use_cases=[
            "Likely suitable for customer service chatbot, document Q&A, and local OpenAI-compatible API demos when endpoint checks pass.",
            "Maybe suitable for small team RAG depending on context length and embedding workload.",
        ],
    )


def _bare_result():
    return ModelFitResult(
        size_b=7.0,
        quant="q8",
        runtime=None,
        vram_gib=None,
        estimated_memory_gib=8.0,
        fit="MAYBE",
        reason="No VRAM figure was available, so this is only a rough memory class estimate.",
        easiest_path=(
            "Try Ollama or LM Studio first with a quantized model size class "
            "that fits this estimate."
        ),
        performance_path=(
            "Use vLLM or SGLang only after endpoint and VRAM checks pass; "
            "tune context and concurrency carefully."
        ),
        caveat="Use --vram for a clearer estimate. CPU-only fallback may work but can be slow.",
        unknowns=(
            "This estimate does not know exact model architecture, context "
            "length, KV cache size, batch size, or runtime flags."
        ),
        use_cases=[
            "Likely suitable for personal chatbot, restaurant ordering assistant, and customer service demos."
        ],
    )


_EXPECTED_EN = "\n".join(
    [
        "InferDoctor Model Fit Advisor",
        "=" * 57,
        "Heuristic estimate only. This is not a benchmark.",
        "",
        "Request:",
        "  Model size: 14B",
        "  Quantization: Q4",
        "  Runtime: vllm",
        "  VRAM: 24 GiB",
        "",
        "Estimate:",
        "  Estimated memory: 9.5 GiB",
        "  Fit: LIKELY OK",
        "  Why: Available VRAM is several GiB above the simple memory estimate.",
        "",
        "Runtime guidance:",
        "  Easiest path: Try Ollama or LM Studio first with a quantized model size class that fits this estimate.",
        "  Performance path: Use vLLM or SGLang only after endpoint and VRAM checks pass; tune context and concurrency carefully.",
        "",
        "Use-case guidance:",
        "  - Likely suitable for customer service chatbot, document Q&A, and local OpenAI-compatible API demos when endpoint checks pass.",
        "  - Maybe suitable for small team RAG depending on context length and embedding workload.",
        "",
        "Memory caveats:",
        "  There appears to be memory headroom, but context length and runtime settings still matter.",
        "",
        "What InferDoctor does not know yet:",
        "  This estimate does not know exact model architecture, context length, KV cache size, batch size, or runtime flags.",
        "",
        "Next commands:",
        "  inferdoctor capacity --model-size 14b --quant q4 --runtime vllm",
        "  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
        "  inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1",
    ]
)


def test_model_fit_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_model_fit(_result(), language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_model_fit(_result())
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, size_line, fit_line, why_prefix, next_label",
    [
        (
            "en",
            "InferDoctor Model Fit Advisor",
            "  Model size: 14B",
            "  Fit: LIKELY OK",
            "  Why: ",
            "Next commands:",
        ),
        (
            "zh",
            "InferDoctor 模型适配顾问",
            "  模型大小：14B",
            "  适配结论：LIKELY OK",
            "  原因：",
            "后续命令：",
        ),
        (
            "ja",
            "InferDoctor モデル適合アドバイザー",
            "  モデルサイズ: 14B",
            "  適合判定: LIKELY OK",
            "  理由: ",
            "次のコマンド:",
        ),
    ],
)
def test_model_fit_localization_and_data_preservation(
    language, title, size_line, fit_line, why_prefix, next_label
):
    result = _result()
    original = copy.deepcopy(result)

    rendered = render_model_fit(result, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert size_line in rendered
    # The fit verdict is a status value and stays language-neutral.
    assert fit_line in rendered
    # Guidance/reason text is data-layer content and stays verbatim.
    assert "{0}Available VRAM is several GiB above the simple memory estimate.".format(why_prefix) in rendered
    assert "  - Likely suitable for customer service chatbot, document Q&A, and local OpenAI-compatible API demos when endpoint checks pass." in rendered
    assert "  There appears to be memory headroom, but context length and runtime settings still matter." in rendered
    # Next-command lines are literal commands in every language.
    assert next_label in rendered
    assert "  inferdoctor capacity --model-size 14b --quant q4 --runtime vllm" in rendered
    assert result == original


@pytest.mark.parametrize(
    "language, runtime_line, vram_line",
    [
        ("en", "  Runtime: generic", "  VRAM: unknown"),
        ("zh", "  运行时：通用", "  显存：未知"),
        ("ja", "  ランタイム: 汎用", "  VRAM: 不明"),
    ],
)
def test_model_fit_localizes_render_fallbacks(language, runtime_line, vram_line):
    rendered = render_model_fit(_bare_result(), language=language)

    assert runtime_line in rendered
    assert vram_line in rendered
    assert "  inferdoctor capacity --model-size 7b --quant q8" in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 模型适配顾问"),
        ("ja_JP.UTF-8", "InferDoctor モデル適合アドバイザー"),
    ],
)
def test_model_fit_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_model_fit(_result())

    assert rendered.startswith(expected_title)


def test_model_fit_cli_accepts_language_flag(capsys):
    exit_code = main(
        ["model", "fit", "--size", "14b", "--quant", "q4", "--vram", "24", "--language", "zh"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 模型适配顾问" in output
    assert "  模型大小：14B" in output


def test_model_fit_cli_accepts_global_language_flag(capsys):
    exit_code = main(
        ["--language", "ja", "model", "fit", "--size", "7b", "--vram", "8"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor モデル適合アドバイザー" in output


def test_model_fit_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["model", "fit", "--size", "7b", "--vram", "8", "--config", str(config_path)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 模型适配顾问" in output


def test_model_fit_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "model",
            "fit",
            "--size",
            "7b",
            "--vram",
            "8",
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor モデル適合アドバイザー" in output
