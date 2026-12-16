from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, Iterable, List, Optional

from inferdoctor.core.optimize import OptimizationReport
from inferdoctor.core.perf import PerfResult
from inferdoctor.i18n import detect_system_language, normalize_language, t


@dataclass(frozen=True)
class ExperienceProfile:
    name: str
    title: str
    description: str
    what_matters: List[str]
    heuristic_ranges: List[str]
    progress_feedback: List[str]
    templates: List[str]
    checks: List[str]
    caveats: List[str]


# Data-layer i18n (A2 form): title/description/what_matters/heuristic_ranges/
# progress_feedback/caveats hold TRANSLATIONS keys, resolved at the
# consumption points (render_profile, the profile-text composers below, and
# the render-time localizers). name, templates, and checks stay literal
# (profile ids, template ids, and command strings are neutral).
PROFILES: Dict[str, ExperienceProfile] = {
    "interactive-chat": ExperienceProfile(
        name="interactive-chat",
        title="experience_interactive_chat_title",
        description="experience_interactive_chat_description",
        what_matters=["experience_interactive_chat_what_matters_1", "experience_interactive_chat_what_matters_2", "experience_interactive_chat_what_matters_3", "experience_interactive_chat_what_matters_4"],
        heuristic_ranges=["experience_interactive_chat_heuristic_ranges_1", "experience_interactive_chat_heuristic_ranges_2", "experience_interactive_chat_heuristic_ranges_3"],
        progress_feedback=["experience_interactive_chat_progress_feedback_1", "experience_interactive_chat_progress_feedback_2", "experience_interactive_chat_progress_feedback_3"],
        templates=["ollama-chat", "customer-service"],
        checks=["inferdoctor perf streaming", "inferdoctor optimize endpoint"],
        caveats=["experience_interactive_chat_caveats_1"],
    ),
    "customer-service": ExperienceProfile(
        name="customer-service",
        title="experience_customer_service_title",
        description="experience_customer_service_description",
        what_matters=["experience_customer_service_what_matters_1", "experience_customer_service_what_matters_2", "experience_customer_service_what_matters_3", "experience_customer_service_what_matters_4", "experience_customer_service_what_matters_5"],
        heuristic_ranges=["experience_customer_service_heuristic_ranges_1", "experience_customer_service_heuristic_ranges_2"],
        progress_feedback=["experience_customer_service_progress_feedback_1", "experience_customer_service_progress_feedback_2", "experience_customer_service_progress_feedback_3"],
        templates=["customer-service"],
        checks=["inferdoctor template smoke-test", "inferdoctor perf baseline create", "inferdoctor perf compare"],
        caveats=["experience_customer_service_caveats_1"],
    ),
    "restaurant-ordering": ExperienceProfile(
        name="restaurant-ordering",
        title="experience_restaurant_ordering_title",
        description="experience_restaurant_ordering_description",
        what_matters=["experience_restaurant_ordering_what_matters_1", "experience_restaurant_ordering_what_matters_2", "experience_restaurant_ordering_what_matters_3", "experience_restaurant_ordering_what_matters_4"],
        heuristic_ranges=["experience_restaurant_ordering_heuristic_ranges_1", "experience_restaurant_ordering_heuristic_ranges_2"],
        progress_feedback=["experience_restaurant_ordering_progress_feedback_1", "experience_restaurant_ordering_progress_feedback_2", "experience_restaurant_ordering_progress_feedback_3"],
        templates=["restaurant-ordering"],
        checks=["inferdoctor stack plan", "inferdoctor template validate", "inferdoctor perf streaming"],
        caveats=["experience_restaurant_ordering_caveats_1"],
    ),
    "document-qa": ExperienceProfile(
        name="document-qa",
        title="experience_document_qa_title",
        description="experience_document_qa_description",
        what_matters=["experience_document_qa_what_matters_1", "experience_document_qa_what_matters_2", "experience_document_qa_what_matters_3", "experience_document_qa_what_matters_4"],
        heuristic_ranges=["experience_document_qa_heuristic_ranges_1", "experience_document_qa_heuristic_ranges_2"],
        progress_feedback=["experience_document_qa_progress_feedback_1", "experience_document_qa_progress_feedback_2", "experience_document_qa_progress_feedback_3"],
        templates=["local-doc-qa", "personal-kb"],
        checks=["inferdoctor optimize rag", "inferdoctor perf streaming"],
        caveats=["experience_document_qa_caveats_1"],
    ),
    "rag": ExperienceProfile(
        name="rag",
        title="experience_rag_title",
        description="experience_rag_description",
        what_matters=["experience_rag_what_matters_1", "experience_rag_what_matters_2", "experience_rag_what_matters_3", "experience_rag_what_matters_4", "experience_rag_what_matters_5", "experience_rag_what_matters_6"],
        heuristic_ranges=["experience_rag_heuristic_ranges_1", "experience_rag_heuristic_ranges_2"],
        progress_feedback=["experience_rag_progress_feedback_1", "experience_rag_progress_feedback_2", "experience_rag_progress_feedback_3"],
        templates=["local-doc-qa", "dify-rag"],
        checks=["inferdoctor optimize rag", "inferdoctor stack plan --goal document-qa"],
        caveats=["experience_rag_caveats_1"],
    ),
    "local-api": ExperienceProfile(
        name="local-api",
        title="experience_local_api_title",
        description="experience_local_api_description",
        what_matters=["experience_local_api_what_matters_1", "experience_local_api_what_matters_2", "experience_local_api_what_matters_3", "experience_local_api_what_matters_4", "experience_local_api_what_matters_5"],
        heuristic_ranges=["experience_local_api_heuristic_ranges_1", "experience_local_api_heuristic_ranges_2"],
        progress_feedback=["experience_local_api_progress_feedback_1", "experience_local_api_progress_feedback_2", "experience_local_api_progress_feedback_3"],
        templates=["openai-compatible-api", "vllm-api", "sglang-api"],
        checks=["inferdoctor check vllm", "inferdoctor check sglang", "inferdoctor perf endpoint"],
        caveats=["experience_local_api_caveats_1"],
    ),
    "batch-processing": ExperienceProfile(
        name="batch-processing",
        title="experience_batch_processing_title",
        description="experience_batch_processing_description",
        what_matters=["experience_batch_processing_what_matters_1", "experience_batch_processing_what_matters_2", "experience_batch_processing_what_matters_3", "experience_batch_processing_what_matters_4"],
        heuristic_ranges=["experience_batch_processing_heuristic_ranges_1", "experience_batch_processing_heuristic_ranges_2"],
        progress_feedback=["experience_batch_processing_progress_feedback_1", "experience_batch_processing_progress_feedback_2", "experience_batch_processing_progress_feedback_3"],
        templates=["openai-compatible-api"],
        checks=["inferdoctor perf endpoint --runs 3", "inferdoctor optimize endpoint"],
        caveats=["experience_batch_processing_caveats_1"],
    ),
    "internal-prototype": ExperienceProfile(
        name="internal-prototype",
        title="experience_internal_prototype_title",
        description="experience_internal_prototype_description",
        what_matters=["experience_internal_prototype_what_matters_1", "experience_internal_prototype_what_matters_2", "experience_internal_prototype_what_matters_3", "experience_internal_prototype_what_matters_4"],
        heuristic_ranges=["experience_internal_prototype_heuristic_ranges_1", "experience_internal_prototype_heuristic_ranges_2"],
        progress_feedback=["experience_internal_prototype_progress_feedback_1", "experience_internal_prototype_progress_feedback_2", "experience_internal_prototype_progress_feedback_3"],
        templates=["customer-service", "restaurant-ordering", "local-doc-qa"],
        checks=["inferdoctor quickstart", "inferdoctor template smoke-test", "inferdoctor perf baseline create"],
        caveats=["experience_internal_prototype_caveats_1"],
    ),
}

