"""Data-layer i18n for provider compare (B-lite, hub ruling CLAUDE-20261216-OSS-03).

The result dict keeps the canonical English ``summary`` / ``observations``
/ ``limitations`` text in every language; generation attaches stable
``summary_key``/``summary_args`` (checks), ``observation_keys``
(observations), and ``limitation_keys`` (limitations) fields so renderers
and JSON consumers can resolve localized text. The payload itself is
identical across languages.
"""
import copy
import json

import pytest

from inferdoctor.core.openai_compatible import (
    OpenAICompatibleResponse,
    OpenAICompatibleTransportError,
)
from inferdoctor.core.provider_compare import (
    PROVIDER_COMPARE_SCHEMA_VERSION,
    _localized_text,
    render_provider_compare,
    run_provider_compare,
)
from inferdoctor.core.providers import (
    custom_openai_compatible_target,
    get_provider_preset,
    provider_target_from_preset,
)
from inferdoctor.core.rag import RAG_CASE_SCHEMA_VERSION
from inferdoctor.i18n import TRANSLATIONS

ADDITIVE_TOP = {"observation_keys", "limitation_keys"}
ADDITIVE_TARGET = {"limitation_keys"}
ADDITIVE_CHECK = {"summary_key", "summary_args"}
OLD_TOP_KEYS = {
    "schema_version",
    "timestamp",
    "inferdoctor_version",
    "status",
    "workload",
    "target_order",
    "targets",
    "differences",
    "observations",
    "recommendations",
    "limitations",
}
OLD_TARGET_KEYS = {
    "target",
    "status",
    "workload_sha256",
    "request_attempted",
    "request_sent",
    "checks",
    "models_probe",
    "invocation",
    "metrics",
    "quality",
    "first_broken_layer",
    "first_broken_layer_status",
    "pricing",
    "cost",
    "limitations",
}


def _case():
    return {
        "schema_version": RAG_CASE_SCHEMA_VERSION,
        "case_id": "provider-compare-data-i18n",
        "question": "State the fictional return and defect policy codes.",
        "language": "en",
        "category": "deterministic-provider-comparison",
        "why_bad": "A missing policy code is objectively wrong.",
        "current_answer": "",
        "expected_answer": "RETURN-14 and DEFECT-30 apply.",
        "expected_sources": [],
        "required_facts": [
            {
                "fact_id": "return-code",
                "description": "Return policy code",
                "match_terms": ["RETURN-14"],
                "match_mode": "exact_phrase",
            },
            {
                "fact_id": "defect-code",
                "description": "Defect policy code",
                "match_terms": ["DEFECT-30"],
                "match_mode": "exact_phrase",
            },
        ],
        "forbidden_claims": [],
        "expected_behavior": "Return only the supported fictional policy codes.",
        "metadata": {"fixture": True},
    }


def _response(status=200, data=None, elapsed_ms=20, valid=True):
    return OpenAICompatibleResponse(
        url="https://fixture.invalid/v1",
        status=status,
        json_data=data,
        json_valid=valid,
        elapsed_ms=elapsed_ms,
        body_bytes=40,
    )


def _targets(custom_label="Local vLLM"):
    preset = get_provider_preset("orcarouter")
    return [
        provider_target_from_preset(preset, model="orcarouter/free"),
        custom_openai_compatible_target(
            target_id="local",
            display_name=custom_label,
            base_url="http://127.0.0.1:8000/v1",
            model="local-model",
        ),
    ]


def _install(monkeypatch, *, models=None, chat=None):
    def default_models(endpoint, *, timeout, api_key=None):
        model = "orcarouter/free" if "orcarouter" in endpoint else "local-model"
        return _response(data={"data": [{"id": model}]})

    def default_chat(endpoint, *, payload, timeout, api_key=None):
        latency = 1400 if "orcarouter" in endpoint else 900
        return _response(
            data={
                "choices": [
                    {"message": {"content": "RETURN-14 and DEFECT-30 apply."}}
                ]
            },
            elapsed_ms=latency,
        )

    monkeypatch.setattr(
        "inferdoctor.core.provider_compare.list_models", models or default_models
    )
    monkeypatch.setattr(
        "inferdoctor.core.provider_compare.create_chat_completion",
        chat or default_chat,
    )


def _run(monkeypatch, **kwargs):
    return run_provider_compare(
        _targets(kwargs.pop("custom_label", "Local vLLM")),
        _case(),
        api_keys={"orcarouter": "fixture-key"},
        allow_public=True,
        **kwargs,
    )


