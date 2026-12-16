from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from inferdoctor.i18n import t


@dataclass(frozen=True)
class OptimizationReport:
    title: str
    situation: List[str] = field(default_factory=list)
    bottlenecks: List[str] = field(default_factory=list)
    quick_wins: List[str] = field(default_factory=list)
    next_commands: List[str] = field(default_factory=list)
    caveats: List[str] = field(default_factory=list)


def _model_size_number(model_size: Optional[str]) -> Optional[float]:
    if not model_size:
        return None
    text = model_size.strip().lower()
    if text.endswith("b"):
        text = text[:-1]
    try:
        return float(text)
    except ValueError:
        return None


def _fmt(value: Optional[float], unit: str = "") -> str:
    if value is None:
        return "not provided"
    return "{0:g}{1}".format(value, unit)


def _fmt_endpoint(value: Optional[float], unit: str, language: str) -> str:
    # advise_endpoint-only variant of _fmt: the missing-value placeholder is
    # advisor-generated text, so it follows the requested language. _fmt
    # itself stays untouched and is still used for command strings, whose
    # placeholders are literal in every language.
    if value is None:
        return t("optimize_data_not_provided", language)
    return _fmt(value, unit)


def _fmt_rag(value: Optional[float], unit: str, language: str) -> str:
    # advise_rag-only variant of _fmt, mirroring _fmt_endpoint: the
    # missing-value placeholder in situation lines follows the requested
    # language; _fmt itself stays literal for command strings.
    if value is None:
        return t("optimize_data_not_provided", language)
    return _fmt(value, unit)


def _labeled_block(
    language: str,
    observation: str,
    impact: str,
    action: str,
    next_command: str,
    limitation: str,
) -> str:
    # The five quick-win block labels are presentation-only: each block is
    # assembled from the same five structural slots in a fixed order in
    # every language, and nothing parses a block back by its label text
    # (render_optimization_report splits blocks by lines, never by label),
    # so the labels localize with the report language (hub Issue #42
    # ruling, question 3 / design section 7-5). The next_command value
    # itself stays literal; only its label localizes.
    return "\n".join(
        [
            t("optimize_data_label_observation", language, value=observation),
            t("optimize_data_label_impact", language, value=impact),
            t("optimize_data_label_action", language, value=action),
            t("optimize_data_label_next", language, value=next_command),
            t("optimize_data_label_limitation", language, value=limitation),
        ]
    )


