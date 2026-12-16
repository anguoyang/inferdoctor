import json

import pytest

from inferdoctor import cli
from inferdoctor.cli import main
from inferdoctor.core.dify import render_dify_optimize


def _optimize_rich():
    return {
        "schema_version": "inferdoctor.dify.optimize.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "profile": None,
        "observations": [
            {"evidence": "Observed", "text": "Dify first visible text latency was 4.20s."},
            {"evidence": "Static analysis", "text": "Kit validation status: PASS."},
        ],
        "recommendations": [
            {
                "priority": "Do now",
                "evidence": "Observed",
                "action": "Show retrieval progress before generation and verify streaming is enabled.",
                "verify": "inferdoctor dify perf --base-url $DIFY_API_BASE_URL --runs 2 --warmup 1",
            },
            {
                "priority": "Test next",
                "evidence": "Strongly indicated",
                "action": "Reduce top_k, add retrieval progress messages, or cache repeated retrievals.",
                "verify": "inferdoctor dify optimize --retrieval-ms 900",
            },
        ],
        "limitations": [
            "No exact performance gain is promised.",
            "Static DSL analysis does not measure runtime latency.",
            "Model answer quality is not measured.",
        ],
    }


def _optimize_min():
    return {
        "schema_version": "inferdoctor.dify.optimize.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "profile": None,
        "observations": [],
        "recommendations": [
            {
                "priority": "Not enough evidence",
                "evidence": "Not enough evidence",
                "action": "Create a Dify performance report before tuning.",
                "verify": "inferdoctor dify perf --base-url $DIFY_API_BASE_URL --format json --output dify-perf.json",
            },
        ],
        "limitations": ["No exact performance gain is promised."],
    }


_EXPECTED_RICH_CONSOLE_EN = "\n".join(
    [
        "Dify Optimization Guidance",
        "=" * 57,
        "",
        "Observations:",
        "- Observed: Dify first visible text latency was 4.20s.",
        "- Static analysis: Kit validation status: PASS.",
        "",
        "Recommendations:",
        "- Do now [Observed]: Show retrieval progress before generation and verify streaming is enabled.",
        "  Verify: inferdoctor dify perf --base-url $DIFY_API_BASE_URL --runs 2 --warmup 1",
        "- Test next [Strongly indicated]: Reduce top_k, add retrieval progress messages, or cache repeated retrievals.",
        "  Verify: inferdoctor dify optimize --retrieval-ms 900",
        "",
        "Limitations:",
        "- No exact performance gain is promised.",
        "- Static DSL analysis does not measure runtime latency.",
        "- Model answer quality is not measured.",
    ]
)


_EXPECTED_RICH_MARKDOWN_EN = "\n".join(
    [
        "# Dify Optimization Guidance",
        "",
        "## Recommendations",
        "- **Do now** (Observed): Show retrieval progress before generation and verify streaming is enabled.",
        "- **Test next** (Strongly indicated): Reduce top_k, add retrieval progress messages, or cache repeated retrievals.",
    ]
)


_EXPECTED_MIN_CONSOLE_EN = "\n".join(
    [
        "Dify Optimization Guidance",
        "=" * 57,
        "",
        "Recommendations:",
        "- Not enough evidence [Not enough evidence]: Create a Dify performance report before tuning.",
        "  Verify: inferdoctor dify perf --base-url $DIFY_API_BASE_URL --format json --output dify-perf.json",
        "",
        "Limitations:",
        "- No exact performance gain is promised.",
    ]
)


_EXPECTED_MIN_MARKDOWN_EN = "\n".join(
    [
        "# Dify Optimization Guidance",
        "",
        "## Recommendations",
        "- **Not enough evidence** (Not enough evidence): Create a Dify performance report before tuning.",
    ]
)


def test_dify_optimize_english_output_is_byte_identical(monkeypatch):
    assert render_dify_optimize(_optimize_rich(), "console", language="en") == _EXPECTED_RICH_CONSOLE_EN
    assert render_dify_optimize(_optimize_rich(), "markdown", language="en") == _EXPECTED_RICH_MARKDOWN_EN
    assert render_dify_optimize(_optimize_min(), "console", language="en") == _EXPECTED_MIN_CONSOLE_EN
    assert render_dify_optimize(_optimize_min(), "markdown", language="en") == _EXPECTED_MIN_MARKDOWN_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_dify_optimize(_optimize_rich(), "console") == _EXPECTED_RICH_CONSOLE_EN
    assert render_dify_optimize(_optimize_rich(), "markdown") == _EXPECTED_RICH_MARKDOWN_EN


