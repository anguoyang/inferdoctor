import pytest

from inferdoctor.cli import main
from inferdoctor.core.endpoint_safety import classify_endpoint, render_endpoint_safety_error


def test_endpoint_safety_refusal_english_is_byte_identical():
    safety = classify_endpoint("http://192.168.1.20:8000/v1")

    rendered = render_endpoint_safety_error(safety, language="en")

    assert rendered == (
        "Refusing to send a live smoke-test prompt to non-local endpoint "
        "http://192.168.1.20:8000/v1. If this is your private endpoint and "
        "the prompt is harmless, rerun with --allow-non-local."
    )


def test_endpoint_safety_invalid_english_is_byte_identical():
    safety = classify_endpoint("not-a-url")

    rendered = render_endpoint_safety_error(safety, language="en")

    assert rendered == (
        "Invalid endpoint: not-a-url. "
        "Endpoint must be an http:// or https:// URL with a host."
    )


@pytest.mark.parametrize(
    "language, refusal_prefix, refusal_suffix",
    [
        ("zh", "拒绝向非本地端点 http://192.168.1.20:8000/v1 发送实时冒烟测试提示。", "请加上 --allow-non-local 重新运行。"),
        ("ja", "非ローカルエンドポイント http://192.168.1.20:8000/v1 へのライブスモークテストプロンプト送信を拒否します。", "--allow-non-local を付けて再実行してください。"),
    ],
)
def test_endpoint_safety_refusal_is_localized(language, refusal_prefix, refusal_suffix):
    safety = classify_endpoint("http://192.168.1.20:8000/v1")

    rendered = render_endpoint_safety_error(safety, language=language)

    assert rendered.startswith(refusal_prefix)
    assert rendered.endswith(refusal_suffix)


@pytest.mark.parametrize(
    "language, invalid_prefix",
    [
        ("zh", "无效端点：not-a-url。"),
        ("ja", "無効なエンドポイント: not-a-url。"),
    ],
)
def test_endpoint_safety_invalid_frame_is_localized(language, invalid_prefix):
    safety = classify_endpoint("not-a-url")

    rendered = render_endpoint_safety_error(safety, language=language)

    assert rendered.startswith(invalid_prefix)
    # The classification warnings are data-layer content shared with other
    # command families and stay verbatim.
    assert "Endpoint must be an http:// or https:// URL with a host." in rendered


def test_endpoint_safety_cli_refusal_uses_perf_language(capsys):
    exit_code = main(
        [
            "perf",
            "endpoint",
            "--endpoint",
            "http://192.168.1.20:8000/v1",
            "--model",
            "local-model",
            "--language",
            "zh",
        ]
    )

    error = capsys.readouterr().err
    assert exit_code == 2
    assert "拒绝向非本地端点 http://192.168.1.20:8000/v1" in error
    assert "--allow-non-local" in error


def test_endpoint_safety_cli_refusal_uses_global_language(capsys):
    exit_code = main(
        [
            "--language",
            "ja",
            "perf",
            "streaming",
            "--endpoint",
            "https://example.com/v1",
            "--model",
            "local-model",
        ]
    )

    error = capsys.readouterr().err
    assert exit_code == 2
    assert "非ローカルエンドポイント https://example.com/v1" in error
