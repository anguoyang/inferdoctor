import json

import pytest

from inferdoctor.cli import main
from inferdoctor.core.dify_reliability import make_observation, render_reliability_report


def _findings(count=15):
    return [
        {
            "status": "warn",
            "component_role": "api",
            "component": "api",
            "summary": "Finding summary {0}".format(index),
        }
        for index in range(1, count + 1)
    ]


def _preflight_report():
    return {
        "schema_version": "inferdoctor.dify.selfhost.preflight.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "inferdoctor_version": "0.0.0-test",
        "status": "ATTENTION",
        "compose_file": "/srv/dify/docker-compose.yaml",
        "root_cause_candidates": [
            {
                "candidate": "Docker-network or container addressing problem",
                "confidence": "medium",
                "evidence": "Container-direct model probe failed.",
                "safe_next_check": "curl the model endpoint from inside the api container",
            }
        ],
        "findings": _findings(),
        "limitations": ["Bounded checks only.", "Nothing was started.", "Third limit ignored on console."],
    }


def _connectivity_report():
    return {
        "schema_version": "inferdoctor.dify.connectivity.v1",
        "timestamp": "2026-12-16T00:00:00Z",
        "inferdoctor_version": "0.0.0-test",
        "status": "FAIL",
        "endpoint": "http://127.0.0.1:8000/v1",
        "role": "chat",
        "findings": [
            {
                "status": "fail",
                "component_role": "chat",
                "component": "endpoint",
                "summary": "Host TCP connection refused.",
            }
        ],
        "limitations": ["Direct-network success is not the same as Dify Provider success."],
    }


_EXPECTED_PREFLIGHT_CONSOLE_EN = "\n".join(
    [
        "Dify Self-Host Preflight",
        "=" * 24,
        "Status: ATTENTION",
        "Compose: /srv/dify/docker-compose.yaml",
        "",
        "Likely blocker: Docker-network or container addressing problem",
        "Confidence: medium",
        "Next: curl the model endpoint from inside the api container",
        "",
        "Findings:",
    ]
    + ["- WARN api: Finding summary {0}".format(index) for index in range(1, 13)]
    + [
        "- ... 3 more findings omitted; use --format json --output report.json for details.",
        "",
        "Limits: Bounded checks only. Nothing was started.",
    ]
)


_EXPECTED_PREFLIGHT_MARKDOWN_EN = "\n".join(
    [
        "# Dify Self-Host Preflight",
        "",
        "- Schema: `inferdoctor.dify.selfhost.preflight.v1`",
        "- Generated: `2026-12-16T00:00:00Z`",
        "- InferDoctor: `0.0.0-test`",
        "- Status: **ATTENTION**",
        "- Compose: `/srv/dify/docker-compose.yaml`",
        "",
        "## Root-Cause Candidates",
        "",
        "- **Docker-network or container addressing problem** (medium): Container-direct model probe failed. Next: `curl the model endpoint from inside the api container`",
        "",
        "## Findings",
        "",
    ]
    + ["- `warn` `api`: Finding summary {0}".format(index) for index in range(1, 16)]
    + [
        "",
        "## Limitations",
        "",
        "- Bounded checks only.",
        "- Nothing was started.",
        "- Third limit ignored on console.",
    ]
)


def test_dify_reliability_english_output_is_byte_identical(monkeypatch):
    report = _preflight_report()
    assert render_reliability_report(report, "console", language="en") == _EXPECTED_PREFLIGHT_CONSOLE_EN
    assert render_reliability_report(report, "markdown", language="en") == _EXPECTED_PREFLIGHT_MARKDOWN_EN
    # The default call (no language) renders the English frame in an English
    # locale, exactly as before this slice.
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_reliability_report(report, "console") == _EXPECTED_PREFLIGHT_CONSOLE_EN
    assert render_reliability_report(report, "markdown") == _EXPECTED_PREFLIGHT_MARKDOWN_EN


def test_dify_reliability_json_is_byte_identical_in_every_language():
    # The report dict is a cross-run exchange format: the JSON rendering
    # must not depend on the requested language at all.
    for report in (_preflight_report(), _connectivity_report()):
        expected = json.dumps(report, indent=2, sort_keys=True)
        for language in ("en", "zh", "ja", "auto"):
            assert render_reliability_report(report, "json", language=language) == expected


@pytest.mark.parametrize(
    "schema_version, en, zh, ja",
    [
        (
            "inferdoctor.dify.selfhost.preflight.v1",
            "Dify Self-Host Preflight",
            "Dify 自托管预检",
            "Dify セルフホスト事前チェック",
        ),
        (
            "inferdoctor.dify.selfhost.inspect.v1",
            "Dify Self-Host Inspect",
            "Dify 自托管检查",
            "Dify セルフホスト点検",
        ),
        (
            "inferdoctor.dify.connectivity.v1",
            "Dify Model Connectivity Doctor",
            "Dify 模型连通性诊断",
            "Dify モデル接続ドクター",
        ),
        (
            "inferdoctor.dify.evidence.explain.v1",
            "Dify Evidence Explanation",
            "Dify 证据说明",
            "Dify 証拠の説明",
        ),
        (
            "inferdoctor.dify.evidence.bundle.v1",
            "Dify Evidence Bundle",
            "Dify 证据包",
            "Dify 証拠バンドル",
        ),
        (
            "inferdoctor.dify.reliability.v1",
            "Dify Reliability Report",
            "Dify 可靠性报告",
            "Dify 信頼性レポート",
        ),
    ],
)
def test_dify_reliability_titles_are_localized(schema_version, en, zh, ja):
    report = {"schema_version": schema_version}
    assert render_reliability_report(report, "console", language="en").splitlines()[0] == en
    assert render_reliability_report(report, "console", language="zh").splitlines()[0] == zh
    assert render_reliability_report(report, "console", language="ja").splitlines()[0] == ja
    assert render_reliability_report(report, "markdown", language="zh").splitlines()[0] == "# " + zh
    assert render_reliability_report(report, "markdown", language="ja").splitlines()[0] == "# " + ja


