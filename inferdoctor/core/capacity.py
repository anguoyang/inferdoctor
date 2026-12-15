from __future__ import annotations

import platform
import re
from dataclasses import dataclass
from typing import List, Optional

from inferdoctor.checkers.nvidia import NvidiaChecker
from inferdoctor.core.config import Config
from inferdoctor.core.models import Status
from inferdoctor.i18n import t

GPU_VRAM_PROFILES = {
    "rtx 4090": 24.0,
    "rtx 3090": 24.0,
    "rtx 4080": 16.0,
    "rtx 4070 ti": 12.0,
    "rtx 4070": 12.0,
    "rtx 4060 ti": 16.0,
    "rtx 3060": 12.0,
    "a100 80gb": 80.0,
    "a100": 40.0,
    "h100": 80.0,
    "l40s": 48.0,
    "t4": 16.0,
}

QUANT_BYTES_PER_PARAM = {
    "q4": 0.65,
    "q8": 1.1,
}


@dataclass(frozen=True)
class CapacityHardware:
    architecture: str
    total_ram_gib: Optional[float]
    available_ram_gib: Optional[float]
    vram_gib: Optional[float]
    gpu_name: Optional[str] = None
    vram_source: str = "detected"


@dataclass(frozen=True)
class CapacityRequest:
    model_size_b: Optional[float] = None
    quant: str = "q4"
    runtime: Optional[str] = None


@dataclass(frozen=True)
class CapacityRow:
    workload: str
    readiness: str
    note: str


def _meminfo_value(field: str) -> Optional[float]:
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as meminfo:
            for line in meminfo:
                if line.startswith(field + ":"):
                    return int(line.split()[1]) * 1024 / (1024 ** 3)
    except (OSError, ValueError, IndexError):
        return None
    return None


def _detect_vram() -> tuple[Optional[float], Optional[str]]:
    result = NvidiaChecker().run(Config())
    if result.status != Status.PASS:
        return None, None
    gpus = result.raw_data.get("gpus") or []
    best_memory = None
    best_name = None
    for gpu in gpus:
        memory_mib = gpu.get("memory_total_mib")
        if memory_mib is None:
            continue
        if best_memory is None or memory_mib > best_memory:
            best_memory = memory_mib
            best_name = str(gpu.get("name") or "NVIDIA GPU")
    if best_memory is None:
        return None, best_name
    return best_memory / 1024, best_name


def infer_vram_from_gpu_name(gpu_name: Optional[str]) -> Optional[float]:
    if not gpu_name:
        return None
    normalized = gpu_name.lower().replace("nvidia", "").replace("geforce", "")
    normalized = re.sub(r"\s+", " ", normalized).strip()

    explicit = re.search(r"(\d+(?:\.\d+)?)\s*g(?:i?b)?", normalized)
    if explicit:
        return float(explicit.group(1))

    for key, vram in sorted(GPU_VRAM_PROFILES.items(), key=lambda item: -len(item[0])):
        if key in normalized:
            return vram
    return None


def parse_model_size_b(value: Optional[object]) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().lower()
    if text.endswith("b"):
        text = text[:-1]
    return float(text)


def detect_hardware(
    vram_gib: Optional[float] = None,
    gpu_name: Optional[str] = None,
) -> CapacityHardware:
    detected_vram = vram_gib
    detected_gpu = gpu_name
    source = "override" if vram_gib is not None else "detected"
    if detected_vram is None and gpu_name is not None:
        detected_vram = infer_vram_from_gpu_name(gpu_name)
        if detected_vram is not None:
            source = "gpu-profile"
    if detected_vram is None:
        detected_vram, detected_gpu = _detect_vram()
    elif detected_gpu is None:
        detected_gpu = "manual VRAM override"
    return CapacityHardware(
        architecture=platform.machine() or "unknown",
        total_ram_gib=_meminfo_value("MemTotal"),
        available_ram_gib=_meminfo_value("MemAvailable"),
        vram_gib=detected_vram,
        gpu_name=detected_gpu,
        vram_source=source,
    )


def _at_least(value: Optional[float], threshold: float) -> bool:
    return value is not None and value >= threshold


def _either(
    vram: Optional[float],
    ram: Optional[float],
    vram_min: float,
    ram_min: float,
) -> bool:
    return _at_least(vram, vram_min) or _at_least(ram, ram_min)


def estimate_model_memory_gib(
    model_size_b: float,
    quant: str = "q4",
    runtime: Optional[str] = None,
) -> float:
    bytes_per_param = QUANT_BYTES_PER_PARAM.get(quant, QUANT_BYTES_PER_PARAM["q4"])
    memory = model_size_b * bytes_per_param + 2.0
    if runtime == "vllm":
        memory += max(2.0, model_size_b * 0.12)
    elif runtime == "ollama":
        memory += 1.0
    return round(memory, 1)