def test_data_keys_aligned_across_languages():
    key_sets = {
        language: {
            key
            for key in TRANSLATIONS[language]
            if key.startswith("provider_compare_data_")
        }
        for language in ("en", "zh", "ja")
    }
    assert key_sets["en"]
    assert key_sets["zh"] == key_sets["en"]
    assert key_sets["ja"] == key_sets["en"]


def test_generated_result_shape_is_additive_only(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch)

    # Schema version is unchanged: the change is additive fields only.
    assert result["schema_version"] == PROVIDER_COMPARE_SCHEMA_VERSION
    assert set(result) == OLD_TOP_KEYS | ADDITIVE_TOP
    for target in result["targets"]:
        assert set(target) == OLD_TARGET_KEYS | ADDITIVE_TARGET
        # Pre-existing list fields keep their original types.
        assert all(isinstance(item, str) for item in target["limitations"])
        assert len(target["limitation_keys"]) == len(target["limitations"])
        for check in target["checks"].values():
            assert set(check) <= {"status", "summary", "evidence"} | ADDITIVE_CHECK
            assert isinstance(check["summary"], str)
    assert all(isinstance(item, str) for item in result["observations"])
    assert len(result["observation_keys"]) == len(result["observations"])
    assert len(result["limitation_keys"]) == len(result["limitations"])


def test_english_fields_match_pre_change_fixture(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch)

    first = result["targets"][0]
    assert first["checks"]["endpoint"]["summary"] == (
        "The endpoint category was explicitly permitted."
    )
    assert first["checks"]["connectivity"]["summary"] == (
        "The same-workload chat request returned an HTTP response."
    )
    assert first["checks"]["model_catalog"]["summary"] == (
        "The selected model was present in the returned catalog."
    )
    assert first["checks"]["generation"]["summary"] == (
        "A usable answer was returned and evaluated in memory "
        "without retaining its content."
    )
    assert first["checks"]["verification"]["summary"] == (
        "All available deterministic answer checks passed."
    )
    assert result["observations"] == [
        "OrcaRouter satisfied all available deterministic case requirements in this run.",
        "Local vLLM satisfied all available deterministic case requirements in this run.",
        "Observed total latency in this bounded run: OrcaRouter=1400 ms, "
        "Local vLLM=900 ms. This single observation is not a benchmark.",
    ]
    # Every keyed check resolves back to its canonical English summary.
    for target in result["targets"]:
        for check in target["checks"].values():
            if "summary_key" in check:
                assert (
                    _localized_text(
                        check["summary"],
                        check["summary_key"],
                        check.get("summary_args"),
                        "en",
                    )
                    == check["summary"]
                )


def test_json_output_is_deep_identical_across_languages(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch)

    rendered = {
        language: render_provider_compare(result, "json", language=language)
        for language in ("en", "zh", "ja")
    }
    assert rendered["zh"] == rendered["en"]
    assert rendered["ja"] == rendered["en"]
    assert json.loads(rendered["zh"]) == json.loads(rendered["en"])


def test_console_observations_localize_from_keys(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch)

    rendered_zh = render_provider_compare(result, language="zh")
    assert "- OrcaRouter 在本次运行中满足了所有可用的确定性用例要求。" in rendered_zh
    assert "- 本次受限运行中观察到的总延迟：OrcaRouter=1400 ms, Local vLLM=900 ms。这一单次观察不是基准测试。" in rendered_zh

    rendered_ja = render_provider_compare(result, language="ja")
    assert "- OrcaRouter は今回の実行で利用可能な決定的ケース要件をすべて満たしました。" in rendered_ja

    rendered_en = render_provider_compare(result, language="en")
    assert "- OrcaRouter satisfied all available deterministic case requirements in this run." in rendered_en
    # Rendering never mutates the payload.
    assert result["observations"][0].startswith("OrcaRouter satisfied")


def test_unknown_keys_fall_back_to_english(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch)
    forged = copy.deepcopy(result)
    forged["observation_keys"] = [
        {"key": "provider_compare_data_no_such_key", "args": {"label": "X"}}
        for _ in forged["observations"]
    ]

    rendered_zh = render_provider_compare(forged, language="zh")
    for observation in result["observations"]:
        assert "- {0}".format(observation) in rendered_zh

    assert (
        _localized_text("English text.", "provider_compare_data_missing", None, "zh")
        == "English text."
    )
    assert _localized_text("English text.", None, None, "ja") == "English text."


