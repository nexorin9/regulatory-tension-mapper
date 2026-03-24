"""
regulatory-tension-mapper 核心模块
"""
from .models import (
    StandardSource,
    ConflictType,
    Severity,
    Clause,
    Standard,
    Conflict,
    TensionMap,
)
from .conflict_detector import ConflictDetector, detect_conflicts
from .llm_explainer import LLMExplainer, ConflictExplanation, LLMConfig, explain_conflicts
from .visualizer import TensionVisualizer
from .strategy_advisor import (
    Priority,
    ComplianceCostCategory,
    DepartmentImpact,
    ComplianceCost,
    StrategicRecommendation,
    ExecutiveSummary,
    StrategyAdvisor,
    generate_strategic_advice,
)

__all__ = [
    "StandardSource",
    "ConflictType",
    "Severity",
    "Clause",
    "Standard",
    "Conflict",
    "TensionMap",
    "ConflictDetector",
    "detect_conflicts",
    "LLMExplainer",
    "ConflictExplanation",
    "LLMConfig",
    "explain_conflicts",
    "TensionVisualizer",
    "Priority",
    "ComplianceCostCategory",
    "DepartmentImpact",
    "ComplianceCost",
    "StrategicRecommendation",
    "ExecutiveSummary",
    "StrategyAdvisor",
    "generate_strategic_advice",
]
