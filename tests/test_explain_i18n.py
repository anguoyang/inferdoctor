import pytest

from inferdoctor.cli import main
from inferdoctor.core.explain import render_explanation


_EXPECTED_EN = "\n".join(
    [
        "InferDoctor Explain: OpenAI-compatible endpoint returned 404",
        "=" * 57,
        "",
        "What it means:",
        "  The server responded, but InferDoctor could not find the expected /v1/models route.",
        "",
        "Common causes:",
        "  - The endpoint is missing the /v1 prefix.",
        "  - The URL points to a web UI, proxy root, or health route instead of the API.",
        "  - The runtime exposes an OpenAI-compatible API on a different port.",
        "",
        "What to try next:",
        "  - Try adding /v1 to the configured endpoint.",
        "  - Open the runtime logs and confirm which host and port expose /v1/models.",
        "  - Retry the component check with --endpoint.",
        "",
        "Related InferDoctor command:",
        "  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    ]
)


def test_explain_english_output_is_byte_identical(monkeypatch):
    rendered_en = render_explanation("openai-compatible-404", language="en")
    assert rendered_en == _EXPECTED_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_explanation("openai-compatible-404")
    assert rendered_auto == _EXPECTED_EN


@pytest.mark.parametrize(
    "language, title_prefix, meaning_label, causes_label, next_label, related_label, "
    "expected_title, expected_meaning, expected_cause, expected_step",
    [
        (
            "en",
            "InferDoctor Explain: ",
            "What it means:",
            "Common causes:",
            "What to try next:",
            "Related InferDoctor command:",
            "OpenAI-compatible endpoint returned 404",
            "  The server responded, but InferDoctor could not find the expected /v1/models route.",
            "  - The endpoint is missing the /v1 prefix.",
            "  - Retry the component check with --endpoint.",
        ),
        (
            "zh",
            "InferDoctor 说明：",
            "含义：",
            "常见原因：",
            "接下来可以尝试：",
            "相关的 InferDoctor 命令：",
            "OpenAI 兼容端点返回 404",
            "  服务器有响应，但 InferDoctor 未找到预期的 /v1/models 路由。",
            "  - 端点缺少 /v1 前缀。",
            "  - 使用 --endpoint 重新运行组件检查。",
        ),
        (
            "ja",
            "InferDoctor 解説: ",
            "意味:",
            "よくある原因:",
            "次に試すこと:",
            "関連する InferDoctor コマンド:",
            "OpenAI 互換エンドポイントが 404 を返しました",
            "  サーバーは応答しましたが、InferDoctor は想定される /v1/models ルートを見つけられませんでした。",
            "  - エンドポイントに /v1 プレフィックスがありません。",
            "  - --endpoint を指定してコンポーネントチェックを再試行してください。",
        ),
    ],
)
def test_explain_localization_and_data_preservation(
    language,
    title_prefix,
    meaning_label,
    causes_label,
    next_label,
    related_label,
    expected_title,
    expected_meaning,
    expected_cause,
    expected_step,
):
    rendered = render_explanation("openai-compatible-404", language=language)

    assert rendered.startswith(
        "{0}{1}\n{2}\n".format(title_prefix, expected_title, "=" * 57)
    )
    assert meaning_label in rendered
    assert causes_label in rendered
    assert next_label in rendered
    assert related_label in rendered
    # Explanation body text is data-layer content, localized via i18n keys.
    assert expected_meaning in rendered
    assert expected_cause in rendered
    assert expected_step in rendered
    # The related command line is literal in every language.
    assert "  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1" in rendered


@pytest.mark.parametrize(
    "locale, expected_prefix",
    [
        ("zh_CN.UTF-8", "InferDoctor 说明："),
        ("ja_JP.UTF-8", "InferDoctor 解説: "),
    ],
)
def test_explain_auto_language_follows_locale(monkeypatch, locale, expected_prefix):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_explanation("cuda-toolkit-missing")

    assert rendered.startswith(expected_prefix)


def test_explain_cli_accepts_language_flag(capsys):
    exit_code = main(["explain", "cuda-toolkit-missing", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 说明：未找到 CUDA 工具包" in output
    assert "常见原因：" in output


def test_explain_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "explain", "cuda-toolkit-missing"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 解説: CUDA ツールキットが見つかりません" in output


def test_explain_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["explain", "cuda-toolkit-missing", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 说明：未找到 CUDA 工具包" in output


def test_explain_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "explain",
            "cuda-toolkit-missing",
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 解説: CUDA ツールキットが見つかりません" in output
