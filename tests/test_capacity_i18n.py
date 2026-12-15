import pytest

import inferdoctor.core.capacity as capacity_module
from inferdoctor.cli import main
from inferdoctor.core.capacity import CapacityHardware, render_capacity


def _hardware(**overrides):
    values = dict(
        architecture="x86_64",
        total_ram_gib=32.0,
        available_ram_gib=20.0,
        vram_gib=24.0,
        gpu_name="Example GPU",
        vram_source="override",
    )
    values.update(overrides)
    return CapacityHardware(**values)


@pytest.fixture
def fake_detect(monkeypatch):
    def install(hardware):
        monkeypatch.setattr(
            capacity_module, "detect_hardware", lambda **kwargs: hardware
        )

    return install


_EXPECTED_EN_REQUEST = "\n".join([
    'InferDoctor Capacity Preview',
    "=" * 57,
    'Heuristic estimate only. No models are downloaded or run.',
    'InferDoctor does not rank model names or benchmark throughput.',
    '',
    'Detected hardware:',
    '  CPU architecture: x86_64',
    '  System RAM: 32.0 GiB total, 20.0 GiB available',
    '  NVIDIA VRAM: 24.0 GiB (override)',
    '  GPU: Example GPU',
    '',
    'Requested estimate:',
    '  Model size: 14B',
    '  Quantization: Q4',
    '  Runtime: ollama',
    '',
    'Workload readiness:',
    'Workload                          Readiness       Notes',
    '--------------------------------  --------------  ----------------------------------------',
    'Requested 14B Q4 on ollama        LIKELY OK       Estimated Q4 need is about 12.1 GiB; VRAM has headroom.',
    'Use case: personal chatbot        LIKELY OK       Try the customer-service or ollama-chat path with a small quantized model.',
    'Use case: customer service        LIKELY OK       Use the customer-service template, then validate and smoke-test before connecting an endpoint.',
    'Use case: document Q&A            LIKELY OK       Start with local-doc-qa keyword retrieval; add embeddings later.',
    'Use case: restaurant ordering     LIKELY OK       Use the restaurant-ordering template for a concrete local demo.',
    'Use case: local API               LIKELY OK       Validate /v1/models first; vLLM/SGLang need GPU headroom.',
    'Use case: small team RAG          LIKELY OK       Plan for embeddings, retrieval, and serving overhead beyond the chat model.',
    'Use case: CPU-only experiments    LIKELY OK       Good for diagnosis, templates, keyword retrieval, and very small models.',
    'Use case: GPU optimized serving   LIKELY OK       Use vLLM or SGLang only after NVIDIA and endpoint checks pass.',
    'CPU-only local AI                 POSSIBLE        Useful for embeddings, small models, and diagnostics; expect slower generation without GPU.',
    'Small local chat models           LIKELY OK       Best with quantized models and conservative context length.',
    '7B/8B quantized models            LIKELY OK       Heuristic assumes Q4-style quantization.',
    '14B quantized models              LIKELY OK       May need lower context length or CPU offload.',
    '32B quantized models              MAYBE           Memory headroom matters more than model name.',
    'vLLM FP16 serving                 LIKELY OK       Suitable for smaller FP16/BF16 serving; model and context still decide.',
    'Ollama quantized usage            LIKELY OK       Ollama-style quantized models are the intended fit for this estimate.',
    '',
    'Capacity estimates are rough heuristics, not benchmarks.',
    'Use inferdoctor check for actual stack health diagnostics.',
])


_EXPECTED_EN_PLAIN = "\n".join([
    'InferDoctor Capacity Preview',
    "=" * 57,
    'Heuristic estimate only. No models are downloaded or run.',
    'InferDoctor does not rank model names or benchmark throughput.',
    '',
    'Detected hardware:',
    '  CPU architecture: x86_64',
    '  System RAM: 32.0 GiB total, 20.0 GiB available',
    '  NVIDIA VRAM: 24.0 GiB (override)',
    '  GPU: Example GPU',
    '',
    'Workload readiness:',
    'Workload                          Readiness       Notes',
    '--------------------------------  --------------  ----------------------------------------',
    'Use case: personal chatbot        LIKELY OK       Try the customer-service or ollama-chat path with a small quantized model.',
    'Use case: customer service        LIKELY OK       Use the customer-service template, then validate and smoke-test before connecting an endpoint.',
    'Use case: document Q&A            LIKELY OK       Start with local-doc-qa keyword retrieval; add embeddings later.',
    'Use case: restaurant ordering     LIKELY OK       Use the restaurant-ordering template for a concrete local demo.',
    'Use case: local API               LIKELY OK       Validate /v1/models first; vLLM/SGLang need GPU headroom.',
    'Use case: small team RAG          LIKELY OK       Plan for embeddings, retrieval, and serving overhead beyond the chat model.',
    'Use case: CPU-only experiments    LIKELY OK       Good for diagnosis, templates, keyword retrieval, and very small models.',
    'Use case: GPU optimized serving   LIKELY OK       Use vLLM or SGLang only after NVIDIA and endpoint checks pass.',
    'CPU-only local AI                 POSSIBLE        Useful for embeddings, small models, and diagnostics; expect slower generation without GPU.',
    'Small local chat models           LIKELY OK       Best with quantized models and conservative context length.',
    '7B/8B quantized models            LIKELY OK       Heuristic assumes Q4-style quantization.',
    '14B quantized models              LIKELY OK       May need lower context length or CPU offload.',
    '32B quantized models              MAYBE           Memory headroom matters more than model name.',
    'vLLM FP16 serving                 LIKELY OK       Suitable for smaller FP16/BF16 serving; model and context still decide.',
    'Ollama quantized usage            LIKELY OK       Ollama-style quantized models are the intended fit for this estimate.',
    '',
    'Capacity estimates are rough heuristics, not benchmarks.',
    'Use inferdoctor check for actual stack health diagnostics.',
])


