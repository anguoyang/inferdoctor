import json

import pytest

from inferdoctor.cli import main
from inferdoctor.core.cognitive_semantics import (
    COGNITIVE_CASE_SCHEMA_VERSION,
    validate_cognitive_case_file,
)


# ---------------------------------------------------------------------------
# Characterization: `cognitive case validate` and `cognitive import` have no
# presentation surface. `case validate` prints one status line plus the
# validator's data-layer error items; `import` prints one-line write
# confirmations and writes a trace JSON exchange file. Neither command reads
# a language setting, so their output is pinned to English in every locale
# and both reject `--language` (the top-level rejection is also covered by
# tests/test_cognitive_analysis_i18n.py).
# ---------------------------------------------------------------------------


VALIDATE_PASS_OUTPUT = "Cognitive Case validation: PASS\n"

VALIDATE_FAIL_OUTPUT = (
    "Cognitive Case validation: FAIL\n"
    "- schema_version must be inferdoctor.cognitive.case.v1\n"
    "- case_id is required\n"
    "- at least one semantic expectation is required\n"
)


def _valid_case(tmp_path):
    path = tmp_path / "case.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": COGNITIVE_CASE_SCHEMA_VERSION,
                "case_id": "case-1",
                "expected_intent": "refund",
            }
        ),
        encoding="utf-8",
    )
    return path


def _invalid_case(tmp_path):
    path = tmp_path / "bad-case.json"
    path.write_text(
        json.dumps({"foo": 1}),
        encoding="utf-8",
    )
    return path


def _spans_file(tmp_path):
    path = tmp_path / "spans.json"
    path.write_text(
        json.dumps(
            [
                {
                    "name": "llm span",
                    "context": {
                        "trace_id": "trace-1",
                        "span_id": "span-llm",
                    },
                    "status_code": "OK",
                    "attributes": {
                        "openinference.span.kind": "LLM",
                    },
                }
            ]
        ),
        encoding="utf-8",
    )
    return path


def _set_locale(monkeypatch, locale):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    if locale is not None:
        monkeypatch.setenv("LANG", locale)


@pytest.mark.parametrize("locale", [None, "zh_CN.UTF-8", "ja_JP.UTF-8"])
def test_case_validate_pass_output_is_locale_invariant(
    tmp_path, capsys, monkeypatch, locale
):
    _set_locale(monkeypatch, locale)

    assert main(["cognitive", "case", "validate", str(_valid_case(tmp_path))]) == 0

    assert capsys.readouterr().out == VALIDATE_PASS_OUTPUT


@pytest.mark.parametrize("locale", [None, "zh_CN.UTF-8", "ja_JP.UTF-8"])
def test_case_validate_fail_output_and_errors_are_locale_invariant(
    tmp_path, capsys, monkeypatch, locale
):
    _set_locale(monkeypatch, locale)

    assert main(["cognitive", "case", "validate", str(_invalid_case(tmp_path))]) == 1

    # The error items are data-layer validator text and stay verbatim.
    assert capsys.readouterr().out == VALIDATE_FAIL_OUTPUT


@pytest.mark.parametrize("locale", [None, "zh_CN.UTF-8", "ja_JP.UTF-8"])
def test_case_validate_result_dict_is_locale_invariant(
    tmp_path, monkeypatch, locale
):
    _set_locale(monkeypatch, locale)

    assert validate_cognitive_case_file(str(_invalid_case(tmp_path))) == {
        "status": "FAIL",
        "errors": [
            "schema_version must be inferdoctor.cognitive.case.v1",
            "case_id is required",
            "at least one semantic expectation is required",
        ],
        "case_id": None,
    }


def test_case_validate_rejects_surface_language_flag(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "cognitive",
                "case",
                "validate",
                str(_valid_case(tmp_path)),
                "--language",
                "zh",
            ]
        )

    assert exc.value.code == 2


@pytest.mark.parametrize("locale", [None, "zh_CN.UTF-8", "ja_JP.UTF-8"])
def test_import_output_and_trace_file_are_locale_invariant(
    tmp_path, capsys, monkeypatch, locale
):
    _set_locale(monkeypatch, locale)
    output_path = tmp_path / "trace.json"

    assert (
        main(
            [
                "cognitive",
                "import",
                "openinference",
                "--input",
                str(_spans_file(tmp_path)),
                "--output",
                str(output_path),
            ]
        )
        == 0
    )

    assert capsys.readouterr().out == (
        "Wrote Cognitive Trace: {0}\n"
        "mapped spans: 1\n".format(output_path)
    )

    # The written trace is a cross-run exchange file: identical bytes in
    # every locale.
    baseline = tmp_path / "baseline.json"
    if locale is None:
        baseline.write_bytes(output_path.read_bytes())
    else:
        _set_locale(monkeypatch, None)
        assert (
            main(
                [
                    "cognitive",
                    "import",
                    "openinference",
                    "--input",
                    str(_spans_file(tmp_path)),
                    "--output",
                    str(baseline),
                ]
            )
            == 0
        )
        capsys.readouterr()
        assert output_path.read_bytes() == baseline.read_bytes()


def test_import_rejects_surface_language_flag(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "cognitive",
                "import",
                "openinference",
                "--input",
                str(_spans_file(tmp_path)),
                "--output",
                str(tmp_path / "trace.json"),
                "--language",
                "zh",
            ]
        )

    assert exc.value.code == 2
