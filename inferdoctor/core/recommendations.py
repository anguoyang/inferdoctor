from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from inferdoctor.core.capacity import detect_hardware
from inferdoctor.core.setup import GOALS, PREFERENCES, recommend_setup
from inferdoctor.i18n import t


@dataclass(frozen=True)
class StackRecommendation:
    goal: str
    preference: str
    hardware: str
    vram_gib: Optional[float]
    runtime: str
    model_size_class: str
    template: str
    fit_label: str
    why: str
    easiest_path: str
    performance_path: str
    caveats: str
    unknowns: str
    use_case_guidance: List[str]


def _model_size_for(vram_gib: Optional[float], preference: str) -> str:
    if vram_gib is None:
        return "Small quantized model first; use inferdoctor capacity for a better estimate"
    if vram_gib >= 48:
        return "14B or 32B quantized; larger FP16 serving depends on runtime settings"
    if vram_gib >= 24:
        return "7B or 14B quantized"
    if vram_gib >= 12:
        return "7B/8B quantized"
    if preference == "cpu":
        return "small CPU-friendly quantized model"
    return "small quantized model with conservative context"


def _fit_label(vram_gib: Optional[float], preference: str) -> str:
    if vram_gib is None:
        return "MAYBE - hardware memory was not detected or provided"
    if vram_gib >= 24:
        return "LIKELY OK for a practical local demo"
    if vram_gib >= 8:
        return "MAYBE - use smaller quantized models and conservative context"
    if preference == "cpu":
        return "LIKELY OK for CPU-only experiments, but slower"
    return "LIMITED - start with the smallest local model path"


def _runtime_for(goal: str, preference: str, vram_gib: Optional[float]) -> str:
    if preference == "easiest" or preference == "cpu":
        return "Ollama"
    if goal == "local-api":
        if vram_gib is not None and vram_gib >= 16:
            return "vLLM or SGLang"
        return "LM Studio or llama.cpp server first; vLLM/SGLang after GPU headroom is confirmed"
    if vram_gib is not None and vram_gib >= 24:
        return "Ollama for easiest setup, vLLM for higher throughput"
    if vram_gib is not None and vram_gib >= 12:
        return "Ollama first; consider vLLM only with careful memory settings"
    return "Ollama or llama.cpp-style CPU fallback"


def _paths_for(goal: str, template: str, vram_gib: Optional[float]) -> tuple[str, str]:
    if template in {"customer-service", "restaurant-ordering", "local-doc-qa"}:
        easiest = "Use Ollama or LM Studio with an OpenAI-compatible endpoint, then create the {0} template.".format(template)
    else:
        easiest = "Use Ollama or LM Studio first, then inspect the {0} template guidance.".format(template)
    if vram_gib is not None and vram_gib >= 16:
        performance = "Use vLLM or SGLang after confirming the endpoint with inferdoctor check."
    else:
        performance = "Postpone vLLM/SGLang until GPU VRAM and driver readiness are confirmed."
    return easiest, performance


def _use_case_guidance(goal: str, template: str, vram_gib: Optional[float], preference: str) -> list[str]:
    if vram_gib is None:
        memory_note = "MAYBE suitable until VRAM/RAM is provided; start with CPU-only experimentation or a small local chat."
    elif vram_gib >= 24:
        memory_note = "LIKELY suitable for personal chatbot, customer service chatbot, document Q&A, restaurant ordering assistant, and a local OpenAI-compatible API."
    elif vram_gib >= 12:
        memory_note = "LIKELY suitable for personal chatbot and small template demos; MAYBE suitable for document Q&A with conservative model/context settings."
    elif preference == "cpu":
        memory_note = "LIKELY suitable for CPU-only experimentation and template smoke tests; not recommended for GPU optimized serving."
    else:
        memory_note = "MAYBE suitable for CPU-only experimentation; not recommended for larger local serving without more memory."

    if goal == "document-qa":
        goal_note = "Template suggestion: local-doc-qa first; upgrade to Dify or a vector database after the endpoint is healthy."
    elif goal == "restaurant-ordering":
        goal_note = "Template suggestion: restaurant-ordering for a concrete demo with menu and policy data."
    elif goal == "local-api":
        goal_note = "Runtime suggestion: validate an OpenAI-compatible endpoint before building app logic."
    else:
        goal_note = "Template suggestion: {0} with validate and smoke-test before calling a live endpoint.".format(template)
    return [memory_note, goal_note]


