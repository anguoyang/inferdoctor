# Data-layer i18n for experience (design doc INFERDOCTOR_I18N_DATA_LAYER_DESIGN,
# slice 8, A2 form): PROFILES stores TRANSLATIONS keys for its natural-language
# fields; render_profile resolves them at the consumption point. The two
# apply_* injectors compose the profile artifacts in English so the report
# objects (and the perf JSON rendered from them) stay language-neutral; the
# perf and optimize renderers localize the injected artifacts at display
# time via the localizers in core/experience.py.
import copy
import json

import pytest

from inferdoctor.core.experience import (
    PROFILES,
    apply_profile_to_optimization_report,
    apply_profile_to_perf_result,
    get_profile,
    localize_profile_explanation,
    localize_profile_text,
    profile_summary,
    render_profile,
    resolved_profile,
)
from inferdoctor.core.optimization_plan import build_optimization_plan, render_plan_json
from inferdoctor.core.optimize import OptimizationReport, render_optimization_report
from inferdoctor.core.perf import PerfResult, perf_result_to_dict, render_perf_json, render_perf_markdown, render_perf_result
from inferdoctor.i18n import TRANSLATIONS, t


_COMPOSITION_KEYS = {
    "experience_profile_summary",
    "experience_perf_warning",
    "experience_perf_explanation",
    "experience_optimize_block_observation",
    "experience_optimize_caveat",
}


def _data_keys():
    keys = set(_COMPOSITION_KEYS)
    for profile in PROFILES.values():
        keys.add(profile.title)
        keys.add(profile.description)
        keys.update(profile.what_matters)
        keys.update(profile.heuristic_ranges)
        keys.update(profile.progress_feedback)
        keys.update(profile.caveats)
    return keys


_SUMMARY_EN = "Profile customer-service: prioritize TTFT, Streaming, Endpoint stability."
_SUMMARY_ZH = "体验画像 customer-service：优先关注TTFT, 流式输出, 端点稳定性。"
_SUMMARY_JA = "体験プロファイル customer-service：TTFT, ストリーミング, エンドポイントの安定性を優先します。"
_WARNING_EN = "Experience profile customer-service uses heuristic expectations, not benchmark thresholds."
_WARNING_ZH = "体验画像 customer-service 使用的是经验预期，不是基准测试阈值。"
_FRAGMENT_EN = "For Customer Service Assistant, TTFT under ~1.5s is usually comfortable for demos"
_FRAGMENT_ZH = "对于客户服务助手，演示时 TTFT 低于约 1.5 秒通常比较舒适"
_BLOCK_EN = (
    "Observation: Experience profile is Customer Service Assistant.\n"
    "Impact: TTFT under ~1.5s is usually comfortable for demos\n"
    "Action: Show retrieval or policy-check phase\n"
    "Next: inferdoctor template smoke-test\n"
    "Limitation: Do not send real customer data in smoke tests."
)
_BLOCK_ZH = (
    "观察：体验画像是客户服务助手。\n"
    "影响：演示时 TTFT 低于约 1.5 秒通常比较舒适\n"
    "行动：显示检索或政策检查阶段\n"
    "下一步：inferdoctor template smoke-test\n"
    "限制：不要在冒烟测试中发送真实客户数据。"
)
_BLOCK_JA = (
    "観察: 体験プロファイルはカスタマーサービスアシスタントです。\n"
    "影響: デモでは TTFT が約1.5秒未満だと通常は快適です\n"
    "アクション: 検索またはポリシー確認のフェーズを表示する\n"
    "次の対応: inferdoctor template smoke-test\n"
    "制限: スモークテストで実際の顧客データを送信しないでください。"
)
_CAVEAT_EN = "Experience profile ranges are heuristics, not universal SLA guarantees."
_CAVEAT_ZH = "体验画像的范围是经验值，并非通用的 SLA 保证。"