def estimate_requested_model(
    hardware: CapacityHardware, request: CapacityRequest, language: str = "en"
) -> Optional[CapacityRow]:
    # The language default stays "en" (not "auto") so direct callers get
    # byte-identical rows in every locale; render_capacity and the CLI pass
    # the resolved language explicitly. Workload names and readiness
    # verdicts are data values and stay language-neutral in every language.
    if request.model_size_b is None and request.runtime is None:
        return None

    model_size = request.model_size_b or 7.0
    quant = request.quant or "q4"
    required = estimate_model_memory_gib(model_size, quant, request.runtime)
    memory = hardware.vram_gib if hardware.vram_gib is not None else hardware.total_ram_gib
    memory_label = "VRAM" if hardware.vram_gib is not None else "system RAM"

    if memory is None:
        readiness = "UNKNOWN"
        note = t("capacity_data_note_requested_no_memory", language)
    elif memory >= required + 4:
        readiness = "LIKELY OK"
        note = t(
            "capacity_data_note_requested_headroom",
            language,
            quant=quant.upper(),
            required=required,
            memory_label=memory_label,
        )
    elif memory >= required:
        readiness = "MAYBE"
        note = t(
            "capacity_data_note_requested_close",
            language,
            quant=quant.upper(),
            required=required,
        )
    else:
        readiness = "UNLIKELY"
        note = t(
            "capacity_data_note_requested_exceeds",
            language,
            quant=quant.upper(),
            required=required,
            memory_label=memory_label,
        )

    runtime = request.runtime or "generic"
    return CapacityRow(
        "Requested {0:g}B {1} on {2}".format(model_size, quant.upper(), runtime),
        readiness,
        note,
    )


