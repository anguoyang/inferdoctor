from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import sys
from typing import List

from inferdoctor.i18n import t, translate_message


@dataclass(frozen=True)
class TemplateValidationItem:
    name: str
    status: str
    summary: str
    fix: str = ""
    # Data-layer i18n: summary/fix above always hold the original English
    # text; the *_key/*_args pairs let renderers resolve the same message
    # in the requested language via translate_message. Items without a key
    # (e.g. text derived from scanned file content) render verbatim.
    summary_key: str = ""
    summary_args: tuple = ()
    fix_key: str = ""
    fix_args: tuple = ()


@dataclass(frozen=True)
class TemplateValidationReport:
    path: Path
    template_type: str
    items: List[TemplateValidationItem]

    @property
    def status(self) -> str:
        if any(item.status == "FAIL" for item in self.items):
            return "FAIL"
        if any(item.status == "WARN" for item in self.items):
            return "WARN"
        return "PASS"

    @property
    def readiness_score(self) -> int:
        return _readiness_score([item.status for item in self.items])


@dataclass(frozen=True)
class TemplateSmokeItem:
    name: str
    status: str
    command: List[str]
    summary: str
    output: str = ""
    fix: str = ""
    # Same data-layer i18n contract as TemplateValidationItem; `output`
    # is passthrough command output and is never localized.
    summary_key: str = ""
    summary_args: tuple = ()
    fix_key: str = ""
    fix_args: tuple = ()


@dataclass(frozen=True)
class TemplateSmokeReport:
    path: Path
    template_type: str
    items: List[TemplateSmokeItem]

    @property
    def status(self) -> str:
        if any(item.status == "FAIL" for item in self.items):
            return "FAIL"
        if any(item.status == "WARN" for item in self.items):
            return "WARN"
        return "PASS"

    @property
    def readiness_score(self) -> int:
        return _readiness_score([item.status for item in self.items])


def _readiness_score(statuses: List[str]) -> int:
    if not statuses:
        return 0
    weights = {"PASS": 100, "WARN": 65, "FAIL": 0}
    return round(sum(weights.get(status, 50) for status in statuses) / len(statuses))


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _detect_template_type(root: Path) -> str:
    readme = _read_text(root / "README.md").lower()
    config = _read_text(root / "config.yaml").lower()
    combined = readme + "\n" + config
    if (root / "data" / "faq.md").exists() or "customer service" in combined:
        return "customer-service"
    if (root / "data" / "menu.yaml").exists() or "restaurant ordering" in combined:
        return "restaurant-ordering"
    if ((root / "query.py").exists() and (root / "docs").exists()) or "local document q&a" in combined or "retrieval: keyword" in config:
        return "local-doc-qa"
    return "unknown"


def _has_entrypoint(root: Path) -> bool:
    return any((root / relative).exists() for relative in ("app.py", "query.py", "ingest.py"))


def _has_sample_data(root: Path) -> bool:
    return any(
        (root / relative).exists()
        for relative in (
            "data/faq.md",
            "data/menu.yaml",
            "data/policies.md",
            "docs/sample.md",
        )
    )


def _contains_endpoint_config(root: Path) -> bool:
    config = _read_text(root / "config.yaml")
    env_example = _read_text(root / ".env.example")
    return any(
        marker in (config + "\n" + env_example)
        for marker in ("LOCAL_AI_BASE_URL", "endpoint:", "/v1")
    )


SECRET_VALUE_RE = re.compile(
    r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?([a-z0-9_./+\-]{12,})"
)
BEARER_RE = re.compile(r"(?i)bearer\s+[a-z0-9_./+\-]{12,}")


def _secret_hits(root: Path) -> list[str]:
    suspicious_names = (".env", "config.yaml", ".env.example")
    hits: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file() or path.name == "__pycache__":
            continue
        if path.suffix not in {".py", ".md", ".yaml", ".yml", ".txt", ".example"} and path.name not in suspicious_names:
            continue
        text = _read_text(path)
        if SECRET_VALUE_RE.search(text) or BEARER_RE.search(text):
            hits.append(str(path.relative_to(root)))
    return sorted(set(hits))


