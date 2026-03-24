"""
监管标准数据模型
定义卫健委、医保局等监管标准的核心数据结构
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class StandardSource(str, Enum):
    """标准来源枚举"""
    NHC = "nhc"  # 卫健委
    NHSA = "nhsa"  # 医保局
    OTHER = "other"


class ConflictType(str, Enum):
    """冲突类型枚举"""
    DIRECT_CONTRADICTION = "direct_contradiction"  # 直接矛盾
    CALIBER_INCONSISTENCY = "caliber_inconsistency"  # 口径不一致
    THRESHOLD_MISMATCH = "threshold_mismatch"  # 阈值不匹配
    CONDITION_CONFLICT = "condition_conflict"  # 条件冲突
    SEMANTIC_OVERLAP = "semantic_overlap"  # 语义重叠


class Severity(str, Enum):
    """严重程度枚举"""
    CRITICAL = "critical"  # 严重
    WARNING = "warning"  # 警告
    INFO = "info"  # 提示


@dataclass
class Clause:
    """条款模型"""
    id: str
    standard_id: str
    code: str
    title: str
    content: str
    keywords: list[str] = field(default_factory=list)
    thresholds: dict[str, any] = field(default_factory=dict)
    conflict_potential: bool = False

    def __repr__(self) -> str:
        return f"Clause(id={self.id}, code={self.code}, title={self.title})"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "standard_id": self.standard_id,
            "code": self.code,
            "title": self.title,
            "content": self.content,
            "keywords": self.keywords,
            "thresholds": self.thresholds,
            "conflict_potential": self.conflict_potential,
        }


@dataclass
class Standard:
    """监管标准模型"""
    id: str
    name: str
    source: StandardSource
    version: str
    clauses: list[Clause] = field(default_factory=list)
    last_modified: str = ""  # ISO格式时间戳，如 "2026-03-25T10:30:00"

    def __repr__(self) -> str:
        return f"Standard(id={self.id}, name={self.name}, source={self.source.value}, version={self.version}, clauses_count={len(self.clauses)})"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "source": self.source.value,
            "version": self.version,
            "clauses": [c.to_dict() for c in self.clauses],
            "last_modified": self.last_modified,
        }


@dataclass
class Conflict:
    """冲突模型"""
    id: str
    clause_a: Clause
    clause_b: Clause
    conflict_type: ConflictType
    severity: Severity
    description: str
    recommendation: str = ""

    def __repr__(self) -> str:
        return f"Conflict(id={self.id}, type={self.conflict_type.value}, severity={self.severity.value}, clause_a={self.clause_a.code}, clause_b={self.clause_b.code})"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "clause_a": self.clause_a.to_dict(),
            "clause_b": self.clause_b.to_dict(),
            "conflict_type": self.conflict_type.value,
            "severity": self.severity.value,
            "description": self.description,
            "recommendation": self.recommendation,
        }


@dataclass
class TensionMap:
    """张力地图模型"""
    conflicts: list[Conflict] = field(default_factory=list)
    summary: dict[str, any] = field(default_factory=dict)
    source_files: list[str] = field(default_factory=list)

    def __repr__(self) -> str:
        return f"TensionMap(conflicts_count={len(self.conflicts)}, sources={self.source_files})"

    def to_dict(self) -> dict:
        return {
            "conflicts": [c.to_dict() for c in self.conflicts],
            "summary": self.summary,
            "source_files": self.source_files,
        }

    def add_conflict(self, conflict: Conflict) -> None:
        """添加冲突到张力地图"""
        self.conflicts.append(conflict)

    def get_conflicts_by_type(self, conflict_type: ConflictType) -> list[Conflict]:
        """按类型获取冲突"""
        return [c for c in self.conflicts if c.conflict_type == conflict_type]

    def get_conflicts_by_severity(self, severity: Severity) -> list[Conflict]:
        """按严重程度获取冲突"""
        return [c for c in self.conflicts if c.severity == severity]

    def merge_delta(self, delta_map: "TensionMap") -> "TensionMap":
        """
        将增量冲突合并到当前张力地图

        Args:
            delta_map: 增量分析得到的张力地图

        Returns:
            TensionMap: 合并后的新张力地图（不影响原对象）
        """
        # 获取当前冲突ID集合
        existing_keys = set()
        for c in self.conflicts:
            key = frozenset([c.clause_a.id, c.clause_b.id])
            existing_keys.add(key)

        # 只添加新增的冲突
        new_conflicts = list(self.conflicts)
        for conflict in delta_map.conflicts:
            key = frozenset([conflict.clause_a.id, conflict.clause_b.id])
            if key not in existing_keys:
                new_conflicts.append(conflict)

        # 合并摘要
        merged_summary = dict(self.summary)
        if delta_map.summary:
            for key in ['total_conflicts', 'by_type', 'by_severity']:
                if key in delta_map.summary:
                    if key == 'total_conflicts':
                        merged_summary[key] = len(new_conflicts)
                    elif key in merged_summary and isinstance(merged_summary[key], dict):
                        for sub_key, val in delta_map.summary[key].items():
                            merged_summary[key][sub_key] = merged_summary[key].get(sub_key, 0) + val

        # 合并来源文件
        merged_sources = list(set(self.source_files + delta_map.source_files))

        return TensionMap(
            conflicts=new_conflicts,
            summary=merged_summary,
            source_files=merged_sources,
        )

    def get_conflict_keys(self) -> set:
        """获取所有冲突的键集合，用于去重"""
        return {frozenset([c.clause_a.id, c.clause_b.id]) for c in self.conflicts}
