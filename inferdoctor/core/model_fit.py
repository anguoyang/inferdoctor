from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from inferdoctor.core.capacity import detect_hardware, estimate_model_memory_gib, parse_model_size_b
from inferdoctor.i18n import t


@dataclass(frozen=True)
class ModelFitResult:
    size_b: float
    quant: str
    runtime: Optional[str]
    vram_gib: Optional[float]
    estimated_memory_gib: float
    fit: str
    reason: str
    easiest_path: str
    performance_path: str
    caveat: str
    unknowns: str
    use_cases: List[str]


def _reason(fit: str, vram_gib: Optional[float], estimated: float, language: str) -> str:
    if vram_gib is None:
        return t("model_fit_data_reason_no_vram", language)
    if fit == "LIKELY OK":
        return t("model_fit_data_reason_headroom", language)
    if fit == "MAYBE":
        return t("model_fit_data_reason_close", language)
    return t("model_fit_data_reason_exceeds", language, estimated=estimated)


def _use_cases(size_b: float, fit: str, vram_gib: Optional[float], language: str) -> list[str]:
    if fit == "UNLIKELY":
        return [
            t("model_fit_data_use_case_unlikely_1", language),
            t("model_fit_data_use_case_unlikely_2", language),
        ]
    if size_b <= 8:
        return [
            t("model_fit_data_use_case_small_1", language),
            t("model_fit_data_use_case_small_2", language),
        ]
    if size_b <= 14:
        return [
            t("model_fit_data_use_case_mid_1", language),
            t("model_fit_data_use_case_mid_2", language),
        ]
    return [
        t("model_fit_data_use_case_large_1", language),
        t("model_fit_data_use_case_large_2", language),
    ]


def estimate_model_fit(
    size: object,
    quant: str = "q4",
    runtime: Optional[str] = None,
    vram_gib: Optional[float] = None,
    language: str = "en",
) -> ModelFitResult:
    # The default stays "en" (not "auto") so direct callers get byte-identical
    # results in every locale; the CLI dispatch passes the resolved language
    # explicitly. The fit verdict itself is a data value compared in code,
    # so it stays language-neutral in every language.
    size_b = parse_model_size_b(size)
    if size_b is None:
        size_b = 7.0
    resolved_vram = vram_gib
    if resolved_vram is None:
        resolved_vram = detect_hardware().vram_gib
    estimated = estimate_model_memory_gib(size_b, quant, runtime)
    if resolved_vram is None:
        fit = "MAYBE"
        caveat = t("model_fit_data_caveat_no_vram", language)
    elif resolved_vram >= estimated + 4:
        fit = "LIKELY OK"
        caveat = t("model_fit_data_caveat_headroom", language)
    elif resolved_vram >= estimated:
        fit = "MAYBE"
        caveat = t("model_fit_data_caveat_close", language)
    else:
        fit = "UNLIKELY"
        caveat = t("model_fit_data_caveat_exceeds", language)
    easiest_path = t("model_fit_data_easiest_path", language)
    performance_path = t("model_fit_data_performance_path", language)
    unknowns = t("model_fit_data_unknowns", language)
    return ModelFitResult(
        size_b=size_b,
        quant=quant,
        runtime=runtime,
        vram_gib=resolved_vram,
        estimated_memory_gib=estimated,
        fit=fit,
        reason=_reason(fit, resolved_vram, estimated, language),
        easiest_path=easiest_path,
        performance_path=performance_path,
        caveat=caveat,
        unknowns=unknowns,
        use_cases=_use_cases(size_b, fit, resolved_vram, language),
    )


def render_model_fit(result: ModelFitResult, language: str = "auto") -> str:
    vram = (
        t("model_fit_vram_unknown", language)
        if result.vram_gib is None
        else "{0:g} GiB".format(result.vram_gib)
    )
    runtime = result.runtime or t("model_fit_runtime_generic", language)
    lines = [
        t("model_fit_title", language),
        "=" * 57,
        t("model_fit_subtitle", language),
        "",
        t("model_fit_request", language),
        t("model_fit_model_size", language, size=result.size_b),
        t("model_fit_quantization", language, quant=result.quant.upper()),
        t("model_fit_runtime", language, runtime=runtime),
        t("model_fit_vram", language, vram=vram),
        "",
        t("model_fit_estimate", language),
        t(
            "model_fit_estimated_memory",
            language,
            memory=result.estimated_memory_gib,
        ),
        t("model_fit_fit", language, fit=result.fit),
        t("model_fit_why", language, reason=result.reason),
        "",
        t("model_fit_runtime_guidance", language),
        t("model_fit_easiest_path", language, path=result.easiest_path),
        t("model_fit_performance_path", language, path=result.performance_path),
        "",
        t("model_fit_use_cases", language),
    ]
    lines.extend("  - {0}".format(item) for item in result.use_cases)
    lines.extend([
        "",
        t("model_fit_memory_caveats", language),
        "  {0}".format(result.caveat),
        "",
        t("model_fit_unknowns", language),
        "  {0}".format(result.unknowns),
        "",
        t("model_fit_next_commands", language),
        "  inferdoctor capacity --model-size {0:g}b --quant {1}{2}".format(
            result.size_b,
            result.quant,
            " --runtime " + result.runtime if result.runtime else "",
        ),
        "  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
        "  inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1",
    ])
    return "\n".join(lines)
