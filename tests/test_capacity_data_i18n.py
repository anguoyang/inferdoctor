# Data-layer i18n for capacity (design doc INFERDOCTOR_I18N_DATA_LAYER_DESIGN,
# slice 3): estimate_capacity / estimate_requested_model generate the row
# notes through TRANSLATIONS. Workload names and readiness verdicts are
# data values, so they stay language-neutral in every language.
import pytest

import inferdoctor.core.capacity as capacity_module
from inferdoctor.cli import main
from inferdoctor.core.capacity import (
    CapacityHardware,
    CapacityRequest,
    estimate_capacity,
    estimate_requested_model,
    render_capacity,
)
from inferdoctor.i18n import TRANSLATIONS, t

DATA_KEYS = {k for k in TRANSLATIONS["en"] if k.startswith("capacity_data_")}


def _hardware(**overrides):
    values = dict(
        architecture="x86_64",
        total_ram_gib=32.0,
        available_ram_gib=20.0,
        vram_gib=24.0,
        gpu_name="Example GPU",
        vram_source="override",
    )
    values.update(overrides)
    return CapacityHardware(**values)


_REQUEST = CapacityRequest(model_size_b=14.0, quant="q4", runtime="ollama")

# (workload, readiness, note key, format kwargs) for _hardware() + _REQUEST.
_EXPECTED_ROWS = [
    (
        "Requested 14B Q4 on ollama",
        "LIKELY OK",
        "capacity_data_note_requested_headroom",
        dict(quant="Q4", required=12.1, memory_label="VRAM"),
    ),
    (
        "Use case: personal chatbot",
        "LIKELY OK",
        "capacity_data_note_uc_personal_chatbot",
        {},
    ),
    (
        "Use case: customer service",
        "LIKELY OK",
        "capacity_data_note_uc_customer_service",
        {},
    ),
    (
        "Use case: document Q&A",
        "LIKELY OK",
        "capacity_data_note_uc_document_qa",
        {},
    ),
    (
        "Use case: restaurant ordering",
        "LIKELY OK",
        "capacity_data_note_uc_restaurant_ordering",
        {},
    ),
    ("Use case: local API", "LIKELY OK", "capacity_data_note_uc_local_api", {}),
    (
        "Use case: small team RAG",
        "LIKELY OK",
        "capacity_data_note_uc_small_team_rag",
        {},
    ),
    (
        "Use case: CPU-only experiments",
        "LIKELY OK",
        "capacity_data_note_uc_cpu_only",
        {},
    ),
    (
        "Use case: GPU optimized serving",
        "LIKELY OK",
        "capacity_data_note_uc_gpu_serving",
        {},
    ),
    ("CPU-only local AI", "POSSIBLE", "capacity_data_note_cpu_only_row", {}),
    ("Small local chat models", "LIKELY OK", "capacity_data_note_small_chat", {}),
    ("7B/8B quantized models", "LIKELY OK", "capacity_data_note_7b", {}),
    ("14B quantized models", "LIKELY OK", "capacity_data_note_14b", {}),
    ("32B quantized models", "MAYBE", "capacity_data_note_32b", {}),
    ("vLLM FP16 serving", "LIKELY OK", "capacity_data_note_vllm_headroom", {}),
    ("Ollama quantized usage", "LIKELY OK", "capacity_data_note_ollama", {}),
]


def test_capacity_data_keys_aligned_across_languages():
    assert len(DATA_KEYS) == 21
    for language in ("en", "zh", "ja"):
        assert DATA_KEYS <= set(TRANSLATIONS[language])
    # The full catalog stays aligned across languages.
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["zh"]) == set(
        TRANSLATIONS["ja"]
    )


def test_capacity_english_generation_is_byte_identical():
    rows = estimate_capacity(_hardware(), _REQUEST, language="en")

    assert len(rows) == len(_EXPECTED_ROWS)
    for row, (workload, readiness, note_key, kwargs) in zip(rows, _EXPECTED_ROWS):
        assert row.workload == workload
        assert row.readiness == readiness
        assert row.note == t(note_key, "en", **kwargs)
    # Spot-check the exact pre-localization English wording.
    assert rows[0].note == "Estimated Q4 need is about 12.1 GiB; VRAM has headroom."
    assert rows[11].note == "Heuristic assumes Q4-style quantization."


@pytest.mark.parametrize("language", ["zh", "ja"])
def test_capacity_notes_localized_names_and_verdicts_neutral(language):
    rows_en = estimate_capacity(_hardware(), _REQUEST, language="en")
    rows = estimate_capacity(_hardware(), _REQUEST, language=language)

    assert len(rows) == len(rows_en)
    for row, row_en, (_, _, note_key, kwargs) in zip(
        rows, rows_en, _EXPECTED_ROWS
    ):
        # Workload names and readiness verdicts stay verbatim.
        assert row.workload == row_en.workload
        assert row.readiness == row_en.readiness
        # Notes are estimate-layer content and are localized.
        assert row.note == t(note_key, language, **kwargs)
        assert row.note != row_en.note


def test_capacity_requested_model_no_memory_note():
    hardware = _hardware(total_ram_gib=None, vram_gib=None)

    row_en = estimate_requested_model(hardware, _REQUEST, language="en")
    assert row_en is not None
    assert row_en.readiness == "UNKNOWN"
    assert row_en.note == "No memory figure was available for this heuristic."

    row_zh = estimate_requested_model(hardware, _REQUEST, language="zh")
    assert row_zh is not None
    assert row_zh.readiness == "UNKNOWN"
    assert row_zh.note == t("capacity_data_note_requested_no_memory", "zh")


def test_capacity_render_threads_language_into_notes(monkeypatch):
    monkeypatch.setattr(
        capacity_module, "detect_hardware", lambda **kwargs: _hardware()
    )

    rendered = render_capacity(
        model_size_b="14b", quant="q4", runtime="ollama", language="zh"
    )

    assert t("capacity_data_note_7b", "zh") in rendered
    assert "Heuristic assumes Q4-style quantization." not in rendered
    # Workload names and readiness verdicts stay verbatim in the table.
    assert "7B/8B quantized models" in rendered
    assert "LIKELY OK" in rendered


def test_capacity_default_language_is_pinned_english(monkeypatch):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "ja_JP.UTF-8")

    rows = estimate_capacity(_hardware(), _REQUEST)

    assert rows[11].note == "Heuristic assumes Q4-style quantization."


def test_capacity_cli_language_reaches_generation(capsys):
    exit_code = main(["capacity", "--vram", "24", "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert t("capacity_data_note_7b", "ja") in output
    assert "Heuristic assumes Q4-style quantization." not in output
