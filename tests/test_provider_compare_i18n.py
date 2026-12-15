import copy
import json

import pytest

from inferdoctor.cli import main
from inferdoctor.core.openai_compatible import OpenAICompatibleResponse
from inferdoctor.core.provider_compare import render_provider_compare
from inferdoctor.core.rag import RAG_CASE_SCHEMA_VERSION


def _target(name, generation_status, latency, quality_status, broken):
    return {
        "target": {
            "display_name": name,
            "endpoint": "https://fixture.invalid/v1",
            "endpoint_category": "public",
            "model": "fixture-model",
        },
        "checks": {
            "connectivity": {"status": "PASS"},
            "authentication": {"status": "PASS"},
            "model_catalog": {"status": "PASS"},
            "model_access": {"status": "PASS"},
            "generation": {"status": generation_status},
        },
        "quality": {
            "status": quality_status,
            "required_fact_checks": {"evaluable": True},
            "required_facts_matched": 2,
            "required_facts_total": 2,
            "forbidden_claim_checks": {"evaluable": True},
            "forbidden_claims_matched": 0,
        },
        "metrics": {"observed_total_latency_ms": latency},
        "first_broken_layer": broken,
    }


def _result():
    return {
        "status": "UNKNOWN",
        "workload": {"case_id": "fixture-case", "workload_sha256": "abc123"},
        "targets": [
            _target("Local vLLM", "PASS", 900, "PASS", None),
            _target("Remote API", "UNKNOWN", None, "UNKNOWN", "generation"),
        ],
        "observations": [
            "Local vLLM satisfied all available deterministic case requirements in this run.",
            "Remote API first failed observable layer: generation.",
        ],
    }


_EXPECTED_EN = "InferDoctor Provider Compare\n============================================================================\nCase: fixture-case\nStatus: UNKNOWN\nSame workload: abc123\n\nEvidence                Local vLLM              Remote API              \n------------------------------------------------------------------------\nEndpoint                https://fixture.invalid https://fixture.invalid \nEndpoint category       public                  public                  \nModel                   fixture-model           fixture-model           \nConnectivity            PASS                    PASS                    \nAuthentication          PASS                    PASS                    \nModel catalog           PASS                    PASS                    \nModel access            PASS                    PASS                    \nGeneration              PASS                    UNKNOWN                 \nRequired facts          2/2                     2/2                     \nForbidden claims        0                       0                       \nQuality                 PASS                    UNKNOWN                 \nObserved latency        900 ms                  UNKNOWN                 \nTTFT                    UNKNOWN                 UNKNOWN                 \nFirst broken layer      none established        generation              \n\nDoctor's evidence:\n- Local vLLM satisfied all available deterministic case requirements in this run.\n- Remote API first failed observable layer: generation.\n\nNote: Same-workload deterministic evidence from one bounded run; no winner, score, pricing, or benchmark claim is produced."


def test_provider_compare_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_provider_compare(_result(), language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_provider_compare(_result())
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, case_line, evidence_header, facts_label, layer_label, none_label, note_prefix",
    [
        (
            "zh",
            "InferDoctor 供应商对比",
            "用例：fixture-case",
            "证据",
            "必需事实",
            "首个故障层",
            "未确定",
            "注意：",
        ),
        (
            "ja",
            "InferDoctor プロバイダー比較",
            "ケース: fixture-case",
            "エビデンス",
            "必須ファクト",
            "最初の障害レイヤー",
            "未確定",
            "注: ",
        ),
    ],
)
def test_provider_compare_localization_and_data_preservation(
    language, title, case_line, evidence_header, facts_label, layer_label, none_label, note_prefix
):
    result = _result()
    original = copy.deepcopy(result)

    rendered = render_provider_compare(result, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 76))
    assert case_line in rendered
    assert evidence_header in rendered
    assert facts_label in rendered
    assert layer_label in rendered
    # The render-layer fallback for a missing first broken layer is localized,
    # while an established layer name is data and stays verbatim.
    assert none_label in rendered
    assert "generation" in rendered
    # Status values stay language-neutral.
    assert "PASS" in rendered
    assert "UNKNOWN" in rendered
    # Display names and observation text are data-layer content, kept verbatim.
    assert "Local vLLM" in rendered
    assert "- Local vLLM satisfied all available deterministic case requirements in this run." in rendered
    assert "- Remote API first failed observable layer: generation." in rendered
    assert note_prefix in rendered
    assert result == original