def test_experience_data_keys_aligned_across_languages():
    keys = _data_keys()
    assert len(keys) == 106
    for language in ("en", "zh", "ja"):
        assert keys <= set(TRANSLATIONS[language])
    # The full catalog stays aligned across languages.
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["zh"]) == set(TRANSLATIONS["ja"])


def test_experience_data_fields_store_keys_not_text():
    for profile in PROFILES.values():
        assert profile.title in TRANSLATIONS["en"]
        assert profile.description in TRANSLATIONS["en"]
        for key in (
            list(profile.what_matters)
            + list(profile.heuristic_ranges)
            + list(profile.progress_feedback)
            + list(profile.caveats)
        ):
            assert key in TRANSLATIONS["en"]
        # Ids and command strings stay literal, never keys.
        assert profile.name not in TRANSLATIONS["en"]
        for template in profile.templates:
            assert template not in TRANSLATIONS["en"]
        for command in profile.checks:
            assert command.startswith("inferdoctor ")
            assert command not in TRANSLATIONS["en"]


@pytest.mark.parametrize("language", ["zh", "ja"])
def test_experience_profile_body_fully_localized(language):
    profile = get_profile("rag")
    rendered = render_profile(profile, language=language)
    resolved = resolved_profile(profile, language)

    assert resolved.title in rendered
    assert resolved.description in rendered
    for item in (
        list(resolved.what_matters)
        + list(resolved.heuristic_ranges)
        + list(resolved.progress_feedback)
        + list(resolved.caveats)
    ):
        assert "- {0}".format(item) in rendered
    # No unresolved key leaks into the output.
    for key in _data_keys():
        assert key not in rendered
    # The localized body actually differs from the English body.
    assert resolved.title != resolved_profile(profile, "en").title
    # Template ids and commands stay literal.
    assert "- dify-rag" in rendered
    assert "- inferdoctor optimize rag" in rendered


def test_experience_resolution_falls_back_to_english():
    profile = get_profile("customer-service")
    # Unsupported languages fall back to the English text (t() semantics).
    assert resolved_profile(profile, "xx").title == "Customer Service Assistant"
    assert profile_summary(profile, "xx") == _SUMMARY_EN
    # The render-time localizers leave non-experience text untouched.
    assert localize_profile_text("Some unrelated report text.", "zh") == "Some unrelated report text."
    assert localize_profile_explanation("A plain explanation.", "ja") == "A plain explanation."
    assert localize_profile_text(_SUMMARY_EN, "en") == _SUMMARY_EN


def _perf_result():
    return PerfResult(
        mode="endpoint",
        endpoint="http://127.0.0.1:8000/v1",
        model="local-model",
        reachable=True,
        openai_compatible="yes",
        total_latency_seconds=1.2,
        successful_runs=1,
        failed_runs=0,
        experience_explanation="Base explanation.",
    )


def test_perf_injection_is_english_and_json_neutral():
    result = apply_profile_to_perf_result(_perf_result(), "customer-service")

    # The injected artifacts are composed in English, exactly as before.
    assert result.suggestions[-1] == _SUMMARY_EN
    assert result.warnings[-1] == _WARNING_EN
    assert result.experience_explanation == "Base explanation. " + _FRAGMENT_EN
    assert result.raw_data["experience_profile"] == "customer-service"

    # The JSON rendering carries the same English artifacts (language-neutral).
    data = json.loads(render_perf_json(result))
    assert data["suggestions"][-1] == _SUMMARY_EN
    assert data["warnings"][-1] == _WARNING_EN
    assert data["experience_read"]["explanation"] == "Base explanation. " + _FRAGMENT_EN

    # Rendering in any language does not mutate the result or its JSON.
    before = copy.deepcopy(perf_result_to_dict(result))
    for language in ("en", "zh", "ja"):
        render_perf_result(result, language=language)
        render_perf_markdown(result, language=language)
    assert perf_result_to_dict(result) == before


