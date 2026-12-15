from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from inferdoctor.i18n import t


@dataclass(frozen=True)
class Explanation:
    topic: str
    title: str
    meaning: str
    common_causes: List[str]
    next_steps: List[str]
    related_command: str


# Data-layer i18n (A2 form): title/meaning/common_causes/next_steps hold
# TRANSLATIONS keys, resolved by render_explanation at the single
# consumption point. topic and related_command stay literal (neutral).
EXPLANATIONS: Dict[str, Explanation] = {
    "openai-compatible-404": Explanation(
        topic="openai-compatible-404",
        title="explain_openai_compatible_404_title",
        meaning="explain_openai_compatible_404_meaning",
        common_causes=[
            "explain_openai_compatible_404_cause_1",
            "explain_openai_compatible_404_cause_2",
            "explain_openai_compatible_404_cause_3",
        ],
        next_steps=[
            "explain_openai_compatible_404_step_1",
            "explain_openai_compatible_404_step_2",
            "explain_openai_compatible_404_step_3",
        ],
        related_command="inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    ),
    "connection-refused": Explanation(
        topic="connection-refused",
        title="explain_connection_refused_title",
        meaning="explain_connection_refused_meaning",
        common_causes=[
            "explain_connection_refused_cause_1",
            "explain_connection_refused_cause_2",
            "explain_connection_refused_cause_3",
        ],
        next_steps=[
            "explain_connection_refused_step_1",
            "explain_connection_refused_step_2",
            "explain_connection_refused_step_3",
        ],
        related_command="inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    ),
    "cuda-toolkit-missing": Explanation(
        topic="cuda-toolkit-missing",
        title="explain_cuda_toolkit_missing_title",
        meaning="explain_cuda_toolkit_missing_meaning",
        common_causes=[
            "explain_cuda_toolkit_missing_cause_1",
            "explain_cuda_toolkit_missing_cause_2",
            "explain_cuda_toolkit_missing_cause_3",
        ],
        next_steps=[
            "explain_cuda_toolkit_missing_step_1",
            "explain_cuda_toolkit_missing_step_2",
            "explain_cuda_toolkit_missing_step_3",
        ],
        related_command="inferdoctor check cuda",
    ),
    "nvidia-driver-missing": Explanation(
        topic="nvidia-driver-missing",
        title="explain_nvidia_driver_missing_title",
        meaning="explain_nvidia_driver_missing_meaning",
        common_causes=[
            "explain_nvidia_driver_missing_cause_1",
            "explain_nvidia_driver_missing_cause_2",
            "explain_nvidia_driver_missing_cause_3",
        ],
        next_steps=[
            "explain_nvidia_driver_missing_step_1",
            "explain_nvidia_driver_missing_step_2",
            "explain_nvidia_driver_missing_step_3",
        ],
        related_command="inferdoctor check nvidia",
    ),
    "ollama-not-running": Explanation(
        topic="ollama-not-running",
        title="explain_ollama_not_running_title",
        meaning="explain_ollama_not_running_meaning",
        common_causes=[
            "explain_ollama_not_running_cause_1",
            "explain_ollama_not_running_cause_2",
            "explain_ollama_not_running_cause_3",
        ],
        next_steps=[
            "explain_ollama_not_running_step_1",
            "explain_ollama_not_running_step_2",
            "explain_ollama_not_running_step_3",
        ],
        related_command="inferdoctor check ollama --endpoint http://127.0.0.1:11434",
    ),
    "dify-connection-failed": Explanation(
        topic="dify-connection-failed",
        title="explain_dify_connection_failed_title",
        meaning="explain_dify_connection_failed_meaning",
        common_causes=[
            "explain_dify_connection_failed_cause_1",
            "explain_dify_connection_failed_cause_2",
            "explain_dify_connection_failed_cause_3",
        ],
        next_steps=[
            "explain_dify_connection_failed_step_1",
            "explain_dify_connection_failed_step_2",
            "explain_dify_connection_failed_step_3",
        ],
        related_command="inferdoctor check dify --endpoint http://127.0.0.1:5001",
    ),
    "sglang-endpoint-not-reachable": Explanation(
        topic="sglang-endpoint-not-reachable",
        title="explain_sglang_endpoint_not_reachable_title",
        meaning="explain_sglang_endpoint_not_reachable_meaning",
        common_causes=[
            "explain_sglang_endpoint_not_reachable_cause_1",
            "explain_sglang_endpoint_not_reachable_cause_2",
            "explain_sglang_endpoint_not_reachable_cause_3",
        ],
        next_steps=[
            "explain_sglang_endpoint_not_reachable_step_1",
            "explain_sglang_endpoint_not_reachable_step_2",
            "explain_sglang_endpoint_not_reachable_step_3",
        ],
        related_command="inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1",
    ),
    "vllm-endpoint-not-reachable": Explanation(
        topic="vllm-endpoint-not-reachable",
        title="explain_vllm_endpoint_not_reachable_title",
        meaning="explain_vllm_endpoint_not_reachable_meaning",
        common_causes=[
            "explain_vllm_endpoint_not_reachable_cause_1",
            "explain_vllm_endpoint_not_reachable_cause_2",
            "explain_vllm_endpoint_not_reachable_cause_3",
        ],
        next_steps=[
            "explain_vllm_endpoint_not_reachable_step_1",
            "explain_vllm_endpoint_not_reachable_step_2",
            "explain_vllm_endpoint_not_reachable_step_3",
        ],
        related_command="inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    ),
    "xinference-endpoint-not-reachable": Explanation(
        topic="xinference-endpoint-not-reachable",
        title="explain_xinference_endpoint_not_reachable_title",
        meaning="explain_xinference_endpoint_not_reachable_meaning",
        common_causes=[
            "explain_xinference_endpoint_not_reachable_cause_1",
            "explain_xinference_endpoint_not_reachable_cause_2",
            "explain_xinference_endpoint_not_reachable_cause_3",
        ],
        next_steps=[
            "explain_xinference_endpoint_not_reachable_step_1",
            "explain_xinference_endpoint_not_reachable_step_2",
            "explain_xinference_endpoint_not_reachable_step_3",
        ],
        related_command="inferdoctor check xinference --endpoint http://127.0.0.1:9997",
    ),
}


def explain_topics() -> List[str]:
    return sorted(EXPLANATIONS)


def render_explanation(topic: str, language: str = "auto") -> str:
    explanation = EXPLANATIONS[topic]
    lines = [
        t("explain_title", language, title=t(explanation.title, language)),
        "=" * 57,
        "",
        t("explain_meaning", language),
        "  {0}".format(t(explanation.meaning, language)),
        "",
        t("explain_causes", language),
    ]
    lines.extend("  - {0}".format(t(item, language)) for item in explanation.common_causes)
    lines.extend(["", t("explain_next_steps", language)])
    lines.extend("  - {0}".format(t(item, language)) for item in explanation.next_steps)
    lines.extend(["", t("explain_related_command", language), "  {0}".format(explanation.related_command)])
    return "\n".join(lines)
