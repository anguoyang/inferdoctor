from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Status(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    SKIP = "skip"


@dataclass(frozen=True)
class MessageText:
    """Stable message code + interpolation args for an authored text.

    The English text stays in the sibling plain-text field (language-neutral
    JSON); renderers resolve ``code`` through the translation table for
    console/markdown output and fall back to the English text when the code
    is unknown. ``args`` values are data (URLs, counts, service labels) and
    are never translated themselves.
    """

    code: str
    args: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "args": dict(self.args)}


@dataclass
class CheckResult:
    name: str
    status: Status
    summary: str
    details: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    raw_data: Dict[str, Any] = field(default_factory=dict)
    summary_msg: Optional[MessageText] = None
    detail_msgs: List[Optional[MessageText]] = field(default_factory=list)
    suggestion_msgs: List[Optional[MessageText]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "status": self.status.value,
            "summary": self.summary,
            "details": self.details,
            "suggestions": self.suggestions,
            "raw_data": self.raw_data,
        }
        if self.summary_msg is not None:
            data["summary_msg"] = self.summary_msg.to_dict()
        if any(msg is not None for msg in self.detail_msgs):
            data["detail_msgs"] = [
                msg.to_dict() if msg is not None else None
                for msg in self.detail_msgs
            ]
        if any(msg is not None for msg in self.suggestion_msgs):
            data["suggestion_msgs"] = [
                msg.to_dict() if msg is not None else None
                for msg in self.suggestion_msgs
            ]
        return data