def test_capacity_english_output_is_byte_identical(fake_detect, monkeypatch):
    fake_detect(_hardware())
    rendered_request = render_capacity(
        model_size_b="14b", quant="q4", runtime="ollama", language="en"
    )
    assert rendered_request == _EXPECTED_EN_REQUEST
    rendered_plain = render_capacity(language="en")
    assert rendered_plain == _EXPECTED_EN_PLAIN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    rendered_auto = render_capacity(model_size_b="14b", quant="q4", runtime="ollama")
    assert rendered_auto == _EXPECTED_EN_REQUEST


@pytest.mark.parametrize(
    "language, title, ram_line, vram_line, size_line, readiness_label, footer_line, note_line",
    [
        (
            "en",
            "InferDoctor Capacity Preview",
            "  System RAM: 32.0 GiB total, 20.0 GiB available",
            "  NVIDIA VRAM: 24.0 GiB (override)",
            "  Model size: 14B",
            "Workload readiness:",
            "Capacity estimates are rough heuristics, not benchmarks.",
            "Heuristic assumes Q4-style quantization.",
        ),
        (
            "zh",
            "InferDoctor 容量预览",
            "  系统内存：总计 32.0 GiB，可用 20.0 GiB",
            "  NVIDIA 显存：24.0 GiB（手动覆盖）",
            "  模型大小：14B",
            "工作负载就绪度：",
            "容量估算只是粗略的启发式结果，不是基准测试。",
            "此启发式估算假设使用 Q4 风格的量化。",
        ),
        (
            "ja",
            "InferDoctor 容量プレビュー",
            "  システム RAM: 合計 32.0 GiB、利用可能 20.0 GiB",
            "  NVIDIA VRAM: 24.0 GiB (手動指定)",
            "  モデルサイズ: 14B",
            "ワークロード準備状況:",
            "容量の見積もりは大まかなヒューリスティックであり、ベンチマークではありません。",
            "このヒューリスティックは Q4 スタイルの量子化を前提としています。",
        ),
    ],
)
def test_capacity_localization_and_data_preservation(
    fake_detect,
    language,
    title,
    ram_line,
    vram_line,
    size_line,
    readiness_label,
    footer_line,
    note_line,
):
    fake_detect(_hardware())

    rendered = render_capacity(
        model_size_b="14b", quant="q4", runtime="ollama", language=language
    )

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert ram_line in rendered
    assert vram_line in rendered
    assert size_line in rendered
    assert readiness_label in rendered
    assert footer_line in rendered
    # Workload names and readiness verdicts are data values and stay
    # verbatim in every language; estimate notes are estimate-layer
    # content and are localized.
    assert "Use case: customer service" in rendered
    assert "7B/8B quantized models" in rendered
    assert "LIKELY OK" in rendered
    assert note_line in rendered


@pytest.mark.parametrize(
    "language, ram_line, vram_line, gpu_line, size_line",
    [
        (
            "en",
            "  System RAM: unknown total, unknown available",
            "  NVIDIA VRAM: unknown",
            "  GPU: none detected",
            "  Model size: not specified",
        ),
        (
            "zh",
            "  系统内存：总计 未知，可用 未知",
            "  NVIDIA 显存：未知",
            "  GPU：未检测到",
            "  模型大小：未指定",
        ),
        (
            "ja",
            "  システム RAM: 合計 不明、利用可能 不明",
            "  NVIDIA VRAM: 不明",
            "  GPU: 検出されませんでした",
            "  モデルサイズ: 未指定",
        ),
    ],
)
def test_capacity_localizes_render_fallbacks(
    fake_detect, language, ram_line, vram_line, gpu_line, size_line
):
    fake_detect(
        _hardware(
            total_ram_gib=None,
            available_ram_gib=None,
            vram_gib=None,
            gpu_name=None,
            vram_source="detected",
        )
    )

    rendered = render_capacity(runtime="ollama", language=language)

    assert ram_line in rendered
    assert vram_line in rendered
    assert gpu_line in rendered
    assert size_line in rendered


@pytest.mark.parametrize(
    "language, vram_line",
    [
        ("en", "  NVIDIA VRAM: 24.0 GiB (GPU profile heuristic)"),
        ("zh", "  NVIDIA 显存：24.0 GiB（按 GPU 型号估算）"),
        ("ja", "  NVIDIA VRAM: 24.0 GiB (GPU プロファイル推定)"),
    ],
)
def test_capacity_localizes_gpu_profile_suffix(fake_detect, language, vram_line):
    fake_detect(_hardware(vram_source="gpu-profile"))

    rendered = render_capacity(language=language)

    assert vram_line in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 容量预览"),
        ("ja_JP.UTF-8", "InferDoctor 容量プレビュー"),
    ],
)
def test_capacity_auto_language_follows_locale(
    fake_detect, monkeypatch, locale, expected_title
):
    fake_detect(_hardware())
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_capacity()

    assert rendered.startswith(expected_title)


def test_capacity_cli_accepts_language_flag(capsys):
    exit_code = main(["capacity", "--vram", "24", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 容量预览" in output
    assert "检测到的硬件：" in output
    assert "24.0 GiB（手动覆盖）" in output


def test_capacity_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "capacity", "--vram", "24"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 容量プレビュー" in output


def test_capacity_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(["capacity", "--vram", "24", "--config", str(config_path)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 容量预览" in output


def test_capacity_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "capacity",
            "--vram",
            "24",
            "--config",
            str(config_path),
            "--language",
            "ja",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 容量プレビュー" in output