def test_dify_optimize_json_is_byte_identical_in_every_language():
    # The plan dict is a versioned machine-readable contract: the JSON
    # rendering must not depend on the requested language at all.
    for plan in (_optimize_rich(), _optimize_min()):
        expected = json.dumps(plan, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_dify_optimize(plan, "json", language=language) == expected


@pytest.mark.parametrize(
    "language, expected_lines",
    [
        (
            "zh",
            [
                "Dify 优化指导",
                "观察结果：",
                "- Observed: Dify first visible text latency was 4.20s.",
                "建议：",
                "- Do now [Observed]: Show retrieval progress before generation and verify streaming is enabled.",
                "  验证: inferdoctor dify perf --base-url $DIFY_API_BASE_URL --runs 2 --warmup 1",
                "限制说明：",
                "- No exact performance gain is promised.",
            ],
        ),
        (
            "ja",
            [
                "Dify 最適化ガイダンス",
                "観察結果:",
                "- Observed: Dify first visible text latency was 4.20s.",
                "推奨事項:",
                "- Do now [Observed]: Show retrieval progress before generation and verify streaming is enabled.",
                "  検証: inferdoctor dify perf --base-url $DIFY_API_BASE_URL --runs 2 --warmup 1",
                "制限事項:",
                "- No exact performance gain is promised.",
            ],
        ),
    ],
)
def test_dify_optimize_console_frame_is_localized(language, expected_lines):
    rendered = render_dify_optimize(_optimize_rich(), "console", language=language)

    for line in expected_lines:
        assert line in rendered


@pytest.mark.parametrize(
    "language, title, heading",
    [
        ("zh", "# Dify 优化指导", "## 建议"),
        ("ja", "# Dify 最適化ガイダンス", "## 推奨事項"),
    ],
)
def test_dify_optimize_markdown_frame_is_localized(language, title, heading):
    rendered = render_dify_optimize(_optimize_rich(), "markdown", language=language)

    assert rendered.splitlines()[0] == title
    assert heading in rendered
    # Data-layer text stays verbatim in every language.
    assert "- **Do now** (Observed): Show retrieval progress before generation and verify streaming is enabled." in rendered


@pytest.mark.parametrize(
    "locale, title",
    [
        ("zh_CN.UTF-8", "Dify 优化指导"),
        ("ja_JP.UTF-8", "Dify 最適化ガイダンス"),
    ],
)
def test_dify_optimize_auto_language_follows_locale(monkeypatch, locale, title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    assert render_dify_optimize(_optimize_rich(), "console", language="auto").startswith(title)


def _patch_optimize(monkeypatch):
    monkeypatch.setattr(cli, "optimize_dify", lambda **kwargs: _optimize_rich())


def test_dify_optimize_cli_accepts_language_flag(monkeypatch, capsys):
    _patch_optimize(monkeypatch)

    exit_code = main(["dify", "optimize", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 优化指导" in output
    # Data-layer text stays verbatim.
    assert "Dify first visible text latency was 4.20s." in output


def test_dify_optimize_cli_accepts_global_language_flag(monkeypatch, capsys):
    _patch_optimize(monkeypatch)

    exit_code = main(["--language", "ja", "dify", "optimize"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 最適化ガイダンス" in output


def test_dify_optimize_cli_uses_config_language(monkeypatch, tmp_path, capsys):
    _patch_optimize(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "optimize", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 优化指导" in output


def test_dify_optimize_cli_language_flag_overrides_config(monkeypatch, tmp_path, capsys):
    _patch_optimize(monkeypatch)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "optimize", "--config", str(config_path), "--language", "ja"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 最適化ガイダンス" in output


@pytest.mark.parametrize(
    "argv",
    [
        ["--language", "zh", "dify", "template", "list"],
        ["--language", "zh", "dify", "trace", "capture", "--query", "q", "--output", "out.json"],
    ],
)
def test_dify_remaining_commands_still_reject_language(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        main(argv)

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