def advise_endpoint(
    runtime: Optional[str] = None,
    vram_gib: Optional[float] = None,
    model_size: Optional[str] = None,
    quant: Optional[str] = None,
    streaming: bool = False,
    ttft: Optional[float] = None,
    tps: Optional[float] = None,
    latency: Optional[float] = None,
    context_tokens: Optional[int] = None,
    ttft_variance: Optional[float] = None,
    containerized: bool = False,
    docker: bool = False,
    cold_start: bool = False,
    cpu_fallback_suspected: bool = False,
    language: str = "en",
) -> OptimizationReport:
    # The default stays pinned to "en" (not "auto"), matching the estimate
    # generators: unwired callers keep byte-identical English output in
    # every locale, and the CLI dispatch passes its resolved language
    # explicitly. Advisor-authored text localizes, and so do the situation
    # field labels and the quick-win block labels (Observation:/Impact:/
    # Action:/Next:/Limitation:) — the labels are presentation-only and
    # are never parsed back (hub Issue #42 ruling, question 3). Commands,
    # runtime names, and supplied values stay literal.
    runtime_label = runtime or "openai-compatible"
    size_b = _model_size_number(model_size)
    situation = [
        t("optimize_data_label_runtime", language, value=runtime_label),
        t("optimize_data_label_vram", language, value=_fmt_endpoint(vram_gib, " GiB", language)),
        t(
            "optimize_data_label_model_size",
            language,
            value=model_size or t("optimize_data_not_provided", language),
        ),
        t(
            "optimize_data_label_quantization",
            language,
            value=quant or t("optimize_data_not_provided", language),
        ),
        t(
            "optimize_data_label_streaming",
            language,
            value=t("optimize_data_streaming_enabled", language)
            if streaming
            else t("optimize_data_streaming_not_provided", language),
        ),
        t("optimize_data_label_observed_ttft", language, value=_fmt_endpoint(ttft, "s", language)),
        t("optimize_data_label_observed_tps", language, value=_fmt_endpoint(tps, " tok/s", language)),
        t(
            "optimize_data_label_observed_total_latency",
            language,
            value=_fmt_endpoint(latency, "s", language),
        ),
        t(
            "optimize_data_label_context_tokens",
            language,
            value=context_tokens
            if context_tokens is not None
            else t("optimize_data_not_provided", language),
        ),
        t("optimize_data_label_ttft_variance", language, value=_fmt_endpoint(ttft_variance, "x", language)),
        t(
            "optimize_data_label_containerized",
            language,
            value=t("optimize_data_yes", language)
            if containerized
            else t("optimize_data_not_provided_or_no", language),
        ),
        t(
            "optimize_data_label_docker_involved",
            language,
            value=t("optimize_data_yes", language)
            if docker
            else t("optimize_data_not_provided_or_no", language),
        ),
        t(
            "optimize_data_label_cold_start_observed",
            language,
            value=t("optimize_data_yes", language)
            if cold_start
            else t("optimize_data_not_provided_or_no", language),
        ),
        t(
            "optimize_data_label_cpu_fallback_suspected",
            language,
            value=t("optimize_data_yes", language)
            if cpu_fallback_suspected
            else t("optimize_data_not_provided_or_no", language),
        ),
    ]
    bottlenecks: List[str] = []
    recommendations: List[tuple[int, str]] = []

    def add(priority: int, observation: str, impact: str, action: str, next_command: str, limitation: str) -> None:
        bottlenecks.append(observation)
        recommendations.append(
            (
                priority,
                _labeled_block(language, observation, impact, action, next_command, limitation),
            )
        )

    if not streaming:
        add(
            10,
            t("optimize_data_streaming_obs", language),
            t("optimize_data_streaming_impact", language),
            t("optimize_data_streaming_action", language),
            "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
            t("optimize_data_streaming_limitation", language),
        )
    if ttft is not None and ttft > 2.0:
        add(
            20,
            t("optimize_data_ttft_obs", language),
            t("optimize_data_ttft_impact", language),
            t("optimize_data_ttft_action", language),
            "inferdoctor optimize endpoint --streaming --ttft {0:g}".format(ttft),
            t("optimize_data_ttft_limitation", language),
        )
    if cold_start:
        add(
            25,
            t("optimize_data_cold_start_obs", language),
            t("optimize_data_cold_start_impact", language),
            t("optimize_data_cold_start_action", language),
            "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model --warmup 1 --runs 2",
            t("optimize_data_cold_start_limitation", language),
        )
    if ttft_variance is not None and ttft_variance >= 2.0:
        add(
            30,
            t("optimize_data_ttft_variance_obs", language),
            t("optimize_data_ttft_variance_impact", language),
            t("optimize_data_ttft_variance_action", language),
            "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model --runs 3",
            t("optimize_data_ttft_variance_limitation", language),
        )
    if latency is not None and latency > 8.0:
        add(
            40,
            t("optimize_data_latency_obs", language),
            t("optimize_data_latency_impact", language),
            t("optimize_data_latency_action", language),
            "inferdoctor model fit --size {0} --quant {1} --vram {2}".format(model_size or "14b", quant or "q4", _fmt(vram_gib) if vram_gib is not None else "24"),
            t("optimize_data_latency_limitation", language),
        )
    if tps is not None and tps < 20:
        add(
            50,
            t("optimize_data_tps_obs", language),
            t("optimize_data_tps_impact", language),
            t("optimize_data_tps_action", language),
            "inferdoctor optimize endpoint --streaming --tps {0:g}".format(tps),
            t("optimize_data_tps_limitation", language),
        )
    if context_tokens is not None and context_tokens > 8192:
        add(
            55,
            t("optimize_data_context_obs", language),
            t("optimize_data_context_impact", language),
            t("optimize_data_context_action", language),
            "inferdoctor optimize rag --top-k 4 --streaming",
            t("optimize_data_context_limitation", language),
        )
    if cpu_fallback_suspected:
        add(
            60,
            t("optimize_data_cpu_fallback_obs", language),
            t("optimize_data_cpu_fallback_impact", language),
            t("optimize_data_cpu_fallback_action", language),
            "inferdoctor check nvidia && inferdoctor check cuda",
            t("optimize_data_cpu_fallback_limitation", language),
        )
    if size_b and vram_gib:
        if size_b >= 32 and vram_gib <= 24:
            add(
                65,
                t("optimize_data_size_32b_obs", language),
                t("optimize_data_size_32b_impact", language),
                t("optimize_data_size_32b_action", language),
                "inferdoctor model fit --size 32b --quant {0} --vram {1:g}".format(quant or "q4", vram_gib),
                t("optimize_data_size_32b_limitation", language),
            )
        elif size_b >= 14 and vram_gib < 16:
            add(
                66,
                t("optimize_data_size_14b_obs", language),
                t("optimize_data_size_14b_impact", language),
                t("optimize_data_size_14b_action", language),
                "inferdoctor model fit --size {0} --quant {1} --vram {2:g}".format(model_size or "14b", quant or "q4", vram_gib),
                t("optimize_data_size_14b_limitation", language),
            )
    if containerized or docker:
        add(
            70,
            t("optimize_data_container_obs", language),
            t("optimize_data_container_impact", language),
            t("optimize_data_container_action", language),
            "inferdoctor check docker",
            t("optimize_data_container_limitation", language),
        )
    if runtime_label == "ollama":
        add(
            80,
            t("optimize_data_ollama_obs", language),
            t("optimize_data_ollama_impact", language),
            t("optimize_data_ollama_action", language),
            "inferdoctor check ollama",
            t("optimize_data_ollama_limitation", language),
        )
    elif runtime_label == "vllm":
        add(
            80,
            t("optimize_data_vllm_obs", language),
            t("optimize_data_vllm_impact", language),
            t("optimize_data_vllm_action", language),
            "inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
            t("optimize_data_vllm_limitation", language),
        )
    elif runtime_label == "sglang":
        add(
            80,
            t("optimize_data_sglang_obs", language),
            t("optimize_data_sglang_impact", language),
            t("optimize_data_sglang_action", language),
            "inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1",
            t("optimize_data_sglang_limitation", language),
        )
    elif runtime_label == "openai-compatible":
        add(
            90,
            t("optimize_data_generic_endpoint_obs", language),
            t("optimize_data_generic_endpoint_impact", language),
            t("optimize_data_generic_endpoint_action", language),
            "inferdoctor perf endpoint --endpoint http://127.0.0.1:8000/v1 --model local-model",
            t("optimize_data_generic_endpoint_limitation", language),
        )

    if not bottlenecks:
        bottlenecks.append(t("optimize_data_no_bottleneck", language))
    quick_wins = [item for _, item in sorted(recommendations, key=lambda pair: pair[0])[:5]]
    if not quick_wins:
        quick_wins.append(
            _labeled_block(
                language,
                t("optimize_data_fallback_obs", language),
                t("optimize_data_fallback_impact", language),
                t("optimize_data_fallback_action", language),
                "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
                t("optimize_data_fallback_limitation", language),
            )
        )

    next_commands = [
        "inferdoctor perf endpoint --endpoint http://127.0.0.1:8000/v1 --model local-model",
        "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
        "inferdoctor model fit --size {0} --quant {1} --vram {2}".format(model_size or "14b", quant or "q4", _fmt(vram_gib) if vram_gib is not None else "24"),
    ]
    caveats = [
        t("optimize_data_caveat_heuristic", language),
        t("optimize_data_caveat_supplied_facts", language),
        t("optimize_data_caveat_cannot_see", language),
    ]
    return OptimizationReport("Endpoint UX Optimization Advice", situation, bottlenecks, quick_wins, next_commands, caveats)


