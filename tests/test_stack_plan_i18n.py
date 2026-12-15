import copy

import pytest

from inferdoctor.cli import main
from inferdoctor.core.recommendations import StackRecommendation
from inferdoctor.core.stack_plan import (
    LocalAIStackPlan,
    StackBootstrapFiles,
    StackBootstrapPlan,
    render_stack_bootstrap_files,
    render_stack_bootstrap_plan,
    render_stack_plan,
)


def _recommendation(vram_gib=24.0):
    return StackRecommendation(
        goal="customer-service",
        preference="easiest",
        hardware="provided VRAM override",
        vram_gib=vram_gib,
        runtime="Ollama",
        model_size_class="7B or 14B quantized",
        template="customer-service",
        fit_label="LIKELY OK for a practical local demo",
        why="The recommendation balances your goal, preference, and available VRAM.",
        easiest_path="easiest path text",
        performance_path="performance path text",
        caveats="caveats text",
        unknowns="unknowns text",
        use_case_guidance=["LIKELY suitable for customer service chatbot."],
    )


def _plan(vram_gib=24.0):
    return LocalAIStackPlan(
        recommendation=_recommendation(vram_gib),
        required_components=["Python 3.9+", "A local OpenAI-compatible model endpoint"],
        optional_components=["Open WebUI for browser chat"],
        steps=["Run the health check first.", "Create the starter project."],
        commands=["inferdoctor", "inferdoctor recommend --goal customer-service"],
        warnings=["This is a heuristic setup plan, not a benchmark or hardware guarantee."],
    )


def _bootstrap_plan():
    return StackBootstrapPlan(
        recommendation=_recommendation(),
        project_path="./customer-service-demo",
        commands=["inferdoctor", "cd ./customer-service-demo"],
        safe_actions=["Show this plan without changing files."],
        requires_approval=["Installing any local AI runtime or Python dependency."],
        will_not_do=["Download models."],
    )


def _bootstrap_files():
    return StackBootstrapFiles(
        recommendation=_recommendation(),
        output_dir="./customer-service-demo",
        written=["./customer-service-demo/app.py", "./customer-service-demo/README.md"],
    )


_EXPECTED_PLAN_EN = "\n".join(
    [
        "InferDoctor Local AI Stack Plan",
        "=" * 57,
        "Goal: customer-service",
        "Preference: easiest",
        "Hardware: provided VRAM override",
        "VRAM: 24 GiB",
        "",
        "Recommended path:",
        "  Runtime: Ollama",
        "  Model size class: 7B or 14B quantized",
        "  Starter template: customer-service",
        "  Why: The recommendation balances your goal, preference, and available VRAM.",
        "",
        "Use-case fit:",
        "  - LIKELY suitable for customer service chatbot.",
        "",
        "Required components:",
        "  - Python 3.9+",
        "  - A local OpenAI-compatible model endpoint",
        "",
        "Optional components:",
        "  - Open WebUI for browser chat",
        "",
        "Step-by-step next actions:",
        "  1. Run the health check first.",
        "  2. Create the starter project.",
        "",
        "Commands to run:",
        "  inferdoctor",
        "  inferdoctor recommend --goal customer-service",
        "",
        "Warnings and caveats:",
        "  - This is a heuristic setup plan, not a benchmark or hardware guarantee.",
    ]
)


_EXPECTED_BOOTSTRAP_EN = "\n".join(
    [
        "InferDoctor Stack Bootstrap Plan (Dry Run)",
        "=" * 57,
        "Goal: customer-service",
        "Preference: easiest",
        "Recommended runtime: Ollama",
        "Recommended template: customer-service",
        "Generated project path: ./customer-service-demo",
        "Model size class: 7B or 14B quantized",
        "",
        "Commands that would be run by a careful beginner:",
        "  1. inferdoctor",
        "  2. cd ./customer-service-demo",
        "",
        "What is safe in this dry run:",
        "  - Show this plan without changing files.",
        "",
        "Requires explicit user approval:",
        "  - Installing any local AI runtime or Python dependency.",
        "",
        "InferDoctor will not do automatically:",
        "  - Download models.",
        "",
        "Next command to actually create files:",
        "  inferdoctor template create customer-service --output ./customer-service-demo",
    ]
)


