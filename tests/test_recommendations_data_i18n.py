# Data-layer i18n for recommendations (design doc
# INFERDOCTOR_I18N_DATA_LAYER_DESIGN, slice 4): recommend_stack generates
# the why, path, caveat, unknowns, and guidance text through TRANSLATIONS.
# The fit label, runtime, and model size class are data values, so they
# stay language-neutral in every language.
import pytest

import inferdoctor.core.recommendations as recommendations_module
from inferdoctor.cli import main
from inferdoctor.core.capacity import CapacityHardware
from inferdoctor.core.recommendations import recommend_stack, render_recommendation
from inferdoctor.i18n import TRANSLATIONS, t

DATA_KEYS = {k for k in TRANSLATIONS["en"] if k.startswith("recommend_data_")}


def test_recommend_data_keys_aligned_across_languages():
    assert len(DATA_KEYS) == 17
    for language in ("en", "zh", "ja"):
        assert DATA_KEYS <= set(TRANSLATIONS[language])
    # The full catalog stays aligned across languages.
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["zh"]) == set(
        TRANSLATIONS["ja"]
    )


def test_recommend_english_generation_is_byte_identical():
    result = recommend_stack(
        goal="customer-service", hardware="auto", vram_gib=24.0, language="en"
    )

    assert result.why == (
        "The recommendation balances your goal, preference, and available VRAM."
    )
    assert result.easiest_path == (
        "Use Ollama or LM Studio with an OpenAI-compatible endpoint, "
        "then create the customer-service template."
    )
    assert result.performance_path == (
        "Use vLLM or SGLang after confirming the endpoint with inferdoctor check."
    )
    assert result.caveats == (
        "Model size, context length, quantization, concurrent users, "
        "and runtime flags can change memory use."
    )
    assert result.unknowns == (
        "InferDoctor does not know which exact model, context length, "
        "prompt load, or server flags you will use yet."
    )
    assert result.use_case_guidance == [
        "LIKELY suitable for personal chatbot, customer service chatbot, "
        "document Q&A, restaurant ordering assistant, and a local "
        "OpenAI-compatible API.",
        "Template suggestion: customer-service with validate and "
        "smoke-test before calling a live endpoint.",
    ]
    # Neutral data values, asserted verbatim.
    assert result.fit_label == "LIKELY OK for a practical local demo"
    assert result.runtime == "Ollama"
    assert result.model_size_class == "7B or 14B quantized"


@pytest.mark.parametrize("language", ["zh", "ja"])
def test_recommend_data_localized_and_values_neutral(language):
    result_en = recommend_stack(
        goal="customer-service", hardware="auto", vram_gib=24.0, language="en"
    )
    result = recommend_stack(
        goal="customer-service", hardware="auto", vram_gib=24.0, language=language
    )

    # Authored generation text is localized through the catalog.
    assert result.why == t("recommend_data_why_detected", language)
    assert result.why != result_en.why
    assert result.easiest_path == t(
        "recommend_data_easiest_template", language, template="customer-service"
    )
    assert result.performance_path == t(
        "recommend_data_performance_ready", language
    )
    assert result.caveats == t("recommend_data_caveats", language)
    assert result.unknowns == t("recommend_data_unknowns", language)
    assert result.use_case_guidance == [
        t("recommend_data_guidance_memory_24", language),
        t(
            "recommend_data_guidance_goal_template",
            language,
            template="customer-service",
        ),
    ]
    # Data values stay verbatim in every language.
    assert result.fit_label == result_en.fit_label
    assert result.runtime == result_en.runtime
    assert result.model_size_class == result_en.model_size_class
    # The template id stays literal inside the localized path text.
    assert "customer-service" in result.easiest_path

    rendered = render_recommendation(result, language=language)
    assert result.why in rendered
    for item in result.use_case_guidance:
        assert "  - {0}".format(item) in rendered


def test_recommend_no_vram_why_and_guidance(monkeypatch):
    monkeypatch.setattr(
        recommendations_module,
        "detect_hardware",
        lambda *args, **kwargs: CapacityHardware(
            "x86_64", 32.0, 20.0, None, None, "detected"
        ),
    )

    result_en = recommend_stack(goal="document-qa", language="en")
    assert result_en.why == (
        "No reliable VRAM figure was provided, so the recommendation "
        "starts conservatively."
    )
    assert result_en.use_case_guidance[0] == (
        "MAYBE suitable until VRAM/RAM is provided; start with CPU-only "
        "experimentation or a small local chat."
    )
    assert result_en.use_case_guidance[1] == (
        "Template suggestion: local-doc-qa first; upgrade to Dify or a "
        "vector database after the endpoint is healthy."
    )

    result_ja = recommend_stack(goal="document-qa", language="ja")
    assert result_ja.why == t("recommend_data_why_conservative", "ja")
    assert result_ja.use_case_guidance[0] == t(
        "recommend_data_guidance_memory_none", "ja"
    )
    assert result_ja.use_case_guidance[1] == t(
        "recommend_data_guidance_goal_document_qa", "ja"
    )
    assert result_ja.fit_label == result_en.fit_label


def test_recommend_default_language_is_pinned_english(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")

    result = recommend_stack(goal="customer-service", vram_gib=24.0)

    assert result.why == (
        "The recommendation balances your goal, preference, and available VRAM."
    )


def test_recommend_cli_language_reaches_generation(capsys):
    exit_code = main(
        [
            "recommend",
            "--goal",
            "customer-service",
            "--vram",
            "24",
            "--language",
            "zh",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert t("recommend_data_why_detected", "zh") in output
    assert "The recommendation balances your goal" not in output
    # The fit label stays neutral even in the localized CLI output.
    assert "LIKELY OK for a practical local demo" in output