def _use_case_readiness(
    vram: Optional[float], ram: Optional[float], language: str
) -> list[CapacityRow]:
    rows: list[CapacityRow] = []
    cpu_ok = _at_least(ram, 8)
    small_gpu = _at_least(vram, 8)
    mid_gpu = _at_least(vram, 12)
    strong_gpu = _at_least(vram, 24)
    rows.append(
        CapacityRow(
            "Use case: personal chatbot",
            "LIKELY OK" if small_gpu or _at_least(ram, 16) else "MAYBE",
            t("capacity_data_note_uc_personal_chatbot", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: customer service",
            "LIKELY OK" if small_gpu or _at_least(ram, 16) else "MAYBE",
            t("capacity_data_note_uc_customer_service", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: document Q&A",
            "LIKELY OK" if mid_gpu or _at_least(ram, 16) else "MAYBE",
            t("capacity_data_note_uc_document_qa", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: restaurant ordering",
            "LIKELY OK" if small_gpu or cpu_ok else "MAYBE",
            t("capacity_data_note_uc_restaurant_ordering", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: local API",
            "LIKELY OK" if strong_gpu else "MAYBE" if mid_gpu else "NOT RECOMMENDED",
            t("capacity_data_note_uc_local_api", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: small team RAG",
            "LIKELY OK" if strong_gpu else "MAYBE" if mid_gpu or _at_least(ram, 32) else "NOT RECOMMENDED",
            t("capacity_data_note_uc_small_team_rag", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: CPU-only experiments",
            "LIKELY OK" if cpu_ok else "MAYBE",
            t("capacity_data_note_uc_cpu_only", language),
        )
    )
    rows.append(
        CapacityRow(
            "Use case: GPU optimized serving",
            "LIKELY OK" if strong_gpu else "MAYBE" if mid_gpu else "NOT RECOMMENDED",
            t("capacity_data_note_uc_gpu_serving", language),
        )
    )
    return rows


def estimate_capacity(
    hardware: CapacityHardware,
    request: Optional[CapacityRequest] = None,
    language: str = "en",
) -> List[CapacityRow]:
    # See estimate_requested_model for the pinned "en" default rationale.
    ram = hardware.total_ram_gib
    vram = hardware.vram_gib
    rows: List[CapacityRow] = []
    if request is not None:
        requested = estimate_requested_model(hardware, request, language)
        if requested is not None:
            rows.append(requested)

    rows.extend(_use_case_readiness(vram, ram, language))

    rows.append(
        CapacityRow(
            "CPU-only local AI",
            "LIMITED" if not _at_least(ram, 16) else "POSSIBLE",
            t("capacity_data_note_cpu_only_row", language),
        )
    )

    small_ok = _either(vram, ram, 6, 12)
    rows.append(
        CapacityRow(
            "Small local chat models",
            "LIKELY OK" if small_ok else "MAYBE",
            t("capacity_data_note_small_chat", language),
        )
    )

    if _either(vram, ram, 8, 16):
        seven_b = "LIKELY OK"
    elif _either(vram, ram, 6, 12):
        seven_b = "MAYBE"
    else:
        seven_b = "UNLIKELY"
    rows.append(
        CapacityRow(
            "7B/8B quantized models",
            seven_b,
            t("capacity_data_note_7b", language),
        )
    )

    if _either(vram, ram, 16, 32):
        fourteen_b = "LIKELY OK"
    elif _either(vram, ram, 10, 20):
        fourteen_b = "MAYBE"
    else:
        fourteen_b = "UNLIKELY"
    rows.append(
        CapacityRow(
            "14B quantized models",
            fourteen_b,
            t("capacity_data_note_14b", language),
        )
    )

    if _either(vram, ram, 32, 64):
        thirty_two_b = "LIKELY OK"
    elif _either(vram, ram, 24, 48):
        thirty_two_b = "MAYBE"
    else:
        thirty_two_b = "UNLIKELY"
    rows.append(
        CapacityRow(
            "32B quantized models",
            thirty_two_b,
            t("capacity_data_note_32b", language),
        )
    )

    if _at_least(vram, 24):
        vllm = "LIKELY OK"
        vllm_note = t("capacity_data_note_vllm_headroom", language)
    elif _at_least(vram, 16):
        vllm = "MEMORY LIMITED"
        vllm_note = t("capacity_data_note_vllm_limited", language)
    else:
        vllm = "UNLIKELY"
        vllm_note = t("capacity_data_note_vllm_unlikely", language)
    rows.append(CapacityRow("vLLM FP16 serving", vllm, vllm_note))

    if _either(vram, ram, 8, 16):
        ollama = "LIKELY OK"
    elif _either(vram, ram, 4, 8):
        ollama = "MAYBE"
    else:
        ollama = "UNLIKELY"
    rows.append(
        CapacityRow(
            "Ollama quantized usage",
            ollama,
            t("capacity_data_note_ollama", language),
        )
    )
    return rows


def _fmt_gib(value: Optional[float], language: str = "auto") -> str:
    if value is None:
        return t("capacity_unknown", language)
    return "{0:.1f} GiB".format(value)


def render_capacity(
    vram_gib: Optional[float] = None,
    gpu_name: Optional[str] = None,
    model_size_b: Optional[object] = None,
    quant: str = "q4",
    runtime: Optional[str] = None,
    language: str = "auto",
) -> str:
    hardware = detect_hardware(vram_gib=vram_gib, gpu_name=gpu_name)
    request = CapacityRequest(
        model_size_b=parse_model_size_b(model_size_b),
        quant=quant,
        runtime=runtime,
    )
    rows = estimate_capacity(hardware, request, language)
    gpu_label = hardware.gpu_name or t("capacity_gpu_none", language)
    vram_label = _fmt_gib(hardware.vram_gib, language)
    if hardware.vram_source == "override":
        vram_label += t("capacity_vram_override_suffix", language)
    elif hardware.vram_source == "gpu-profile":
        vram_label += t("capacity_vram_gpu_profile_suffix", language)

    lines = [
        t("capacity_title", language),
        "=" * 57,
        t("capacity_heuristic_only", language),
        t("capacity_no_ranking", language),
        "",
        t("capacity_detected_hardware", language),
        t("capacity_cpu_architecture", language, architecture=hardware.architecture),
        t(
            "capacity_system_ram",
            language,
            total=_fmt_gib(hardware.total_ram_gib, language),
            available=_fmt_gib(hardware.available_ram_gib, language),
        ),
        t("capacity_nvidia_vram", language, vram=vram_label),
        t("capacity_gpu", language, gpu=gpu_label),
    ]
    if request.model_size_b is not None or request.runtime is not None:
        lines.extend(
            [
                "",
                t("capacity_requested_estimate", language),
                t(
                    "capacity_model_size",
                    language,
                    size=(
                        "{0:g}B".format(request.model_size_b)
                        if request.model_size_b is not None
                        else t("capacity_model_size_unspecified", language)
                    ),
                ),
                t("capacity_quantization", language, quant=request.quant.upper()),
                t(
                    "capacity_runtime",
                    language,
                    runtime=request.runtime or t("capacity_runtime_generic", language),
                ),
            ]
        )
    lines.extend(
        [
            "",
            t("capacity_workload_readiness", language),
            t("capacity_table_header", language),
            "--------------------------------  --------------  ----------------------------------------",
        ]
    )
    for row in rows:
        lines.append(
            "{0:<32}  {1:<14}  {2}".format(
                row.workload[:32], row.readiness, row.note
            )
        )
    lines.extend([
        "",
        t("capacity_footer_heuristics", language),
        t("capacity_footer_check", language),
    ])
    return "\n".join(lines)