def validate_template_project(path: str) -> TemplateValidationReport:
    root = Path(path).expanduser()
    items: list[TemplateValidationItem] = []
    if not root.exists():
        return TemplateValidationReport(
            path=root,
            template_type="missing",
            items=[TemplateValidationItem("project directory", "FAIL", "Directory does not exist.", "Create a template project first.", summary_key="template_validation_data_dir_missing", fix_key="template_validation_data_dir_missing_fix")],
        )
    if not root.is_dir():
        return TemplateValidationReport(
            path=root,
            template_type="invalid",
            items=[TemplateValidationItem("project directory", "FAIL", "Path is not a directory.", "Pass the generated template directory.", summary_key="template_validation_data_not_directory", fix_key="template_validation_data_not_directory_fix")],
        )

    template_type = _detect_template_type(root)
    required_common = ["README.md", "requirements.txt", "config.yaml", ".env.example"]
    for relative in required_common:
        exists = (root / relative).exists()
        items.append(
            TemplateValidationItem(
                relative,
                "PASS" if exists else "FAIL",
                "Found {0}.".format(relative) if exists else "Missing {0}.".format(relative),
                "Regenerate the template or add {0}.".format(relative),
                summary_key="template_validation_data_found_file" if exists else "template_validation_data_missing_file",
                summary_args=(("relative", relative),),
                fix_key="template_validation_data_regen_or_add_fix",
                fix_args=(("relative", relative),),
            )
        )

    if _contains_endpoint_config(root):
        items.append(TemplateValidationItem("endpoint config", "PASS", "Local endpoint configuration is present.", summary_key="template_validation_data_endpoint_present"))
    else:
        items.append(TemplateValidationItem("endpoint config", "FAIL", "No local endpoint configuration found.", "Add LOCAL_AI_BASE_URL to .env or endpoint: to config.yaml.", summary_key="template_validation_data_endpoint_missing", fix_key="template_validation_data_endpoint_fix"))

    if template_type in {"customer-service", "restaurant-ordering"}:
        has_app = (root / "app.py").exists()
        items.append(TemplateValidationItem("app.py", "PASS" if has_app else "FAIL", "Found CLI app." if has_app else "Missing app.py.", "Regenerate the template or restore app.py.", summary_key="template_validation_data_found_cli_app" if has_app else "template_validation_data_missing_app_py", fix_key="template_validation_data_restore_app_fix"))
        has_prompt = (root / "prompts" / "system_prompt.md").exists()
        items.append(TemplateValidationItem("system prompt", "PASS" if has_prompt else "WARN", "Found system prompt." if has_prompt else "No system prompt file found.", "Add prompts/system_prompt.md for clearer assistant behavior.", summary_key="template_validation_data_found_system_prompt" if has_prompt else "template_validation_data_missing_system_prompt", fix_key="template_validation_data_system_prompt_fix"))
    elif template_type == "local-doc-qa":
        for relative in ("ingest.py", "query.py", "docs/sample.md"):
            exists = (root / relative).exists()
            items.append(TemplateValidationItem(relative, "PASS" if exists else "FAIL", "Found {0}.".format(relative) if exists else "Missing {0}.".format(relative), "Regenerate the local-doc-qa template.", summary_key="template_validation_data_found_file" if exists else "template_validation_data_missing_file", summary_args=(("relative", relative),), fix_key="template_validation_data_regen_local_doc_qa_fix"))
    else:
        items.append(TemplateValidationItem("template type", "WARN", "Template type was not recognized.", "Use a project generated by inferdoctor template create.", summary_key="template_validation_data_type_unrecognized", fix_key="template_validation_data_type_unrecognized_fix"))
        has_entrypoint = _has_entrypoint(root)
        items.append(TemplateValidationItem("app entrypoint", "PASS" if has_entrypoint else "FAIL", "Found an app/query entrypoint." if has_entrypoint else "No app.py, query.py, or ingest.py found.", "Add an app entrypoint or regenerate a supported template.", summary_key="template_validation_data_entrypoint_found" if has_entrypoint else "template_validation_data_entrypoint_missing", fix_key="template_validation_data_entrypoint_fix"))
        has_sample_data = _has_sample_data(root)
        items.append(TemplateValidationItem("sample data", "PASS" if has_sample_data else "WARN", "Found sample data." if has_sample_data else "No sample data files found.", "Add sample data under data/ or docs/ so users can test the app.", summary_key="template_validation_data_sample_data_found" if has_sample_data else "template_validation_data_sample_data_missing", fix_key="template_validation_data_sample_data_fix"))

    if template_type == "customer-service":
        exists = (root / "data" / "faq.md").exists()
        items.append(TemplateValidationItem("sample data", "PASS" if exists else "FAIL", "Found data/faq.md." if exists else "Missing data/faq.md.", "Add FAQ content under data/faq.md.", summary_key="template_validation_data_found_file" if exists else "template_validation_data_missing_file", summary_args=(("relative", "data/faq.md"),), fix_key="template_validation_data_faq_fix"))
    if template_type == "restaurant-ordering":
        exists = (root / "data" / "menu.yaml").exists() and (root / "data" / "policies.md").exists()
        items.append(TemplateValidationItem("sample data", "PASS" if exists else "FAIL", "Found menu and policy data." if exists else "Missing menu or policy data.", "Add data/menu.yaml and data/policies.md.", summary_key="template_validation_data_menu_data_found" if exists else "template_validation_data_menu_data_missing", fix_key="template_validation_data_menu_data_fix"))

    secret_hits = _secret_hits(root)
    if secret_hits:
        items.append(TemplateValidationItem("secret scan", "WARN", "Suspicious secret-like text found in: {0}".format(", ".join(secret_hits[:5])), "Remove real keys/tokens before sharing or committing.", summary_key="template_validation_data_secrets_found", summary_args=(("files", ", ".join(secret_hits[:5])),), fix_key="template_validation_data_secrets_fix"))
    else:
        items.append(TemplateValidationItem("secret scan", "PASS", "No obvious secrets found in text files.", summary_key="template_validation_data_secrets_none"))

    return TemplateValidationReport(path=root, template_type=template_type, items=items)