def profile_names() -> List[str]:
    return sorted(PROFILES)


def get_profile(name: Optional[str]) -> Optional[ExperienceProfile]:
    if not name:
        return None
    return PROFILES[name]


def resolved_profile(profile: ExperienceProfile, language: str = "en") -> ExperienceProfile:
    """Return a copy of the profile with its data-layer text fields resolved
    to display text in the given language. The id-like fields (name,
    templates, checks) stay literal. Resolution goes through t(), so an
    unknown key or language falls back to the English text."""
    return replace(
        profile,
        title=t(profile.title, language),
        description=t(profile.description, language),
        what_matters=[t(item, language) for item in profile.what_matters],
        heuristic_ranges=[t(item, language) for item in profile.heuristic_ranges],
        progress_feedback=[t(item, language) for item in profile.progress_feedback],
        caveats=[t(item, language) for item in profile.caveats],
    )


def render_profile(profile: ExperienceProfile, language: str = "auto") -> str:
    resolved = resolved_profile(profile, language)
    lines = [
        t("experience_title", language),
        "=" * 57,
        t("experience_name", language, name=profile.name),
        t("experience_profile_title", language, title=resolved.title),
        t("experience_description", language, description=resolved.description),
        "",
        t("experience_what_matters", language),
    ]
    lines.extend("- {0}".format(item) for item in resolved.what_matters)
    lines.extend(["", t("experience_heuristic_ranges", language)])
    lines.extend("- {0}".format(item) for item in resolved.heuristic_ranges)
    lines.extend(["", t("experience_progress_feedback", language)])
    lines.extend("- {0}".format(item) for item in resolved.progress_feedback)
    lines.extend(["", t("experience_templates", language)])
    lines.extend("- {0}".format(item) for item in profile.templates)
    lines.extend(["", t("experience_commands", language)])
    lines.extend("- {0}".format(item) for item in profile.checks)
    lines.extend(["", t("experience_caveats", language)])
    lines.extend("- {0}".format(item) for item in resolved.caveats)
    lines.extend(["", t("experience_heuristic_note", language)])
    return "\n".join(lines)


