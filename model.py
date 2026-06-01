from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class SafetyTag(str, Enum):
    SAFE_TO_DELETE = "safe"
    REGENERABLE = "regenerable"
    SYSTEM_CRITICAL = "critical"


@dataclass
class Entry:
    path: str
    label: str
    bytes: int
    details: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "label": self.label,
            "bytes": self.bytes,
            "details": self.details,
        }


@dataclass
class Domain:
    id: str
    name: str
    category: str
    total_bytes: int
    safety: SafetyTag
    description: str
    entries: List[Entry] = field(default_factory=list)
    cleanup_command: Optional[str] = None
    cleanup_impact: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "total_bytes": self.total_bytes,
            "safety": self.safety.value,
            "description": self.description,
            "entries": [e.to_dict() for e in self.entries],
            "cleanup_command": self.cleanup_command,
            "cleanup_impact": self.cleanup_impact,
        }


@dataclass
class StorageModel:
    scan_time: datetime
    total_bytes: int
    domains: List[Domain] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "scan_time": self.scan_time.isoformat(),
            "total_bytes": self.total_bytes,
            "domains": [d.to_dict() for d in self.domains],
        }
