import copy

import pytest

from inferdoctor.core.providers import (
    ProviderPreset,
    get_provider_preset,
    list_provider_presets,
    render_provider_check,
    render_provider_list,
    render_provider_show,
)


def _check_result():
    return {
        "status": "UNKNOWN",
        "provider": {"id": "fixture", "display_name": "Fixture"},
        "endpoint": "https://provider.example/v1",
        "model": None,
        "api_key_env": None,
        "api_key_present": False,
        "checks": [
            {"status": "PASS", "name": "connectivity", "summary": "Endpoint replied."}
        ],
        "metrics": {"ttft_ms": None, "total_latency_ms": 12.5},
        "pricing": {"status": "UNKNOWN"},
    }


def test_provider_list_english_output_is_byte_identical(monkeypatch):
    expected = "\n".join(
        [
            "InferDoctor Provider Presets",
            "=" * 29,
            "orcarouter (OrcaRouter)",
            "  protocol: openai-compatible",
            "  base_url: https://api.orcarouter.ai/v1",
            "  default_model: orcarouter/auto",
        ]
    )

    rendered_en = render_provider_list(list_provider_presets(), language="en")
    assert rendered_en == expected

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_provider_list(list_provider_presets())
    assert rendered_auto == expected


@pytest.mark.parametrize(
    "language, title, protocol_prefix, base_url_prefix, model_prefix",
    [
        ("en", "InferDoctor Provider Presets", "  protocol: ", "  base_url: ", "  default_model: "),
        ("zh", "InferDoctor 供应商预设列表", "  协议：", "  基础 URL：", "  默认模型："),
        ("ja", "InferDoctor プロバイダープリセット一覧", "  プロトコル: ", "  ベースURL: ", "  デフォルトモデル: "),
    ],
)
def test_provider_list_localization_and_data_preservation(
    language, title, protocol_prefix, base_url_prefix, model_prefix
):
    presets = list_provider_presets()
    original = [preset.to_dict() for preset in presets]

    rendered = render_provider_list(presets, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 29))
    assert "orcarouter (OrcaRouter)" in rendered
    assert "{0}openai-compatible".format(protocol_prefix) in rendered
    assert "{0}https://api.orcarouter.ai/v1".format(base_url_prefix) in rendered
    assert "{0}orcarouter/auto".format(model_prefix) in rendered
    assert [preset.to_dict() for preset in presets] == original


@pytest.mark.parametrize(
    "language, title, none_value",
    [
        ("en", "InferDoctor Provider Preset", "none"),
        ("zh", "InferDoctor 供应商预设", "无"),
        ("ja", "InferDoctor プロバイダープリセット", "なし"),
    ],
)
def test_provider_show_localization_keeps_field_keys(language, title, none_value):
    preset = ProviderPreset(
        id="fixture",
        display_name="Fixture",
        protocol="openai-compatible",
        base_url="https://provider.example/v1",
        docs_url="https://provider.example/docs",
        signup_url="https://provider.example/signup",
        partner_url=None,
        api_key_env="FIXTURE_KEY",
        default_model=None,
        capabilities=("models", "chat_completions"),
    )

    rendered = render_provider_show(preset, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 27))
    # Field keys stay language-neutral, following the profile precedent;
    # only the title and empty-value fallback are localized.
    assert "id: fixture" in rendered
    assert "base_url: https://provider.example/v1" in rendered
    assert "partner_url: {0}".format(none_value) in rendered
    assert "default_model: {0}".format(none_value) in rendered
    assert "capabilities: models, chat_completions" in rendered


@pytest.mark.parametrize(
    "language, title, status_line, model_line, env_line, checks_label, ttft_line, retained_line",
    [
        (
            "en",
            "InferDoctor Provider Check",
            "Status: UNKNOWN",
            "Model: not configured",
            "API key env: none (missing)",
            "Checks:",
            "- TTFT: UNKNOWN",
            "- Response content retained: no",
        ),
        (
            "zh",
            "InferDoctor 供应商检查",
            "状态：UNKNOWN",
            "模型：未配置",
            "API 密钥环境变量：无（未设置）",
            "检查项：",
            "- TTFT：UNKNOWN",
            "- 响应内容保留：否",
        ),
        (
            "ja",
            "InferDoctor プロバイダーチェック",
            "ステータス: UNKNOWN",
            "モデル: 未設定",
            "APIキー環境変数: なし (未設定)",
            "チェック項目：",
            "- TTFT: UNKNOWN",
            "- レスポンス内容の保持：いいえ",
        ),
    ],
)
def test_provider_check_localization_and_shared_data_preservation(
    language, title, status_line, model_line, env_line, checks_label, ttft_line, retained_line
):
    result = _check_result()
    original = copy.deepcopy(result)

    rendered = render_provider_check(result, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 26))
    assert status_line in rendered
    assert "Endpoint: https://provider.example/v1" in rendered or "https://provider.example/v1" in rendered
    assert model_line in rendered
    assert env_line in rendered
    assert checks_label in rendered
    # Check rows are data-layer content and stay verbatim in every language.
    assert "- [PASS] connectivity: Endpoint replied." in rendered
    assert ttft_line in rendered
    assert retained_line in rendered
    assert result == original


def test_provider_check_json_output_ignores_language():
    result = _check_result()
    assert render_provider_check(result, "json", language="zh") == render_provider_check(
        result, "json", language="en"
    )


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 供应商检查"),
        ("ja_JP.UTF-8", "InferDoctor プロバイダーチェック"),
    ],
)
def test_provider_check_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_provider_check(_check_result())

    assert rendered.startswith(expected_title)
