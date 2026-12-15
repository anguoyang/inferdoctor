# Data-layer i18n for explain (design doc INFERDOCTOR_I18N_DATA_LAYER_DESIGN,
# slice 1, A2 form): EXPLANATIONS stores TRANSLATIONS keys and
# render_explanation resolves them at the single consumption point.
import pytest

from inferdoctor.core.explain import EXPLANATIONS, explain_topics, render_explanation
from inferdoctor.i18n import TRANSLATIONS, t


def _data_keys():
    keys = set()
    for explanation in EXPLANATIONS.values():
        keys.add(explanation.title)
        keys.add(explanation.meaning)
        keys.update(explanation.common_causes)
        keys.update(explanation.next_steps)
    return keys


_EXPECTED_EN = {
    "connection-refused": "InferDoctor Explain: Endpoint connection refused\n=========================================================\n\nWhat it means:\n  Nothing accepted the TCP connection at the configured host and port.\n\nCommon causes:\n  - The service is not running.\n  - The service is listening on another port or interface.\n  - A container port is not published to the host.\n\nWhat to try next:\n  - Start the runtime or web service you want to diagnose.\n  - Check the configured endpoint in inferdoctor.yaml.\n  - Retry with inferdoctor check <component> --endpoint <url>.\n\nRelated InferDoctor command:\n  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    "cuda-toolkit-missing": "InferDoctor Explain: CUDA toolkit was not found\n=========================================================\n\nWhat it means:\n  InferDoctor could not find nvcc. The NVIDIA driver may still work, but the CUDA toolkit is not available on PATH.\n\nCommon causes:\n  - Only the NVIDIA driver is installed.\n  - CUDA toolkit is installed but nvcc is not on PATH.\n  - The machine uses prebuilt runtimes that do not need nvcc.\n\nWhat to try next:\n  - Run nvcc --version if you expect a toolkit to be installed.\n  - Install CUDA toolkit only if you compile CUDA code or use a runtime that requires nvcc.\n  - No action is needed for CPU-only usage or many prebuilt Ollama-style runtimes.\n\nRelated InferDoctor command:\n  inferdoctor check cuda",
    "dify-connection-failed": "InferDoctor Explain: Dify endpoint connection failed\n=========================================================\n\nWhat it means:\n  InferDoctor could not reach the configured Dify endpoint.\n\nCommon causes:\n  - Dify is not running on this machine.\n  - The configured Dify port is wrong.\n  - A Docker port mapping is missing or points to another service.\n\nWhat to try next:\n  - Add endpoints.dify to inferdoctor.yaml if you want Dify diagnostics.\n  - Check Dify container and proxy port mappings.\n  - Skip this issue if Dify is not part of your stack.\n\nRelated InferDoctor command:\n  inferdoctor check dify --endpoint http://127.0.0.1:5001",
    "nvidia-driver-missing": "InferDoctor Explain: NVIDIA driver was not found\n=========================================================\n\nWhat it means:\n  InferDoctor could not find or query nvidia-smi.\n\nCommon causes:\n  - This is a CPU-only or non-NVIDIA machine.\n  - The NVIDIA driver is not installed or not loaded.\n  - nvidia-smi is not available on PATH.\n\nWhat to try next:\n  - Run nvidia-smi directly if this machine should have an NVIDIA GPU.\n  - Skip this issue on CPU-only machines.\n  - Repair the driver only if GPU inference is required.\n\nRelated InferDoctor command:\n  inferdoctor check nvidia",
    "ollama-not-running": "InferDoctor Explain: Ollama is not running or not reachable\n=========================================================\n\nWhat it means:\n  The Ollama CLI or default API endpoint did not respond as expected.\n\nCommon causes:\n  - Ollama is not installed.\n  - The Ollama service is stopped.\n  - Ollama is listening on a non-default host or port.\n\nWhat to try next:\n  - Start Ollama if you use it on this machine.\n  - Check endpoints.ollama in inferdoctor.yaml.\n  - Skip this issue if Ollama is not part of your stack.\n\nRelated InferDoctor command:\n  inferdoctor check ollama --endpoint http://127.0.0.1:11434",
    "openai-compatible-404": "InferDoctor Explain: OpenAI-compatible endpoint returned 404\n=========================================================\n\nWhat it means:\n  The server responded, but InferDoctor could not find the expected /v1/models route.\n\nCommon causes:\n  - The endpoint is missing the /v1 prefix.\n  - The URL points to a web UI, proxy root, or health route instead of the API.\n  - The runtime exposes an OpenAI-compatible API on a different port.\n\nWhat to try next:\n  - Try adding /v1 to the configured endpoint.\n  - Open the runtime logs and confirm which host and port expose /v1/models.\n  - Retry the component check with --endpoint.\n\nRelated InferDoctor command:\n  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    "sglang-endpoint-not-reachable": "InferDoctor Explain: SGLang endpoint is not reachable\n=========================================================\n\nWhat it means:\n  InferDoctor could not reach the SGLang OpenAI-compatible API.\n\nCommon causes:\n  - SGLang is not running.\n  - The API is listening on another port.\n  - The endpoint is missing the /v1 base path.\n\nWhat to try next:\n  - Confirm the SGLang server host, port, and /v1 path.\n  - Retry with --endpoint using the exact OpenAI-compatible base URL.\n  - Skip this issue if SGLang is not part of your stack.\n\nRelated InferDoctor command:\n  inferdoctor check sglang --endpoint http://127.0.0.1:30000/v1",
    "vllm-endpoint-not-reachable": "InferDoctor Explain: vLLM endpoint is not reachable\n=========================================================\n\nWhat it means:\n  InferDoctor could not reach the vLLM OpenAI-compatible API.\n\nCommon causes:\n  - vLLM is not running.\n  - The server uses a different host, port, or base path.\n  - A proxy or container mapping is routing the request elsewhere.\n\nWhat to try next:\n  - Confirm the vLLM server host, port, and /v1 path.\n  - Try the /v1/models route directly from the same machine.\n  - Retry with --endpoint using the exact OpenAI-compatible base URL.\n\nRelated InferDoctor command:\n  inferdoctor check vllm --endpoint http://127.0.0.1:8000/v1",
    "xinference-endpoint-not-reachable": "InferDoctor Explain: Xinference endpoint is not reachable\n=========================================================\n\nWhat it means:\n  InferDoctor could not reach the Xinference supervisor endpoint.\n\nCommon causes:\n  - Xinference is not running.\n  - The supervisor is listening on another host or port.\n  - A proxy or firewall is blocking local access.\n\nWhat to try next:\n  - Confirm the Xinference supervisor address.\n  - Update endpoints.xinference in inferdoctor.yaml if needed.\n  - No Xinference SDK is required for this check.\n\nRelated InferDoctor command:\n  inferdoctor check xinference --endpoint http://127.0.0.1:9997"
}

