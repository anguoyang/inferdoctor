# Data-layer i18n for model fit (design doc INFERDOCTOR_I18N_DATA_LAYER_DESIGN,
# slice 2): estimate_model_fit generates the reason, caveat, path, unknowns,
# and use-case text through TRANSLATIONS. The fit verdict is a data value
# compared in code, so it stays language-neutral in every language.
import pytest

import inferdoctor.core.model_fit as model_fit_module
from inferdoctor.cli import main
from inferdoctor.core.capacity import CapacityHardware
from inferdoctor.core.model_fit import estimate_model_fit, render_model_fit
from inferdoctor.i18n import TRANSLATIONS, t

DATA_KEYS = {k for k in TRANSLATIONS["en"] if k.startswith("model_fit_data_")}

_EASIEST = (
    "Try Ollama or LM Studio first with a quantized model size class "
    "that fits this estimate."
)
_PERFORMANCE = (
    "Use vLLM or SGLang only after endpoint and VRAM checks pass; "
    "tune context and concurrency carefully."
)
_UNKNOWNS = (
    "This estimate does not know exact model architecture, context "
    "length, KV cache size, batch size, or runtime flags."
)

# (kwargs, fit, reason key, caveat key, use-case keys)
_CASES = [
    (
        dict(size="7b", quant="q4", runtime="vllm", vram_gib=24.0),
        "LIKELY OK",
        "model_fit_data_reason_headroom",
        "model_fit_data_caveat_headroom",
        ("model_fit_data_use_case_small_1", "model_fit_data_use_case_small_2"),
    ),
    (
        dict(size="14b", quant="q4", runtime=None, vram_gib=12.0),
        "MAYBE",
        "model_fit_data_reason_close",
        "model_fit_data_caveat_close",
        ("model_fit_data_use_case_mid_1", "model_fit_data_use_case_mid_2"),
    ),
    (
        dict(size="32b", quant="q8", runtime=None, vram_gib=8.0),
        "UNLIKELY",
        "model_fit_data_reason_exceeds",
        "model_fit_data_caveat_exceeds",
        (
            "model_fit_data_use_case_unlikely_1",
            "model_fit_data_use_case_unlikely_2",
        ),
    ),
]


def test_model_fit_data_keys_aligned_across_languages():
    assert len(DATA_KEYS) == 19
    for language in ("en", "zh", "ja"):
        assert DATA_KEYS <= set(TRANSLATIONS[language])
    # The full catalog stays aligned across languages.
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["zh"]) == set(
        TRANSLATIONS["ja"]
    )


@pytest.mark.parametrize("kwargs, fit, reason_key, caveat_key, use_case_keys", _CASES)
def test_model_fit_english_generation_is_byte_identical(
    kwargs, fit, reason_key, caveat_key, use_case_keys
):
    result = estimate_model_fit(**kwargs, language="en")

    assert result.fit == fit
    assert result.reason == t(reason_key, "en", estimated=result.estimated_memory_gib)
    assert result.caveat == t(caveat_key, "en")
    assert result.easiest_path == _EASIEST
    assert result.performance_path == _PERFORMANCE
    assert result.unknowns == _UNKNOWNS
    assert result.use_cases == [t(key, "en") for key in use_case_keys]


def test_model_fit_no_vram_english_baseline(monkeypatch):
    monkeypatch.setattr(
        model_fit_module,
        "detect_hardware",
        lambda *args, **kwargs: CapacityHardware(
            "x86_64", 32.0, 20.0, None, None, "detected"
        ),
    )

    result = estimate_model_fit(size="7b", language="en")

    assert result.fit == "MAYBE"
    assert result.reason == (
        "No VRAM figure was available, so this is only a rough memory "
        "class estimate."
    )
    assert result.caveat == (
        "Use --vram for a clearer estimate. CPU-only fallback may work "
        "but can be slow."
    )


@pytest.mark.parametrize("language", ["zh", "ja"])
@pytest.mark.parametrize("kwargs, fit, reason_key, caveat_key, use_case_keys", _CASES)
def test_model_fit_data_localized_and_verdict_neutral(
    language, kwargs, fit, reason_key, caveat_key, use_case_keys
):
    result = estimate_model_fit(**kwargs, language=language)

    # Authored generation text is localized through the catalog.
    assert result.reason == t(
        reason_key, language, estimated=result.estimated_memory_gib
    )
    assert result.caveat == t(caveat_key, language)
    assert result.easiest_path == t("model_fit_data_easiest_path", language)
    assert result.performance_path == t("model_fit_data_performance_path", language)
    assert result.unknowns == t("model_fit_data_unknowns", language)
    assert result.use_cases == [t(key, language) for key in use_case_keys]
    # The localized text actually differs from the English text.
    assert result.reason != t(reason_key, "en", estimated=result.estimated_memory_gib)
    # The fit verdict is a data value and stays neutral.
    assert result.fit == fit

    rendered = render_model_fit(result, language=language)
    assert result.reason in rendered
    assert result.caveat in rendered
    for item in result.use_cases:
        assert "  - {0}".format(item) in rendered


def test_model_fit_default_language_is_pinned_english(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")

    result = estimate_model_fit(size="7b", quant="q4", runtime="vllm", vram_gib=24.0)

    assert result.reason == (
        "Available VRAM is several GiB above the simple memory estimate."
    )
    assert result.caveat == (
        "There appears to be memory headroom, but context length and "
        "runtime settings still matter."
    )


def test_model_fit_cli_language_reaches_generation(capsys):
    exit_code = main(
        ["model", "fit", "--size", "7b", "--vram", "24", "--language", "zh"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert t("model_fit_data_reason_headroom", "zh") in output
    assert t("model_fit_data_caveat_headroom", "zh") in output
    assert "Available VRAM is several GiB above" not in output