@pytest.mark.parametrize(
    "language, status_label, blocker_label, findings_label, more_findings, limits_label",
    [
        (
            "zh",
            "状态: ATTENTION",
            "可能的主要阻碍: Docker-network or container addressing problem",
            "发现：",
            "- ... 另有 3 条发现未显示；详情请使用 --format json --output report.json。",
            "限制: Bounded checks only. Nothing was started.",
        ),
        (
            "ja",
            "ステータス: ATTENTION",
            "可能性の高い阻害要因: Docker-network or container addressing problem",
            "検出結果:",
            "- ... 他 3 件の検出結果を省略しました。詳細は --format json --output report.json を使用してください。",
            "制限: Bounded checks only. Nothing was started.",
        ),
    ],
)
def test_dify_reliability_console_frame_is_localized(
    language, status_label, blocker_label, findings_label, more_findings, limits_label
):
    rendered = render_reliability_report(_preflight_report(), "console", language=language)

    assert status_label in rendered
    assert "Compose" in rendered  # field label (kept term in zh/ja)
    assert blocker_label in rendered
    assert findings_label in rendered
    assert more_findings in rendered
    assert limits_label in rendered
    # Data-layer text stays verbatim in every language.
    assert "- WARN api: Finding summary 1" in rendered
    assert "- WARN api: Finding summary 12" in rendered
    assert "curl the model endpoint from inside the api container" in rendered


@pytest.mark.parametrize(
    "language, candidates_heading, findings_heading, limitations_heading, next_label",
    [
        ("zh", "## 根因候选", "## 发现", "## 限制", "下一步: `curl the model endpoint from inside the api container`"),
        ("ja", "## 根本原因の候補", "## 検出結果", "## 制限事項", "次の対応: `curl the model endpoint from inside the api container`"),
    ],
)
def test_dify_reliability_markdown_frame_is_localized(
    language, candidates_heading, findings_heading, limitations_heading, next_label
):
    rendered = render_reliability_report(_preflight_report(), "markdown", language=language)

    assert candidates_heading in rendered
    assert findings_heading in rendered
    assert limitations_heading in rendered
    assert next_label in rendered
    # Data-layer text stays verbatim in every language.
    assert "- `warn` `api`: Finding summary 15" in rendered
    assert "**Docker-network or container addressing problem** (medium): Container-direct model probe failed." in rendered
    assert "- Third limit ignored on console." in rendered


def test_dify_reliability_connectivity_labels_are_localized():
    rendered = render_reliability_report(_connectivity_report(), "console", language="zh")

    assert rendered.splitlines()[0] == "Dify 模型连通性诊断"
    assert "端点: http://127.0.0.1:8000/v1" in rendered
    assert "角色: chat" in rendered
    # Data-layer text stays verbatim.
    assert "- FAIL chat: Host TCP connection refused." in rendered
    assert "Direct-network success is not the same as Dify Provider success." in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "Dify 自托管预检"),
        ("ja_JP.UTF-8", "Dify セルフホスト事前チェック"),
    ],
)
def test_dify_reliability_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_reliability_report(_preflight_report(), "console", language="auto")

    assert rendered.startswith(expected_title)


def _write_bundle(tmp_path):
    observation = make_observation(
        component="api",
        component_role="api",
        layer="logs",
        source_type="fixture",
        source_reference="api",
        check_name="signature",
        status="fail",
        summary="API container crashed",
        sanitized_detail="API container crashed",
        error_signature="crash",
    )
    bundle = {"schema_version": "inferdoctor.dify.evidence.bundle.v1", "evidence": [observation]}
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle), encoding="utf-8")
    return path


def test_dify_reliability_cli_accepts_language_flag(tmp_path, capsys):
    bundle = _write_bundle(tmp_path)

    exit_code = main(["dify", "evidence", "explain", str(bundle), "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 证据说明" in output
    # Data-layer text stays verbatim.
    assert "This is correlation guidance, not proof of root cause unless marked proven." in output


def test_dify_reliability_cli_accepts_global_language_flag(tmp_path, capsys):
    bundle = _write_bundle(tmp_path)

    exit_code = main(["--language", "ja", "dify", "evidence", "explain", str(bundle)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 証拠の説明" in output


def test_dify_reliability_cli_uses_config_language(tmp_path, capsys):
    bundle = _write_bundle(tmp_path)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["dify", "evidence", "explain", str(bundle), "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 证据说明" in output


def test_dify_reliability_cli_language_flag_overrides_config(tmp_path, capsys):
    bundle = _write_bundle(tmp_path)
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["dify", "evidence", "explain", str(bundle), "--config", str(config_path), "--language", "ja"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Dify 証拠の説明" in output


def test_dify_other_commands_still_reject_language(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--language", "zh", "dify", "trace", "capture", "--query", "q", "--output", "out.json"])

    assert exc.value.code == 2
    assert "--language applies only to commands with localized output" in capsys.readouterr().err