def _smoke_commands(template_type: str) -> list[tuple[str, list[str]]]:
    python = sys.executable
    if template_type in {"customer-service", "restaurant-ordering"}:
        return [
            ("app help", [python, "app.py", "--help"]),
            ("app dry-run", [python, "app.py", "--dry-run"]),
            ("app config", [python, "app.py", "--check-config"]),
        ]
    if template_type == "local-doc-qa":
        return [
            ("ingest help", [python, "ingest.py", "--help"]),
            ("query help", [python, "query.py", "--help"]),
            ("query dry-run", [python, "query.py", "--dry-run"]),
            ("query config", [python, "query.py", "--check-config"]),
        ]
    return []


def _command_display(command: list[str]) -> str:
    parts = ["python" if index == 0 else part for index, part in enumerate(command)]
    return " ".join(parts)


def smoke_test_template_project(path: str, timeout: float = 5.0) -> TemplateSmokeReport:
    root = Path(path).expanduser()
    if not root.exists():
        return TemplateSmokeReport(
            path=root,
            template_type="missing",
            items=[TemplateSmokeItem("project directory", "FAIL", [], "Directory does not exist.", fix="Create a template project first.", summary_key="template_validation_data_dir_missing", fix_key="template_validation_data_dir_missing_fix")],
        )
    if not root.is_dir():
        return TemplateSmokeReport(
            path=root,
            template_type="invalid",
            items=[TemplateSmokeItem("project directory", "FAIL", [], "Path is not a directory.", fix="Pass the generated template directory.", summary_key="template_validation_data_not_directory", fix_key="template_validation_data_not_directory_fix")],
        )
    template_type = _detect_template_type(root)
    commands = _smoke_commands(template_type)
    if not commands:
        return TemplateSmokeReport(
            path=root,
            template_type=template_type,
            items=[TemplateSmokeItem("template type", "FAIL", [], "Template type is not supported for smoke tests.", fix="Use customer-service, restaurant-ordering, or local-doc-qa.", summary_key="template_validation_data_smoke_unsupported_type", fix_key="template_validation_data_smoke_unsupported_type_fix")],
        )

    items: list[TemplateSmokeItem] = []
    for name, command in commands:
        entrypoint = root / command[1]
        if not entrypoint.exists():
            items.append(
                TemplateSmokeItem(
                    name=name,
                    status="FAIL",
                    command=command,
                    summary="Missing {0}.".format(command[1]),
                    fix="Regenerate the template or restore {0}.".format(command[1]),
                    summary_key="template_validation_data_missing_file",
                    summary_args=(("relative", command[1]),),
                    fix_key="template_validation_data_smoke_restore_fix",
                    fix_args=(("file", command[1]),),
                )
            )
            continue
        try:
            completed = subprocess.run(
                command,
                cwd=root,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            items.append(
                TemplateSmokeItem(
                    name=name,
                    status="FAIL",
                    command=command,
                    summary="Command timed out after {0:g}s.".format(timeout),
                    fix="Check for blocking input or long-running endpoint calls.",
                    summary_key="template_validation_data_smoke_timeout",
                    summary_args=(("timeout", timeout),),
                    fix_key="template_validation_data_smoke_timeout_fix",
                )
            )
            continue
        output = (completed.stdout + "\n" + completed.stderr).strip()
        if completed.returncode == 0:
            items.append(
                TemplateSmokeItem(
                    name=name,
                    status="PASS",
                    command=command,
                    summary="Command completed without contacting an endpoint.",
                    output=output[:600],
                    summary_key="template_validation_data_smoke_completed",
                )
            )
        else:
            items.append(
                TemplateSmokeItem(
                    name=name,
                    status="FAIL",
                    command=command,
                    summary="Command exited with code {0}.".format(completed.returncode),
                    output=output[:600],
                    fix="Run the command manually from the template directory and inspect the error.",
                    summary_key="template_validation_data_smoke_exit_code",
                    summary_args=(("code", completed.returncode),),
                    fix_key="template_validation_data_smoke_exit_fix",
                )
            )
    return TemplateSmokeReport(path=root, template_type=template_type, items=items)


def _summary_text(item, language: str) -> str:
    return translate_message(item.summary_key, language, dict(item.summary_args), fallback=item.summary)


def _fix_text(item, language: str) -> str:
    return translate_message(item.fix_key, language, dict(item.fix_args), fallback=item.fix)


def render_template_smoke_test(report: TemplateSmokeReport, language: str = "auto") -> str:
    lines = [
        t("template_smoke_title", language),
        "=" * 57,
        t("template_validation_path", language, path=report.path),
        t("template_validation_detected", language, template_type=report.template_type),
        t("template_validation_overall_status", language, status=report.status),
        t("template_validation_readiness", language, score=report.readiness_score),
        "",
        t("template_smoke_safe_commands", language),
    ]
    for item in report.items:
        command = _command_display(item.command) if item.command else "n/a"
        lines.append("  {0:<16} {1:<4} {2}".format(item.name, item.status, _summary_text(item, language)))
        lines.append(t("template_smoke_command", language, command=command))
    fixes = [item for item in report.items if item.status in {"WARN", "FAIL"} and item.fix]
    lines.extend(["", t("template_validation_top_fixes", language)])
    if fixes:
        for index, item in enumerate(fixes[:3], start=1):
            lines.append(t("template_validation_fix_line", language, index=index, name=item.name, fix=_fix_text(item, language)))
    else:
        lines.append(t("template_smoke_no_fixes", language))
    lines.extend([
        "",
        t("template_smoke_next_steps", language),
        "  1. Run inferdoctor template validate {0}".format(report.path),
        "  2. Edit .env or config.yaml for your local endpoint.",
        "  3. Run the generated app when your endpoint is ready.",
        "",
        t("template_smoke_readonly_note", language),
    ])
    return "\n".join(lines)


def render_template_validation(report: TemplateValidationReport, language: str = "auto") -> str:
    lines = [
        t("template_validation_title", language),
        "=" * 57,
        t("template_validation_path", language, path=report.path),
        t("template_validation_detected", language, template_type=report.template_type),
        t("template_validation_overall_status", language, status=report.status),
        t("template_validation_readiness", language, score=report.readiness_score),
        "",
        t("template_validation_checks", language),
    ]
    for item in report.items:
        lines.append("  {0:<18} {1:<4} {2}".format(item.name, item.status, _summary_text(item, language)))
    fixes = [item for item in report.items if item.status in {"WARN", "FAIL"} and item.fix]
    lines.extend(["", t("template_validation_top_fixes", language)])
    if fixes:
        for index, item in enumerate(fixes[:3], start=1):
            lines.append(t("template_validation_fix_line", language, index=index, name=item.name, fix=_fix_text(item, language)))
    else:
        lines.append(t("template_validation_no_fixes", language))
    if report.template_type in {"customer-service", "restaurant-ordering"}:
        next_commands = [
            "python app.py --dry-run",
            "python app.py --check-config",
            "inferdoctor template smoke-test {0}".format(report.path),
        ]
    elif report.template_type == "local-doc-qa":
        next_commands = [
            "python ingest.py --help",
            "python query.py --dry-run",
            "python query.py --check-config",
            "inferdoctor template smoke-test {0}".format(report.path),
        ]
    else:
        next_commands = ["inferdoctor template list"]
    lines.extend([
        "",
        t("template_validation_next_commands", language),
        "  cd {0}".format(report.path),
    ])
    lines.extend("  {0}".format(command) for command in next_commands)
    lines.extend([
        "",
        t("template_validation_supported_layouts", language),
        t("template_validation_readonly_note", language),
    ])
    return "\n".join(lines)
