import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.recommendations import (
    StackRecommendation,
    render_recommendation,
)


def _recommendation(**overrides):
    values = dict(
        goal="customer-service",
        preference="easiest",
        hardware="Example GPU",
        vram_gib=24.0,
        runtime="Ollama",
        model_size_class="7B or 14B quantized",
        template="customer-service",
        fit_label="LIKELY OK for a practical local demo",
        why="The recommendation balances your goal, preference, and available VRAM.",
        easiest_path=(
            "Use Ollama or LM Studio with an OpenAI-compatible endpoint, "
            "then create the customer-service template."
        ),
        performance_path=(
            "Use vLLM or SGLang after confirming the endpoint with inferdoctor check."
        ),
        caveats=(
            "Model size, context length, quantization, concurrent users, "
            "and runtime flags can change memory use."
        ),
        unknowns=(
            "InferDoctor does not know which exact model, context length, "
            "prompt load, or server flags you will use yet."
        ),
        use_case_guidance=[
            "LIKELY suitable for personal chatbot and customer service.",
            "Template suggestion: customer-service with validate and smoke-test.",
        ],
    )
    values.update(overrides)
    return StackRecommendation(**values)


_EXPECTED_EN = "\n".join([
    'InferDoctor Stack Recommendation',
    "=" * 57,
    'Goal: customer-service',
    'Preference: easiest',
    'Hardware: Example GPU',
    'VRAM: 24 GiB',
    'Practical fit: LIKELY OK for a practical local demo',
    '',
    'Recommendation:',
    '  Runtime: Ollama',
    '  Model size class: 7B or 14B quantized',
    '  Template: customer-service',
    '  Why: The recommendation balances your goal, preference, and available VRAM.',
    '',
    'Runtime paths:',
    '  Easiest: Use Ollama or LM Studio with an OpenAI-compatible endpoint, then create the customer-service template.',
    '  Performance: Use vLLM or SGLang after confirming the endpoint with inferdoctor check.',
    '',
    'Use-case fit:',
    '  - LIKELY suitable for personal chatbot and customer service.',
    '  - Template suggestion: customer-service with validate and smoke-test.',
    '',
    'Next commands:',
    '  inferdoctor',
    '  inferdoctor capacity --vram 24',
    '  inferdoctor template create customer-service --output ./customer-service-demo',
    '  inferdoctor template validate ./customer-service-demo',
    '  inferdoctor template smoke-test ./customer-service-demo',
    '',
    'Memory caveats:',
    '  Model size, context length, quantization, concurrent users, and runtime flags can change memory use.',
    '',
    'What InferDoctor does not know yet:',
    '  InferDoctor does not know which exact model, context length, prompt load, or server flags you will use yet.',
])


_EXPECTED_EN_NO_VRAM = "\n".join([
    'InferDoctor Stack Recommendation',
    "=" * 57,
    'Goal: customer-service',
    'Preference: easiest',
    'Hardware: Example GPU',
    'VRAM: unknown',
    'Practical fit: LIKELY OK for a practical local demo',
    '',
    'Recommendation:',
    '  Runtime: Ollama',
    '  Model size class: 7B or 14B quantized',
    '  Template: customer-service',
    '  Why: The recommendation balances your goal, preference, and available VRAM.',
    '',
    'Runtime paths:',
    '  Easiest: Use Ollama or LM Studio with an OpenAI-compatible endpoint, then create the customer-service template.',
    '  Performance: Use vLLM or SGLang after confirming the endpoint with inferdoctor check.',
    '',
    'Use-case fit:',
    '  - LIKELY suitable for personal chatbot and customer service.',
    '  - Template suggestion: customer-service with validate and smoke-test.',
    '',
    'Next commands:',
    '  inferdoctor',
    '  inferdoctor capacity',
    '  inferdoctor template create customer-service --output ./customer-service-demo',
    '  inferdoctor template validate ./customer-service-demo',
    '  inferdoctor template smoke-test ./customer-service-demo',
    '',
    'Memory caveats:',
    '  Model size, context length, quantization, concurrent users, and runtime flags can change memory use.',
    '',
    'What InferDoctor does not know yet:',
    '  InferDoctor does not know which exact model, context length, prompt load, or server flags you will use yet.',
])


def test_recommendation_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_recommendation(_recommendation(), language="en")
    assert rendered_en == _EXPECTED_EN
    rendered_no_vram = render_recommendation(
        _recommendation(vram_gib=None), language="en"
    )
    assert rendered_no_vram == _EXPECTED_EN_NO_VRAM

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_recommendation(_recommendation())
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title, goal_line, fit_line, why_prefix, next_label",
    [
        (
            "en",
            "InferDoctor Stack Recommendation",
            "Goal: customer-service",
            "Practical fit: LIKELY OK for a practical local demo",
            "  Why: ",
            "Next commands:",
        ),
        (
            "zh",
            "InferDoctor 堆栈推荐",
            "目标：customer-service",
            "实际适配：LIKELY OK for a practical local demo",
            "  原因：",
            "后续命令：",
        ),
        (
            "ja",
            "InferDoctor スタック推奨",
            "目標: customer-service",
            "実用適合度: LIKELY OK for a practical local demo",
            "  理由: ",
            "次のコマンド:",
        ),
    ],
)
def test_recommendation_localization_and_data_preservation(
    language, title, goal_line, fit_line, why_prefix, next_label
):
    recommendation = _recommendation()
    original = copy.deepcopy(recommendation)

    rendered = render_recommendation(recommendation, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert goal_line in rendered
    # The fit label is a status value and stays language-neutral.
    assert fit_line in rendered
    # Guidance/why text is data-layer content and stays verbatim.
    assert "{0}The recommendation balances your goal, preference, and available VRAM.".format(why_prefix) in rendered
    assert "  - LIKELY suitable for personal chatbot and customer service." in rendered
    assert "  Model size, context length, quantization, concurrent users, and runtime flags can change memory use." in rendered
    # Next-command lines are literal commands in every language.
    assert next_label in rendered
    assert "  inferdoctor capacity --vram 24" in rendered
    assert "  inferdoctor template create customer-service --output ./customer-service-demo" in rendered
    assert recommendation == original


@pytest.mark.parametrize(
    "language, vram_line",
    [
        ("en", "VRAM: unknown"),
        ("zh", "显存：未知"),
        ("ja", "VRAM: 不明"),
    ],
)
def test_recommendation_localizes_vram_fallback(language, vram_line):
    rendered = render_recommendation(
        _recommendation(vram_gib=None), language=language
    )

    assert vram_line in rendered
    assert "  inferdoctor capacity\n" in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 堆栈推荐"),
        ("ja_JP.UTF-8", "InferDoctor スタック推奨"),
    ],
)
def test_recommendation_auto_language_follows_locale(
    monkeypatch, locale, expected_title
):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_recommendation(_recommendation())

    assert rendered.startswith(expected_title)


def test_recommend_cli_accepts_language_flag(capsys):
    exit_code = main(
        ["recommend", "--goal", "customer-service", "--vram", "24", "--language", "zh"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 堆栈推荐" in output
    assert "目标：customer-service" in output


def test_recommend_cli_accepts_global_language_flag(capsys):
    exit_code = main(
        ["--language", "ja", "recommend", "--goal", "customer-service", "--vram", "24"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor スタック推奨" in output


def test_recommend_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "recommend",
            "--goal",
            "customer-service",
            "--vram",
            "24",
            "--config",
            str(config_path),
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 堆栈推荐" in output


def test_recommend_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "recommend",
            "--goal",
            "customer-service",
            "--vram",
            "24",
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor スタック推奨" in output