def recommend_stack(
    goal: Optional[str] = None,
    preference: Optional[str] = None,
    hardware: str = "auto",
    vram_gib: Optional[float] = None,
) -> StackRecommendation:
    setup = recommend_setup(goal, preference)
    resolved_vram = vram_gib
    hardware_label = "provided VRAM override" if vram_gib is not None and hardware == "auto" else hardware
    if resolved_vram is None and hardware == "auto":
        detected = detect_hardware()
        resolved_vram = detected.vram_gib
        hardware_label = detected.gpu_name or detected.architecture or "auto"
    runtime = _runtime_for(setup.goal, setup.preference, resolved_vram)
    model_size = _model_size_for(resolved_vram, setup.preference)
    easiest_path, performance_path = _paths_for(setup.goal, setup.template, resolved_vram)
    why = (
        "The recommendation balances your goal, preference, and available VRAM."
        if resolved_vram is not None
        else "No reliable VRAM figure was provided, so the recommendation starts conservatively."
    )
    caveats = "Model size, context length, quantization, concurrent users, and runtime flags can change memory use."
    unknowns = "InferDoctor does not know which exact model, context length, prompt load, or server flags you will use yet."
    return StackRecommendation(
        goal=setup.goal,
        preference=setup.preference,
        hardware=hardware_label,
        vram_gib=resolved_vram,
        runtime=runtime,
        model_size_class=model_size,
        template=setup.template,
        fit_label=_fit_label(resolved_vram, setup.preference),
        why=why,
        easiest_path=easiest_path,
        performance_path=performance_path,
        caveats=caveats,
        unknowns=unknowns,
        use_case_guidance=_use_case_guidance(setup.goal, setup.template, resolved_vram, setup.preference),
    )


def _fmt_number(value: float) -> str:
    return "{0:g}".format(value)


def render_recommendation(recommendation: StackRecommendation, language: str = "auto") -> str:
    vram = t("recommend_vram_unknown", language) if recommendation.vram_gib is None else "{0:g} GiB".format(recommendation.vram_gib)
    lines = [
        t("recommend_title", language),
        "=" * 57,
        t("recommend_goal", language, goal=recommendation.goal),
        t("recommend_preference", language, preference=recommendation.preference),
        t("recommend_hardware", language, hardware=recommendation.hardware),
        t("recommend_vram", language, vram=vram),
        t("recommend_practical_fit", language, fit=recommendation.fit_label),
        "",
        t("recommend_recommendation", language),
        t("recommend_runtime", language, runtime=recommendation.runtime),
        t("recommend_model_size_class", language, model_size_class=recommendation.model_size_class),
        t("recommend_template", language, template=recommendation.template),
        t("recommend_why", language, why=recommendation.why),
        "",
        t("recommend_runtime_paths", language),
        t("recommend_easiest", language, path=recommendation.easiest_path),
        t("recommend_performance", language, path=recommendation.performance_path),
        "",
        t("recommend_use_case_fit", language),
    ]
    lines.extend("  - {0}".format(item) for item in recommendation.use_case_guidance)
    lines.extend([
        "",
        t("recommend_next_commands", language),
        "  inferdoctor",
        "  inferdoctor capacity --vram {0}".format(_fmt_number(recommendation.vram_gib)) if recommendation.vram_gib is not None else "  inferdoctor capacity",
        (
            "  inferdoctor template create {0} --output ./{0}-demo".format(recommendation.template)
            if recommendation.template in {"customer-service", "restaurant-ordering", "local-doc-qa"}
            else "  inferdoctor template show {0}".format(recommendation.template)
        ),
        (
            "  inferdoctor template validate ./{0}-demo".format(recommendation.template)
            if recommendation.template in {"customer-service", "restaurant-ordering", "local-doc-qa"}
            else "  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1"
        ),
        (
            "  inferdoctor template smoke-test ./{0}-demo".format(recommendation.template)
            if recommendation.template in {"customer-service", "restaurant-ordering", "local-doc-qa"}
            else "  inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1"
        ),
        "",
        t("recommend_memory_caveats", language),
        "  {0}".format(recommendation.caveats),
        "",
        t("recommend_unknowns", language),
        "  {0}".format(recommendation.unknowns),
    ])
    return "\n".join(lines)