def advise_rag(
    docs: Optional[int] = None,
    chunks: Optional[int] = None,
    top_k: Optional[int] = None,
    rerank: bool = False,
    retrieval_ms: Optional[float] = None,
    rerank_ms: Optional[float] = None,
    embedding_ms: Optional[float] = None,
    filter_ms: Optional[float] = None,
    doc_load_ms: Optional[float] = None,
    context_build_ms: Optional[float] = None,
    generation_ms: Optional[float] = None,
    ttft: Optional[float] = None,
    streaming: bool = False,
    model_size: Optional[str] = None,
    vram_gib: Optional[float] = None,
    language: str = "en",
) -> OptimizationReport:
    # The default stays pinned to "en" (not "auto"), matching
    # advise_endpoint: unwired callers keep byte-identical English output
    # in every locale, and the CLI dispatch passes its resolved language
    # explicitly. Advisor-authored text localizes, and so do the situation
    # field labels and the quick-win block labels (Observation:/Impact:/
    # Action:/Next:/Limitation:) — the labels are presentation-only and
    # are never parsed back (hub Issue #42 ruling, question 3). Commands
    # and supplied values stay literal.
    not_provided = t("optimize_data_not_provided", language)
    situation = [
        t(
            "optimize_rag_data_label_documents",
            language,
            value=docs if docs is not None else not_provided,
        ),
        t(
            "optimize_rag_data_label_chunks",
            language,
            value=chunks if chunks is not None else not_provided,
        ),
        t(
            "optimize_rag_data_label_top_k",
            language,
            value=top_k if top_k is not None else not_provided,
        ),
        t(
            "optimize_rag_data_label_rerank",
            language,
            value=t("optimize_rag_data_enabled", language)
            if rerank
            else t("optimize_rag_data_not_provided_disabled", language),
        ),
        t(
            "optimize_rag_data_label_retrieval_latency",
            language,
            value=_fmt_rag(retrieval_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_rerank_latency",
            language,
            value=_fmt_rag(rerank_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_embedding_latency",
            language,
            value=_fmt_rag(embedding_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_filter_latency",
            language,
            value=_fmt_rag(filter_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_doc_load_latency",
            language,
            value=_fmt_rag(doc_load_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_context_assembly_latency",
            language,
            value=_fmt_rag(context_build_ms, "ms", language),
        ),
        t(
            "optimize_rag_data_label_generation_latency",
            language,
            value=_fmt_rag(generation_ms, "ms", language),
        ),
        t("optimize_data_label_observed_ttft", language, value=_fmt_rag(ttft, "s", language)),
        t(
            "optimize_data_label_streaming",
            language,
            value=t("optimize_rag_data_enabled", language)
            if streaming
            else t("optimize_data_streaming_not_provided", language),
        ),
        t("optimize_data_label_model_size", language, value=model_size or not_provided),
        t("optimize_data_label_vram", language, value=_fmt_rag(vram_gib, " GiB", language)),
    ]
    bottlenecks: List[str] = []
    quick_wins: List[str] = []

    stages = {
        t("optimize_rag_data_stage_embedding", language): embedding_ms,
        t("optimize_rag_data_stage_retrieval", language): retrieval_ms,
        t("optimize_rag_data_stage_filter", language): filter_ms,
        t("optimize_rag_data_stage_rerank", language): rerank_ms,
        t("optimize_rag_data_stage_doc_load", language): doc_load_ms,
        t("optimize_rag_data_stage_context", language): context_build_ms,
        t("optimize_rag_data_stage_ttft", language): (ttft * 1000 if ttft is not None else None),
        t("optimize_rag_data_stage_generation", language): generation_ms,
    }
    provided_stages = {name: value for name, value in stages.items() if value is not None}
    if provided_stages:
        total_ms = sum(provided_stages.values())
        if total_ms > 0:
            breakdown = ", ".join(
                "{0} {1:.0f}%".format(name, value * 100 / total_ms)
                for name, value in sorted(provided_stages.items(), key=lambda item: item[1], reverse=True)
            )
            situation.append(t("optimize_rag_data_label_latency_budget", language, value=breakdown))
            largest_name, largest_value = max(provided_stages.items(), key=lambda item: item[1])
            bottlenecks.append(
                t(
                    "optimize_rag_data_largest_bottleneck",
                    language,
                    stage=largest_name,
                    ms="{0:g}".format(largest_value),
                )
            )
            quick_wins.append(_labeled_block(language, t("optimize_rag_data_largest_obs", language, stage=largest_name), t("optimize_rag_data_largest_impact", language), t("optimize_rag_data_largest_action", language), "inferdoctor optimize rag --retrieval-ms {0:g} --ttft {1}".format(retrieval_ms or 0, _fmt(ttft) if ttft is not None else "2.5"), t("optimize_rag_data_largest_limitation", language)))

    if not streaming:
        bottlenecks.append(t("optimize_rag_data_streaming_impact", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_streaming_obs", language), t("optimize_rag_data_streaming_impact", language), t("optimize_rag_data_streaming_action", language), "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model", t("optimize_rag_data_streaming_limitation", language)))
    if retrieval_ms is not None and retrieval_ms > 500:
        bottlenecks.append(t("optimize_rag_data_retrieval_bottleneck", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_retrieval_obs", language), t("optimize_rag_data_retrieval_impact", language), t("optimize_rag_data_retrieval_action", language), "inferdoctor optimize rag --retrieval-ms {0:g} --streaming".format(retrieval_ms), t("optimize_rag_data_retrieval_limitation", language)))
    if rerank or (rerank_ms is not None and rerank_ms > 0):
        if rerank_ms is not None and rerank_ms > 800:
            bottlenecks.append(t("optimize_rag_data_rerank_bottleneck", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_rerank_obs", language), t("optimize_rag_data_rerank_impact", language), t("optimize_rag_data_rerank_action", language), "inferdoctor optimize rag --rerank-ms {0}".format(_fmt(rerank_ms, "ms")), t("optimize_rag_data_rerank_limitation", language)))
    if top_k is not None and top_k > 6:
        bottlenecks.append(t("optimize_rag_data_top_k_bottleneck", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_top_k_obs", language), t("optimize_rag_data_top_k_impact", language), t("optimize_rag_data_top_k_action", language), "inferdoctor optimize rag --top-k 4 --streaming", t("optimize_rag_data_top_k_limitation", language)))
    if chunks is not None and chunks > 3000:
        bottlenecks.append(t("optimize_rag_data_chunks_bottleneck", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_chunks_obs", language), t("optimize_rag_data_chunks_impact", language), t("optimize_rag_data_chunks_action", language), "inferdoctor optimize rag --chunks {0} --top-k {1}".format(chunks, top_k or 4), t("optimize_rag_data_chunks_limitation", language)))
    if ttft is not None and ttft > 2.0:
        bottlenecks.append(t("optimize_rag_data_ttft_bottleneck", language))
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_ttft_obs", language), t("optimize_rag_data_ttft_impact", language), t("optimize_rag_data_ttft_action", language), "inferdoctor optimize endpoint --streaming --ttft {0:g}".format(ttft), t("optimize_rag_data_ttft_limitation", language)))
    if model_size and vram_gib:
        size_b = _model_size_number(model_size)
        if size_b and size_b >= 14 and vram_gib < 16:
            bottlenecks.append(t("optimize_rag_data_model_bottleneck", language))
            quick_wins.append(_labeled_block(language, t("optimize_rag_data_model_obs", language), t("optimize_rag_data_model_impact", language), t("optimize_rag_data_model_action", language), "inferdoctor model fit --size {0} --quant q4 --vram {1:g}".format(model_size, vram_gib), t("optimize_rag_data_model_limitation", language)))

    if not bottlenecks:
        bottlenecks.append(t("optimize_rag_data_no_bottleneck", language))
    if not quick_wins:
        quick_wins.append(_labeled_block(language, t("optimize_rag_data_fallback_obs", language), t("optimize_rag_data_fallback_impact", language), t("optimize_rag_data_fallback_action", language), "inferdoctor optimize rag --retrieval-ms 700 --ttft 2.5 --streaming", t("optimize_rag_data_fallback_limitation", language)))

    next_commands = [
        "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
        "inferdoctor optimize endpoint --streaming --ttft {0}".format(_fmt(ttft) if ttft is not None else "2.5"),
        "inferdoctor template create local-doc-qa --output ./local-doc-qa-demo",
    ]
    caveats = [
        t("optimize_rag_data_caveat_no_execution", language),
        t("optimize_rag_data_caveat_depends", language),
    ]
    return OptimizationReport("RAG UX Optimization Advice", situation, bottlenecks, quick_wins, next_commands, caveats)


def render_optimization_report(report: OptimizationReport, language: str = "en") -> str:
    # This renderer is shared by the endpoint and RAG reports. The default
    # stays "en" (not "auto") so direct callers render byte-identical output
    # in every locale; both CLI dispatches pass the resolved language
    # explicitly. Only the frame is localized here; advisor-generated text
    # carries whatever language the report was generated with (both
    # advise_endpoint and advise_rag accept a language).
    # Deferred import: experience imports OptimizationReport from this
    # module, so the render-time localizer cannot be imported at module
    # level.
    from inferdoctor.core.experience import localize_profile_text

    title = report.title
    if title == "Endpoint UX Optimization Advice":
        title = t("optimize_endpoint_title", language)
    if title == "RAG UX Optimization Advice":
        title = t("optimize_rag_title", language)
    lines = [title, "=" * 57, t("optimize_report_situation", language)]
    lines.extend("- {0}".format(localize_profile_text(item, language)) for item in report.situation)
    lines.extend(["", t("optimize_report_bottlenecks", language)])
    lines.extend("- {0}".format(item) for item in report.bottlenecks)
    lines.extend(["", t("optimize_report_quick_wins", language)])
    for index, item in enumerate(report.quick_wins, start=1):
        parts = localize_profile_text(item, language).splitlines()
        if not parts:
            continue
        lines.append("{0}. {1}".format(index, parts[0]))
        lines.extend("   {0}".format(part) for part in parts[1:])
    lines.extend(["", t("optimize_report_next_commands", language)])
    lines.extend("- {0}".format(item) for item in report.next_commands)
    lines.extend(["", t("optimize_report_caveats", language)])
    lines.extend("- {0}".format(localize_profile_text(item, language)) for item in report.caveats)
    return "\n".join(lines)
