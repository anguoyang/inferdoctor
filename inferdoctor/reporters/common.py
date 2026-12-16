from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable

from inferdoctor import __version__
from inferdoctor.core.models import CheckResult, MessageText
from inferdoctor.i18n import translate_message


def localized_text(text: str, msg: MessageText | None, language: str) -> str:
    """Resolve one data-layer text for display; English original on fallback."""
    if msg is None:
        return text
    return translate_message(msg.code, language, msg.args, fallback=text)


def localized_summary(result: CheckResult, language: str) -> str:
    return localized_text(result.summary, result.summary_msg, language)


def localized_items(
    texts: list[str], msgs: list[MessageText | None], language: str
) -> list[str]:
    return [
        localized_text(text, msgs[index] if index < len(msgs) else None, language)
        for index, text in enumerate(texts)
    ]


def localized_details(result: CheckResult, language: str) -> list[str]:
    return localized_items(result.details, result.detail_msgs, language)


def localized_suggestions(result: CheckResult, language: str) -> list[str]:
    return localized_items(result.suggestions, result.suggestion_msgs, language)


def report_document(results: Iterable[CheckResult]) -> Dict[str, Any]:
    return {
        "tool": "InferDoctor",
        "version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "results": [result.to_dict() for result in results],
    }