def test_provider_compare_json_output_is_language_neutral():
    rendered_en = render_provider_compare(_result(), "json", language="en")
    rendered_zh = render_provider_compare(_result(), "json", language="zh")

    assert rendered_en == rendered_zh
    assert json.loads(rendered_zh)["status"] == "UNKNOWN"


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 供应商对比"),
        ("ja_JP.UTF-8", "InferDoctor プロバイダー比較"),
    ],
)
def test_provider_compare_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_provider_compare(_result())

    assert rendered.startswith(expected_title)


def _case():
    return {
        "schema_version": RAG_CASE_SCHEMA_VERSION,
        "case_id": "provider-compare-i18n",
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


def _response(status=200, data=None, elapsed_ms=20):
    return OpenAICompatibleResponse(
        url="https://fixture.invalid/v1",
        status=status,
        json_data=data,
        json_valid=True,
        elapsed_ms=elapsed_ms,
        body_bytes=40,
    )


def _install_success_mocks(monkeypatch):
    def models(endpoint, *, timeout, api_key=None):
        model = "orcarouter/free" if "orcarouter" in endpoint else "local-model"
        return _response(data={"data": [{"id": model}]})

    def chat(endpoint, *, payload, timeout, api_key=None):
        return _response(
            data={"choices": [{"message": {"content": "RETURN-14 and DEFECT-30 apply."}}]},
            elapsed_ms=900,
        )

    monkeypatch.setattr("inferdoctor.core.provider_compare.list_models", models)
    monkeypatch.setattr("inferdoctor.core.provider_compare.create_chat_completion", chat)


def _compare_args(case_path):
    return [
        "provider",
        "compare",
        "--provider",
        "orcarouter",
        "--provider-model",
        "orcarouter/free",
        "--custom-endpoint",
        "http://127.0.0.1:8000/v1",
        "--custom-model",
        "local-model",
        "--custom-label",
        "Local vLLM",
        "--case",
        str(case_path),
        "--allow-public",
    ]


@pytest.fixture
def compare_case_path(tmp_path):
    case_path = tmp_path / "case.json"
    case_path.write_text(json.dumps(_case()), encoding="utf-8")
    return case_path


def test_provider_compare_cli_accepts_language_flag(monkeypatch, compare_case_path, capsys):
    _install_success_mocks(monkeypatch)
    monkeypatch.setenv("ORCAROUTER_API_KEY", "cli-secret")

    exit_code = main(_compare_args(compare_case_path) + ["--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 供应商对比" in output
    assert "必需事实" in output
    assert "Local vLLM" in output


def test_provider_compare_cli_accepts_global_language_flag(monkeypatch, compare_case_path, capsys):
    _install_success_mocks(monkeypatch)
    monkeypatch.setenv("ORCAROUTER_API_KEY", "cli-secret")

    exit_code = main(["--language", "ja"] + _compare_args(compare_case_path))

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor プロバイダー比較" in output


def test_provider_compare_cli_uses_config_language(monkeypatch, tmp_path, compare_case_path, capsys):
    _install_success_mocks(monkeypatch)
    monkeypatch.setenv("ORCAROUTER_API_KEY", "cli-secret")
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(_compare_args(compare_case_path) + ["--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 供应商对比" in output


def test_provider_compare_cli_language_flag_overrides_config(monkeypatch, tmp_path, compare_case_path, capsys):
    _install_success_mocks(monkeypatch)
    monkeypatch.setenv("ORCAROUTER_API_KEY", "cli-secret")
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        _compare_args(compare_case_path)
        + ["--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor プロバイダー比較" in output