_EXPECTED_FILES_EN = "\n".join(
    [
        "InferDoctor Stack Bootstrap Files Created",
        "=" * 57,
        "Goal: customer-service",
        "Template: customer-service",
        "Output directory: ./customer-service-demo",
        "",
        "Generated files:",
        "  - ./customer-service-demo/app.py",
        "  - ./customer-service-demo/README.md",
        "",
        "Safety:",
        "  Files were generated only. No dependencies were installed, no services were started, and no endpoints were called.",
        "",
        "Next commands:",
        "  cd ./customer-service-demo",
        "  inferdoctor template validate .",
        "  inferdoctor template smoke-test .",
        "  cp .env.example .env",
    ]
)


def test_stack_plan_english_output_is_byte_identical(monkeypatch):
    assert render_stack_plan(_plan(), language="en") == _EXPECTED_PLAN_EN
    assert render_stack_bootstrap_plan(_bootstrap_plan(), language="en") == _EXPECTED_BOOTSTRAP_EN
    assert render_stack_bootstrap_files(_bootstrap_files(), language="en") == _EXPECTED_FILES_EN

    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert render_stack_plan(_plan()) == _EXPECTED_PLAN_EN
    assert render_stack_bootstrap_plan(_bootstrap_plan()) == _EXPECTED_BOOTSTRAP_EN
    assert render_stack_bootstrap_files(_bootstrap_files()) == _EXPECTED_FILES_EN