def profile_summary(profile: ExperienceProfile, language: str = "en") -> str:
    resolved = resolved_profile(profile, language)
    return t(
        "experience_profile_summary",
        language,
        name=profile.name,
        matters=", ".join(resolved.what_matters[:3]),
    )


def _profile_warning(profile: ExperienceProfile, language: str = "en") -> str:
    return t("experience_perf_warning", language, name=profile.name)


def _profile_explanation_fragment(profile: ExperienceProfile, language: str = "en") -> str:
    resolved = resolved_profile(profile, language)
    return t(
        "experience_perf_explanation",
        language,
        title=resolved.title,
        range=resolved.heuristic_ranges[0],
    )


def _profile_quick_win_block(profile: ExperienceProfile, language: str = "en") -> str:
    resolved = resolved_profile(profile, language)
    # The five line-leading labels are presentation-only: the block is
    # assembled from the same five structural slots in a fixed order in
    # every language (reusing the advise blocks' label keys from
    # core/optimize.py), and nothing parses the block back by label text,
    # so the labels localize with the block language. The command value
    # itself stays literal; only its label localizes.
    return "\n".join(
        [
            t(
                "optimize_data_label_observation",
                language,
                value=t("experience_optimize_block_observation", language, title=resolved.title),
            ),
            t("optimize_data_label_impact", language, value=resolved.heuristic_ranges[0]),
            t("optimize_data_label_action", language, value=resolved.progress_feedback[0]),
            t("optimize_data_label_next", language, value=profile.checks[0]),
            t("optimize_data_label_limitation", language, value=resolved.caveats[0]),
        ]
    )


def _profile_caveat(language: str = "en") -> str:
    return t("experience_optimize_caveat", language)


# The apply_* injectors below compose the profile artifacts in English, so
# the report objects (and the perf JSON rendered from them) stay
# language-neutral and byte-identical in every language. The perf and
# optimize renderers localize the injected artifacts at display time via
# localize_profile_text / localize_profile_explanation, which recompose the
# same deterministic artifacts in the render language and swap exact
# matches; anything else is shown unchanged.
def apply_profile_to_perf_result(result: PerfResult, profile_name: Optional[str]) -> PerfResult:
    profile = get_profile(profile_name)
    if not profile:
        return result
    suggestions = list(result.suggestions) + [profile_summary(profile)]
    warnings = list(result.warnings) + [_profile_warning(profile)]
    explanation = result.experience_explanation
    if explanation:
        explanation += " "
    explanation += _profile_explanation_fragment(profile)
    raw_data = dict(result.raw_data)
    raw_data["experience_profile"] = profile.name
    return replace(
        result,
        suggestions=suggestions,
        warnings=warnings,
        experience_explanation=explanation,
        raw_data=raw_data,
    )


def apply_profile_to_optimization_report(report: OptimizationReport, profile_name: Optional[str]) -> OptimizationReport:
    profile = get_profile(profile_name)
    if not profile:
        return report
    situation = list(report.situation) + [profile_summary(profile)]
    quick_wins = [_profile_quick_win_block(profile)] + list(report.quick_wins)
    caveats = list(report.caveats) + [_profile_caveat()]
    return OptimizationReport(report.title, situation, list(report.bottlenecks), quick_wins[:5], list(report.next_commands), caveats)


def _resolved_language(language: str) -> str:
    if language == "auto":
        return detect_system_language()
    try:
        return normalize_language(language)
    except ValueError:
        return "en"


def _artifact_variants(language: str) -> Iterable[tuple]:
    for profile in PROFILES.values():
        yield profile_summary(profile), profile_summary(profile, language)
        yield _profile_warning(profile), _profile_warning(profile, language)
        yield _profile_quick_win_block(profile), _profile_quick_win_block(profile, language)
    yield _profile_caveat(), _profile_caveat(language)


def localize_profile_text(text: str, language: str = "auto") -> str:
    """Localize one experience-profile artifact (profile summary, perf
    warning, quick-win block, or profile caveat) for display. The artifacts
    are deterministic compositions of a profile, so an exact match against
    the English composition identifies the text; anything else — including
    all non-experience report text — is returned unchanged."""
    if _resolved_language(language) == "en":
        return text
    for english, localized in _artifact_variants(language):
        if text == english:
            return localized
    return text


def localize_profile_explanation(text: str, language: str = "auto") -> str:
    """Localize the experience fragment appended to a perf result's
    experience explanation. The fragment is always appended last (after a
    separating space when a base explanation exists), so only a matching
    suffix is replaced; the base explanation is left unchanged."""
    if _resolved_language(language) == "en":
        return text
    for profile in PROFILES.values():
        english = _profile_explanation_fragment(profile)
        if text == english:
            return _profile_explanation_fragment(profile, language)
        suffix = " " + english
        if text.endswith(suffix):
            return text[: -len(suffix)] + " " + _profile_explanation_fragment(profile, language)
    return text