def test_perf_render_localizes_injected_artifacts():
    result = apply_profile_to_perf_result(_perf_result(), "customer-service")

    rendered_en = render_perf_result(result, language="en")
    assert _SUMMARY_EN in rendered_en
    assert _WARNING_EN in rendered_en
    assert "Base explanation. " + _FRAGMENT_EN in rendered_en

    rendered_zh = render_perf_result(result, language="zh")
    assert _SUMMARY_ZH in rendered_zh
    assert _WARNING_ZH in rendered_zh
    assert "Base explanation. " + _FRAGMENT_ZH in rendered_zh
    assert _SUMMARY_EN not in rendered_zh
    assert _WARNING_EN not in rendered_zh

    markdown_zh = render_perf_markdown(result, language="zh")
    assert _SUMMARY_ZH in markdown_zh
    assert _WARNING_ZH in markdown_zh
    markdown_en = render_perf_markdown(result, language="en")
    assert _SUMMARY_EN in markdown_en
    assert _WARNING_EN in markdown_en


def _optimization_report():
    return OptimizationReport(
        "Endpoint UX Optimization Advice",
        ["Streaming: not provided"],
        ["No measured bottleneck was supplied."],
        ["Observation: Nothing to optimize yet."],
        ["inferdoctor perf endpoint"],
        ["Advice is heuristic."],
    )


def test_optimize_injection_is_english_and_render_localizes():
    report = apply_profile_to_optimization_report(_optimization_report(), "customer-service")

    # The injected artifacts are composed in English, exactly as before.
    assert report.situation[-1] == _SUMMARY_EN
    assert report.quick_wins[0] == _BLOCK_EN
    assert report.caveats[-1] == _CAVEAT_EN

    rendered_en = render_optimization_report(report, language="en")
    assert _SUMMARY_EN in rendered_en
    assert _BLOCK_EN.splitlines()[0] in rendered_en
    assert _CAVEAT_EN in rendered_en

    rendered_zh = render_optimization_report(report, language="zh")
    assert _SUMMARY_ZH in rendered_zh
    assert _BLOCK_ZH.splitlines()[0] in rendered_zh
    assert "影响：演示时 TTFT 低于约 1.5 秒通常比较舒适" in rendered_zh
    assert "限制：不要在冒烟测试中发送真实客户数据。" in rendered_zh
    assert _CAVEAT_ZH in rendered_zh
    assert _SUMMARY_EN not in rendered_zh
    assert _CAVEAT_EN not in rendered_zh

    rendered_ja = render_optimization_report(report, language="ja")
    assert _BLOCK_JA.splitlines()[0] in rendered_ja
    assert _SUMMARY_JA in rendered_ja


@pytest.mark.parametrize(
    "language,golden",
    [("zh", _BLOCK_ZH), ("ja", _BLOCK_JA)],
)
def test_optimize_block_labels_leave_no_english_residue(language, golden):
    localized = localize_profile_text(_BLOCK_EN, language)
    assert localized == golden
    # The five structural labels localize with the block; no English
    # line-leading label survives in the zh/ja block.
    assert len(localized.splitlines()) == 5
    for line in localized.splitlines():
        assert not line.startswith(("Observation:", "Impact:", "Action:", "Next:", "Limitation:"))


def test_profile_summary_composer_languages():
    profile = get_profile("customer-service")
    assert profile_summary(profile) == _SUMMARY_EN
    assert profile_summary(profile, "zh") == _SUMMARY_ZH
    assert profile_summary(profile, "ja") == _SUMMARY_JA
    # The summary is composed from the resolved what_matters keys.
    assert t(profile.what_matters[0], "zh") in _SUMMARY_ZH


def test_stack_plan_generation_stays_english():
    plan = build_optimization_plan(profile="restaurant-ordering", streaming=True)

    assert (
        "Profile restaurant-ordering: prioritize Fast first response, "
        "Reliable menu/policy grounding, Streaming for longer explanations."
        in plan["observations"]
    )
    observations = [action["observation"] for action in plan["actions"]]
    assert "Application profile is Restaurant Ordering Assistant." in observations
    # The plan JSON rendering is unchanged English (language-neutral).
    data = json.loads(render_plan_json(plan))
    assert data["observations"] == plan["observations"]