@pytest.mark.parametrize(
    "language, title, goal_line, runtime_line, why_prefix, warnings_header",
    [
        (
            "en",
            "InferDoctor Local AI Stack Plan",
            "Goal: customer-service",
            "  Runtime: Ollama",
            "  Why: ",
            "Warnings and caveats:",
        ),
        (
            "zh",
            "InferDoctor 本地 AI 堆栈计划",
            "目标：customer-service",
            "  运行时：Ollama",
            "  原因：",
            "警告与注意事项：",
        ),
        (
            "ja",
            "InferDoctor ローカル AI スタック計画",
            "目標: customer-service",
            "  ランタイム: Ollama",
            "  理由: ",
            "警告と注意事項:",
        ),
    ],
)
def test_stack_plan_localization_and_data_preservation(
    language, title, goal_line, runtime_line, why_prefix, warnings_header
):
    plan = _plan()
    original = copy.deepcopy(plan)

    rendered = render_stack_plan(plan, language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert goal_line in rendered
    assert runtime_line in rendered
    # The recommendation reason is data-layer content and stays verbatim.
    assert "{0}The recommendation balances your goal, preference, and available VRAM.".format(why_prefix) in rendered
    assert warnings_header in rendered
    # Component, step, and warning text is data-layer content and stays verbatim.
    assert "  - Python 3.9+" in rendered
    assert "  1. Run the health check first." in rendered
    assert "  - This is a heuristic setup plan, not a benchmark or hardware guarantee." in rendered
    # Command lines are literal commands in every language.
    assert "  inferdoctor recommend --goal customer-service" in rendered
    assert plan == original


@pytest.mark.parametrize(
    "language, vram_line",
    [
        ("en", "VRAM: unknown"),
        ("zh", "显存：未知"),
        ("ja", "VRAM: 不明"),
    ],
)
def test_stack_plan_localizes_vram_fallback(language, vram_line):
    rendered = render_stack_plan(_plan(vram_gib=None), language=language)

    assert vram_line in rendered


@pytest.mark.parametrize(
    "language, title, runtime_line, safe_header, will_not_do_header",
    [
        (
            "en",
            "InferDoctor Stack Bootstrap Plan (Dry Run)",
            "Recommended runtime: Ollama",
            "What is safe in this dry run:",
            "InferDoctor will not do automatically:",
        ),
        (
            "zh",
            "InferDoctor 堆栈引导计划（试运行）",
            "推荐运行时：Ollama",
            "本次试运行中安全的事项：",
            "InferDoctor 不会自动执行：",
        ),
        (
            "ja",
            "InferDoctor スタックブートストラップ計画 (ドライラン)",
            "推奨ランタイム: Ollama",
            "このドライランで安全なこと:",
            "InferDoctor が自動では行わないこと:",
        ),
    ],
)
def test_stack_bootstrap_plan_localization_and_data_preservation(
    language, title, runtime_line, safe_header, will_not_do_header
):
    rendered = render_stack_bootstrap_plan(_bootstrap_plan(), language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert runtime_line in rendered
    assert safe_header in rendered
    assert will_not_do_header in rendered
    # Action lists are data-layer content and stay verbatim.
    assert "  - Show this plan without changing files." in rendered
    assert "  - Download models." in rendered
    # The trailing create command is a literal command in every language.
    assert "  inferdoctor template create customer-service --output ./customer-service-demo" in rendered


@pytest.mark.parametrize(
    "language, title, template_line, safety_header, safety_note",
    [
        (
            "en",
            "InferDoctor Stack Bootstrap Files Created",
            "Template: customer-service",
            "Safety:",
            "  Files were generated only. No dependencies were installed, no services were started, and no endpoints were called.",
        ),
        (
            "zh",
            "InferDoctor 堆栈引导文件已创建",
            "模板：customer-service",
            "安全性：",
            "  仅生成了文件。没有安装依赖、启动服务或调用端点。",
        ),
        (
            "ja",
            "InferDoctor スタックブートストラップファイルを作成しました",
            "テンプレート: customer-service",
            "安全性:",
            "  ファイルの生成のみを行いました。依存関係のインストール、サービスの起動、エンドポイントの呼び出しは行っていません。",
        ),
    ],
)
def test_stack_bootstrap_files_localization_and_data_preservation(
    language, title, template_line, safety_header, safety_note
):
    rendered = render_stack_bootstrap_files(_bootstrap_files(), language=language)

    assert rendered.startswith("{0}\n{1}\n".format(title, "=" * 57))
    assert template_line in rendered
    assert safety_header in rendered
    assert safety_note in rendered
    # File paths and next commands stay verbatim in every language.
    assert "  - ./customer-service-demo/app.py" in rendered
    assert "  inferdoctor template validate ." in rendered


@pytest.mark.parametrize(
    "locale, expected_title",
    [
        ("zh_CN.UTF-8", "InferDoctor 本地 AI 堆栈计划"),
        ("ja_JP.UTF-8", "InferDoctor ローカル AI スタック計画"),
    ],
)
def test_stack_plan_auto_language_follows_locale(monkeypatch, locale, expected_title):
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("LANG", locale)

    rendered = render_stack_plan(_plan())

    assert rendered.startswith(expected_title)


def test_stack_plan_cli_accepts_language_flag(capsys):
    exit_code = main(["stack", "plan", "--goal", "customer-service", "--vram", "24", "--language", "zh"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 本地 AI 堆栈计划" in output
    assert "目标：customer-service" in output


def test_stack_plan_cli_accepts_global_language_flag(capsys):
    exit_code = main(["--language", "ja", "stack", "plan", "--goal", "customer-service", "--vram", "24"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor ローカル AI スタック計画" in output


def test_stack_plan_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        ["stack", "plan", "--goal", "customer-service", "--vram", "24", "--config", str(config_path)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 本地 AI 堆栈计划" in output


def test_stack_plan_cli_language_flag_overrides_config(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: zh\n", encoding="utf-8")

    exit_code = main(
        [
            "stack",
            "plan",
            "--goal",
            "customer-service",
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
    assert "InferDoctor ローカル AI スタック計画" in output


def test_stack_bootstrap_cli_accepts_language_flag(capsys):
    exit_code = main(
        ["stack", "bootstrap", "--goal", "customer-service", "--vram", "24", "--dry-run", "--language", "zh"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor 堆栈引导计划（试运行）" in output


def test_stack_bootstrap_cli_uses_config_language(tmp_path, capsys):
    config_path = tmp_path / "inferdoctor.yaml"
    config_path.write_text("language: ja\n", encoding="utf-8")

    exit_code = main(
        ["stack", "bootstrap", "--goal", "customer-service", "--vram", "24", "--dry-run", "--config", str(config_path)]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "InferDoctor スタックブートストラップ計画 (ドライラン)" in output