def test_explain_data_keys_aligned_across_languages():
    keys = _data_keys()
    assert len(keys) == 72
    for language in ("en", "zh", "ja"):
        assert keys <= set(TRANSLATIONS[language])
    # The full catalog stays aligned across languages.
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["zh"]) == set(TRANSLATIONS["ja"])


def test_explain_data_fields_store_keys_not_text():
    for explanation in EXPLANATIONS.values():
        assert explanation.title in TRANSLATIONS["en"]
        assert explanation.meaning in TRANSLATIONS["en"]
        for key in list(explanation.common_causes) + list(explanation.next_steps):
            assert key in TRANSLATIONS["en"]


@pytest.mark.parametrize("topic", explain_topics())
def test_explain_english_output_byte_identical(topic):
    assert render_explanation(topic, language="en") == _EXPECTED_EN[topic]


@pytest.mark.parametrize("language", ["zh", "ja"])
@pytest.mark.parametrize("topic", explain_topics())
def test_explain_body_fully_localized(topic, language):
    explanation = EXPLANATIONS[topic]
    rendered = render_explanation(topic, language=language)

    # Every data-layer string is resolved to this language's text.
    assert t(explanation.title, language) in rendered
    assert "  {0}".format(t(explanation.meaning, language)) in rendered
    for key in explanation.common_causes:
        assert "  - {0}".format(t(key, language)) in rendered
    for key in explanation.next_steps:
        assert "  - {0}".format(t(key, language)) in rendered
    # No unresolved key leaks into the output.
    for key in [explanation.title, explanation.meaning] + list(
        explanation.common_causes
    ) + list(explanation.next_steps):
        assert key not in rendered
    # The localized body actually differs from the English body.
    assert t(explanation.title, language) != t(explanation.title, "en")
    assert t(explanation.meaning, language) != t(explanation.meaning, "en")
    # The related command is a neutral literal in every language.
    assert "  {0}".format(explanation.related_command) in rendered