def test_parameterized_http_failure_summary_key_and_args(monkeypatch):
    def chat_500(endpoint, *, payload, timeout, api_key=None):
        return _response(status=500, data={"error": "boom"})

    _install(monkeypatch, chat=chat_500)
    result = _run(monkeypatch)

    check = result["targets"][0]["checks"]["generation"]
    assert check["summary"] == "The request returned HTTP 500 before usable generation."
    assert check["summary_key"] == "provider_compare_data_failure_http_status"
    assert check["summary_args"] == {"status": 500}
    assert (
        _localized_text(check["summary"], check["summary_key"], check["summary_args"], "en")
        == check["summary"]
    )
    resolved_zh = _localized_text(
        check["summary"], check["summary_key"], check["summary_args"], "zh"
    )
    assert "HTTP 500" in resolved_zh
    assert resolved_zh != check["summary"]


def test_status_mapped_failure_keys(monkeypatch):
    def chat_403(endpoint, *, payload, timeout, api_key=None):
        return _response(status=403, data={"error": "denied"})

    _install(monkeypatch, chat=chat_403)
    result = _run(monkeypatch)

    check = result["targets"][0]["checks"]["model_access"]
    assert check["summary"] == (
        "The endpoint denied permission to invoke the selected model."
    )
    assert (
        check["summary_key"]
        == "provider_compare_data_failure_model_permission_denied"
    )
    assert "summary_args" not in check


def test_transport_and_missing_key_summaries_carry_keys(monkeypatch):
    def models_raise(endpoint, *, timeout, api_key=None):
        raise OpenAICompatibleTransportError("api key must be a string")

    _install(monkeypatch, models=models_raise)
    result = _run(monkeypatch)
    catalog = result["targets"][0]["checks"]["model_catalog"]
    assert catalog["summary"] == "The configured API key is not a string."
    assert (
        catalog["summary_key"]
        == "provider_compare_data_transport_api_key_not_string"
    )

    _install(monkeypatch)
    missing = run_provider_compare(
        _targets(),
        _case(),
        api_keys={},
        allow_public=True,
    )
    auth = missing["targets"][0]["checks"]["authentication"]
    assert auth["summary"] == "The required API key environment variable is not set."
    assert (
        auth["summary_key"]
        == "provider_compare_data_check_required_key_env_missing"
    )


def test_rag_interpretation_passthrough_carries_no_key(monkeypatch):
    def chat_bad(endpoint, *, payload, timeout, api_key=None):
        return _response(
            data={"choices": [{"message": {"content": "I do not know."}}]},
            elapsed_ms=700,
        )

    _install(monkeypatch, chat=chat_bad)
    result = _run(monkeypatch)

    verification = result["targets"][0]["checks"]["verification"]
    assert verification["status"] == "FAIL"
    # The summary is the RAG family's diagnostic interpretation: it stays
    # canonical English with no key, so every language renders it verbatim.
    assert "summary_key" not in verification


def test_unicode_labels_interpolate_in_all_languages(monkeypatch):
    _install(monkeypatch)
    result = _run(monkeypatch, custom_label="本地モデル 🚀")

    observation = result["observations"][1]
    entry = result["observation_keys"][1]
    assert entry["args"]["label"] == "本地モデル 🚀"
    for language in ("en", "zh", "ja"):
        resolved = _localized_text(observation, entry["key"], entry["args"], language)
        assert "本地モデル 🚀" in resolved
    rendered_zh = render_provider_compare(result, language="zh")
    assert "本地モデル 🚀 在本次运行中满足了所有可用的确定性用例要求。" in rendered_zh


def test_cli_json_keeps_schema_version_and_additive_fields(monkeypatch, tmp_path):
    from inferdoctor.cli import main

    _install(monkeypatch)
    monkeypatch.setenv("ORCAROUTER_API_KEY", "fixture-key")
    case_path = tmp_path / "case.json"
    case_path.write_text(json.dumps(_case()), encoding="utf-8")
    output_path = tmp_path / "out.json"

    exit_code = main(
        [
            "provider",
            "compare",
            "--provider",
            "orcarouter",
            "--custom-endpoint",
            "http://127.0.0.1:8000/v1",
            "--custom-model",
            "local-model",
            "--case",
            str(case_path),
            "--allow-public",
            "--format",
            "json",
            "--output",
            str(output_path),
            "--language",
            "zh",
        ]
    )

    assert exit_code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "inferdoctor.provider.compare.v1"
    assert payload["observation_keys"]
    assert payload["targets"][0]["checks"]["endpoint"]["summary"] == (
        "The endpoint category was explicitly permitted."
    )
    assert (
        payload["targets"][0]["checks"]["endpoint"]["summary_key"]
        == "provider_compare_data_check_endpoint_permitted"
    )
