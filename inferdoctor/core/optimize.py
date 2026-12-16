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
    # itself is shared with advise_rag and stays untouched.
    if value is None:
        return t("optimize_data_not_provided", language)
    return _fmt(value, unit)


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
    # explicitly. Only advisor-authored text is localized; the situation
    # field labels and the quick-win block labels (Observation:/Impact:/
    # Action:/Next:/Limitation:) stay as English structural prefixes, and
    # commands, runtime names, and supplied values stay literal.
    runtime_label = runtime or "openai-compatible"
    size_b = _model_size_number(model_size)
    situation = [
        "Runtime: {0}".format(runtime_label),
        "VRAM: {0}".format(_fmt_endpoint(vram_gib, " GiB", language)),
        "Model size: {0}".format(model_size or t("optimize_data_not_provided", language)),
        "Quantization: {0}".format(quant or t("optimize_data_not_provided", language)),
        "Streaming: {0}".format(
            t("optimize_data_streaming_enabled", language)
            if streaming
            else t("optimize_data_streaming_not_provided", language)
        ),
        "Observed TTFT: {0}".format(_fmt_endpoint(ttft, "s", language)),
        "Observed TPS: {0}".format(_fmt_endpoint(tps, " tok/s", language)),
        "Observed total latency: {0}".format(_fmt_endpoint(latency, "s", language)),
        "Context tokens: {0}".format(
            context_tokens if context_tokens is not None else t("optimize_data_not_provided", language)
        ),
        "TTFT variance: {0}".format(_fmt_endpoint(ttft_variance, "x", language)),
        "Containerized: {0}".format(
            t("optimize_data_yes", language) if containerized else t("optimize_data_not_provided_or_no", language)
        ),
        "Docker involved: {0}".format(
            t("optimize_data_yes", language) if docker else t("optimize_data_not_provided_or_no", language)
        ),
        "Cold start observed: {0}".format(
            t("optimize_data_yes", language) if cold_start else t("optimize_data_not_provided_or_no", language)
        ),
        "CPU fallback suspected: {0}".format(
            t("optimize_data_yes", language)
            if cpu_fallback_suspected
            else t("optimize_data_not_provided_or_no", language)
        ),
    ]
    bottlenecks: List[str] = []
    recommendations: List[tuple[int, str]] = []

    def add(priority: int, observation: str, impact: str, action: str, next_command: str, limitation: str) -> None:
        bottlenecks.append(observation)
        recommendations.append(
            (
                priority,
                "Observation: {0}\nImpact: {1}\nAction: {2}\nNext: {3}\nLimitation: {4}".format(
                    observation,
                    impact,
                    action,
                    next_command,
                    limitation,
                ),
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
            "Observation: {0}\n"
            "Impact: {1}\n"
            "Action: {2}\n"
            "Next: inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\n"
            "Limitation: {3}".format(
                t("optimize_data_fallback_obs", language),
                t("optimize_data_fallback_impact", language),
                t("optimize_data_fallback_action", language),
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
) -> OptimizationReport:
    situation = [
        "Documents: {0}".format(docs if docs is not None else "not provided"),
        "Chunks: {0}".format(chunks if chunks is not None else "not provided"),
        "top_k: {0}".format(top_k if top_k is not None else "not provided"),
        "Rerank: {0}".format("enabled" if rerank else "not provided / disabled"),
        "Retrieval latency: {0}".format(_fmt(retrieval_ms, "ms")),
        "Rerank latency: {0}".format(_fmt(rerank_ms, "ms")),
        "Embedding/query encoding latency: {0}".format(_fmt(embedding_ms, "ms")),
        "Metadata filtering latency: {0}".format(_fmt(filter_ms, "ms")),
        "Document loading latency: {0}".format(_fmt(doc_load_ms, "ms")),
        "Context assembly latency: {0}".format(_fmt(context_build_ms, "ms")),
        "Generation completion latency: {0}".format(_fmt(generation_ms, "ms")),
        "Observed TTFT: {0}".format(_fmt(ttft, "s")),
        "Streaming: {0}".format("enabled" if streaming else "not provided / possibly disabled"),
        "Model size: {0}".format(model_size or "not provided"),
        "VRAM: {0}".format(_fmt(vram_gib, " GiB")),
    ]
    bottlenecks: List[str] = []
    quick_wins: List[str] = []

    stages = {
        "query preprocessing / embedding": embedding_ms,
        "vector retrieval": retrieval_ms,
        "metadata filtering": filter_ms,
        "rerank": rerank_ms,
        "document loading": doc_load_ms,
        "context assembly": context_build_ms,
        "LLM TTFT": (ttft * 1000 if ttft is not None else None),
        "streamed generation / completion": generation_ms,
    }
    provided_stages = {name: value for name, value in stages.items() if value is not None}
    if provided_stages:
        total_ms = sum(provided_stages.values())
        if total_ms > 0:
            breakdown = ", ".join(
                "{0} {1:.0f}%".format(name, value * 100 / total_ms)
                for name, value in sorted(provided_stages.items(), key=lambda item: item[1], reverse=True)
            )
            situation.append("Latency budget (user-provided): {0}".format(breakdown))
            largest_name, largest_value = max(provided_stages.items(), key=lambda item: item[1])
            bottlenecks.append("{0} is the largest supplied stage at {1:g}ms.".format(largest_name, largest_value))
            quick_wins.append("Observation: {0} dominates the user-provided latency budget.\nImpact: Users feel this delay before or during answer generation.\nAction: Add stage-level progress messages and optimize this stage first.\nNext: inferdoctor optimize rag --retrieval-ms {1:g} --ttft {2}\nLimitation: These percentages use only values supplied by the user; InferDoctor did not profile the pipeline.".format(largest_name, retrieval_ms or 0, _fmt(ttft) if ttft is not None else "2.5"))

    if not streaming:
        bottlenecks.append("Users may see a blank wait during retrieval and generation.")
        quick_wins.append("Observation: Streaming/progress is not confirmed.\nImpact: Users may see a blank wait during retrieval and generation.\nAction: Enable SSE/streaming and show retrieval progress before generation starts.\nNext: inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model\nLimitation: This command does not verify your frontend progress UI.")
    if retrieval_ms is not None and retrieval_ms > 500:
        bottlenecks.append("Retrieval latency is noticeable before generation begins.")
        quick_wins.append("Observation: Retrieval latency is noticeable.\nImpact: Users wait before the model can start generating.\nAction: Cache embeddings, pre-load the index, and show a searching-documents progress event.\nNext: inferdoctor optimize rag --retrieval-ms {0:g} --streaming\nLimitation: InferDoctor does not inspect your vector database or index.".format(retrieval_ms))
    if rerank or (rerank_ms is not None and rerank_ms > 0):
        if rerank_ms is not None and rerank_ms > 800:
            bottlenecks.append("Reranking is adding significant pre-generation delay.")
        quick_wins.append("Observation: Reranking is in the request path.\nImpact: Rerank latency delays the first generated token.\nAction: Rerank fewer candidates, make rerank optional, or skip rerank for demos that do not need it.\nNext: inferdoctor optimize rag --rerank-ms {0}\nLimitation: Disabling rerank may reduce answer quality for hard queries.".format(_fmt(rerank_ms, "ms")))
    if top_k is not None and top_k > 6:
        bottlenecks.append("top_k is high; too many chunks can inflate prompt size and hurt TTFT.")
        quick_wins.append("Observation: top_k is high.\nImpact: Too many chunks inflate prompt size, citations, and TTFT.\nAction: Start with top_k=4 or top_k=5, then increase only if answer quality needs it.\nNext: inferdoctor optimize rag --top-k 4 --streaming\nLimitation: Some corpora need higher recall; validate answer quality.")
    if chunks is not None and chunks > 3000:
        bottlenecks.append("Large chunk counts can slow retrieval if the index is not optimized or cached.")
        quick_wins.append("Observation: Chunk count is large.\nImpact: Retrieval and duplicate/noisy chunks can slow context construction.\nAction: Check chunk size, deduplicate chunks, cache the index, and avoid too many citations.\nNext: inferdoctor optimize rag --chunks {0} --top-k {1}\nLimitation: Chunk count alone does not prove retrieval is slow.".format(chunks, top_k or 4))
    if ttft is not None and ttft > 2.0:
        bottlenecks.append("Generation TTFT is high after retrieval.")
        quick_wins.append("Observation: LLM TTFT is high after retrieval.\nImpact: Users may wait silently after documents are found.\nAction: Reduce context budget and prompt size, warm up the endpoint, and stream generation.\nNext: inferdoctor optimize endpoint --streaming --ttft {0:g}\nLimitation: TTFT depends on runtime cache state, model size, and prompt length.".format(ttft))
    if model_size and vram_gib:
        size_b = _model_size_number(model_size)
        if size_b and size_b >= 14 and vram_gib < 16:
            bottlenecks.append("The generation model may be large for the available VRAM.")
            quick_wins.append("Observation: The generation model may be large for available VRAM.\nImpact: RAG adds context pressure on top of model memory needs.\nAction: Use a smaller or more aggressively quantized model for interactive RAG demos.\nNext: inferdoctor model fit --size {0} --quant q4 --vram {1:g}\nLimitation: This is a heuristic, not a benchmark.".format(model_size, vram_gib))

    if not bottlenecks:
        bottlenecks.append("No obvious RAG bottleneck from supplied metrics; measure retrieval and generation separately.")
    if not quick_wins:
        quick_wins.append("Observation: Stage metrics are missing.\nImpact: It is hard to know whether retrieval, rerank, context assembly, or generation is slow.\nAction: Add timestamps around retrieval, rerank, prompt assembly, TTFT, and total answer latency.\nNext: inferdoctor optimize rag --retrieval-ms 700 --ttft 2.5 --streaming\nLimitation: InferDoctor only uses the values you provide.")

    next_commands = [
        "inferdoctor perf streaming --endpoint http://127.0.0.1:8000/v1 --model local-model",
        "inferdoctor optimize endpoint --streaming --ttft {0}".format(_fmt(ttft) if ttft is not None else "2.5"),
        "inferdoctor template create local-doc-qa --output ./local-doc-qa-demo",
    ]
    caveats = [
        "This command does not run retrieval, embeddings, rerankers, or model inference.",
        "RAG UX depends on corpus shape, chunking, index type, reranker, prompt budget, model runtime, and UI progress events.",
    ]
    return OptimizationReport("RAG UX Optimization Advice", situation, bottlenecks, quick_wins, next_commands, caveats)


def render_optimization_report(report: OptimizationReport, language: str = "en") -> str:
    # This renderer is shared by the endpoint and RAG reports. The default
    # stays "en" (not "auto") so direct callers render byte-identical output
    # in every locale; both CLI dispatches pass the resolved language
    # explicitly. Only the frame is localized here; advisor-generated text
    # carries whatever language the report was generated with (advise_endpoint
    # accepts a language, advise_rag still generates English only).
    title = report.title
    if title == "Endpoint UX Optimization Advice":
        title = t("optimize_endpoint_title", language)
    if title == "RAG UX Optimization Advice":
        title = t("optimize_rag_title", language)
    lines = [title, "=" * 57, t("optimize_report_situation", language)]
    lines.extend("- {0}".format(item) for item in report.situation)
    lines.extend(["", t("optimize_report_bottlenecks", language)])
    lines.extend("- {0}".format(item) for item in report.bottlenecks)
    lines.extend(["", t("optimize_report_quick_wins", language)])
    for index, item in enumerate(report.quick_wins, start=1):
        parts = item.splitlines()
        if not parts:
            continue
        lines.append("{0}. {1}".format(index, parts[0]))
        lines.extend("   {0}".format(part) for part in parts[1:])
    lines.extend(["", t("optimize_report_next_commands", language)])
    lines.extend("- {0}".format(item) for item in report.next_commands)
    lines.extend(["", t("optimize_report_caveats", language)])
    lines.extend("- {0}".format(item) for item in report.caveats)
    return "\n".join(lines)
