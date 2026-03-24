"""
冲突检测引擎
检测卫健委与医保局标准之间的矛盾、冲突和口径不一致
"""
import hashlib
import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .models import (
    Clause,
    Conflict,
    ConflictType,
    Severity,
    Standard,
    StandardSource,
    TensionMap,
)


class DeltaType(str, Enum):
    """变更类型枚举"""
    CLAUSE_ADDED = "clause_added"  # 条款新增
    CLAUSE_REMOVED = "clause_removed"  # 条款移除
    CLAUSE_MODIFIED = "clause_modified"  # 条款修改
    NEW_CONFLICT = "new_conflict"  # 新增冲突


@dataclass
class ClauseChange:
    """条款变更记录"""
    change_type: DeltaType
    clause: Clause
    old_clause: Optional[Clause] = None


@dataclass
class DeltaResult:
    """增量分析结果"""
    baseline_map: TensionMap
    current_map: TensionMap
    delta_map: TensionMap
    clause_changes: list[ClauseChange]
    new_conflict_count: int
    removed_conflict_count: int

    def get_summary(self) -> dict:
        return {
            "new_conflicts": self.new_conflict_count,
            "removed_conflicts": self.removed_conflict_count,
            "clauses_added": sum(1 for c in self.clause_changes if c.change_type == DeltaType.CLAUSE_ADDED),
            "clauses_removed": sum(1 for c in self.clause_changes if c.change_type == DeltaType.CLAUSE_REMOVED),
            "clauses_modified": sum(1 for c in self.clause_changes if c.change_type == DeltaType.CLAUSE_MODIFIED),
        }


class ConflictDetector:
    """冲突检测器"""

    # 主题相关性关键词组（同一主题的条款才可能产生真正的冲突）
    TOPIC_KEYWORDS = {
        '抗菌药物': ['抗菌药物', '抗生素', '抗感染', 'DDDs', '使用强度', '药敏', '碳青霉烯', '替加环素', '特殊使用级'],
        '住院管理': ['住院', '平均住院日', '再入院', '分解住院', '出院', '长期住院'],
        '单病种': ['单病种', '临床路径', '入组率', '变异率', 'DRG', 'DIP', '分组'],
        '诊断操作': ['诊断', '手术', '操作', '胆囊', '冠脉', '支架', '手术指征', '主诊断', '主手术'],
        '收费合规': ['收费', '分解收费', '重复收费', '自立项目', '物价', '计费'],
        '病历管理': ['病历', '入院记录', '病程记录', '死亡记录', '完成时限'],
        '会诊管理': ['会诊', '疑难病例', '多学科会诊', '急会诊', '普通会诊'],
        '输血': ['输血', '适应证', '血制品', '白蛋白', '丙种球蛋白'],
        '检查互认': ['检查', '检验', '互认', '复查', '重复检查'],
    }

    # 口径不一致字段映射表：卫健委字段名 ↔ 医保局字段名
    # 当两套标准使用不同指标描述同一概念时，建立映射关系
    CALIBER_MAPPING = {
        # 抗菌药物相关
        ('使用强度', 'DDDs', '抗菌药物使用强度'): ('费用占比', '药占比', '抗菌药物费用', '抗菌药物占比'),
        # 住院相关
        ('平均住院日', '住院天数控制'): ('单次住院天数', '住院天数上限', '长期住院'),
        # 药占比相关
        ('药占比', '药品比例'): ('限定支付', '适应证控制'),
        # 检查相关
        ('检查互认', '重复检查'): ('复查', '检验结果'),
    }

    # 同类概念关键词组（用于跨标准识别同一概念的不同表达）
    CONCEPT_GROUPS = {
        '抗菌药物指标': {
            'nhc': ['使用强度', 'DDDs', '抗菌药物使用强度', '抗菌药物使用率', '每百人天'],
            'nhsa': ['费用占比', '药占比', '抗菌药物费用', '抗菌药物占比', '抗菌药物支出'],
        },
        '住院管理指标': {
            'nhc': ['平均住院日', '住院天数控制', '住院管理'],
            'nhsa': ['单次住院天数', '住院天数上限', '30天', '异常审核'],
        },
        '计费合规指标': {
            'nhc': ['分解收费', '重复收费', '自立项目', '计费规范'],
            'nhsa': ['分解收费', '重复收费', '自立项目', '物价收费'],
        },
        '诊断操作指标': {
            'nhc': ['主诊断', '手术操作', '诊断规范', '匹配'],
            'nhsa': ['诊断操作匹配', '手术指征', '分组规则'],
        },
    }

    # 否定词列表（用于识别禁止性条款）
    NEGATION_WORDS = ['禁止', '不得', '严禁', '必须不', '不应', '不准', '不允许']

    def __init__(self):
        """初始化冲突检测器"""
        self._conflict_id_counter = 0
        self._detection_cache: dict[str, TensionMap] = {}  # 检测结果缓存

    def _generate_conflict_id(self) -> str:
        """生成唯一冲突ID"""
        self._conflict_id_counter += 1
        return f"conflict_{self._conflict_id_counter:04d}"

    def _get_topic(self, clause: Clause) -> Optional[str]:
        """判断条款的主题分类"""
        content = clause.content.lower()
        for topic, keywords in self.TOPIC_KEYWORDS.items():
            if any(k.lower() in content for k in keywords):
                return topic
        return None

    def _are_topically_related(self, clause_a: Clause, clause_b: Clause) -> bool:
        """判断两个条款是否在讨论相关主题"""
        topic_a = self._get_topic(clause_a)
        topic_b = self._get_topic(clause_b)

        if topic_a and topic_b:
            # 同一主题直接相关
            if topic_a == topic_b:
                return True
            # 不同主题但可能相关
            related_topics = {
                '抗菌药物': ['单病种', '住院管理'],
                '住院管理': ['单病种', '收费合规', '抗菌药物'],
                '单病种': ['诊断操作', '抗菌药物'],
                '诊断操作': ['单病种', '收费合规'],
                '收费合规': ['诊断操作', '住院管理'],
            }
            if topic_b in related_topics.get(topic_a, []):
                return True
            if topic_a in related_topics.get(topic_b, []):
                return True
        return False

    def detect_all(self, standards: list[Standard]) -> TensionMap:
        """
        综合检测所有类型的冲突

        Args:
            standards: 标准列表

        Returns:
            TensionMap: 包含所有检测到的冲突的张力地图
        """
        # 分离卫健委和医保局标准
        nhc_standards = [s for s in standards if s.source == StandardSource.NHC]
        nhsa_standards = [s for s in standards if s.source == StandardSource.NHSA]

        conflicts = []

        # 两两比对卫健委和医保局标准
        for nhc_std in nhc_standards:
            for nhsa_std in nhsa_standards:
                # 检测阈值冲突
                conflicts.extend(self.detect_threshold_conflicts(nhc_std, nhsa_std))
                # 检测口径不一致（跨标准字段对齐）
                conflicts.extend(self.detect_cross_references(nhc_std, nhsa_std))
                # 检测语义冲突
                conflicts.extend(self.detect_semantic_conflicts(nhc_std, nhsa_std))
                # 检测跨标准口径不一致（使用不同指标衡量同一概念）
                conflicts.extend(self.detect_caliber_mismatches(nhc_std, nhsa_std))

        # 去重（基于条款对和冲突类型）
        unique_conflicts = self._deduplicate_conflicts(conflicts)

        # 生成摘要
        summary = self._generate_summary(unique_conflicts, standards)

        # 构建张力地图
        source_files = []
        for std in standards:
            source_files.append(f"{std.source.value}:{std.id}")

        tension_map = TensionMap(
            conflicts=unique_conflicts,
            summary=summary,
            source_files=source_files,
        )

        return tension_map

    def detect_delta(
        self,
        baseline_standards: list[Standard],
        current_standards: list[Standard],
    ) -> DeltaResult:
        """
        对比两个版本的同标准，检测变化点

        Args:
            baseline_standards: 基线版本标准列表
            current_standards: 当前版本标准列表

        Returns:
            DeltaResult: 增量分析结果
        """
        # 分别检测基线和当前的冲突
        baseline_map = self.detect_all(baseline_standards)
        current_map = self.detect_all(current_standards)

        # 检测条款变更
        clause_changes = self._detect_clause_changes(baseline_standards, current_standards)

        # 获取基线冲突键集合
        baseline_keys = baseline_map.get_conflict_keys()

        # 找出新增冲突
        new_conflicts = []
        for conflict in current_map.conflicts:
            key = frozenset([conflict.clause_a.id, conflict.clause_b.id])
            if key not in baseline_keys:
                new_conflicts.append(conflict)

        # 找出移除的冲突（基线有，当前没有）
        removed_keys = baseline_keys - current_map.get_conflict_keys()
        removed_conflict_count = len(removed_keys)

        # 构建增量冲突地图
        delta_map = TensionMap(
            conflicts=new_conflicts,
            summary={
                "total_conflicts": len(new_conflicts),
                "is_incremental": True,
            },
            source_files=current_map.source_files + ["incremental_delta"],
        )

        return DeltaResult(
            baseline_map=baseline_map,
            current_map=current_map,
            delta_map=delta_map,
            clause_changes=clause_changes,
            new_conflict_count=len(new_conflicts),
            removed_conflict_count=removed_conflict_count,
        )

    def _detect_clause_changes(
        self,
        baseline_standards: list[Standard],
        current_standards: list[Standard],
    ) -> list[ClauseChange]:
        """检测条款变更"""
        changes = []

        # 按source分组构建标准字典
        baseline_by_id = {std.id: std for std in baseline_standards}
        current_by_id = {std.id: std for std in current_standards}

        all_ids = set(baseline_by_id.keys()) | set(current_by_id.keys())

        for std_id in all_ids:
            baseline_std = baseline_by_id.get(std_id)
            current_std = current_by_id.get(std_id)

            if baseline_std and not current_std:
                # 标准被移除
                for clause in baseline_std.clauses:
                    changes.append(ClauseChange(
                        change_type=DeltaType.CLAUSE_REMOVED,
                        clause=clause,
                        old_clause=clause,
                    ))
            elif not baseline_std and current_std:
                # 标准新增
                for clause in current_std.clauses:
                    changes.append(ClauseChange(
                        change_type=DeltaType.CLAUSE_ADDED,
                        clause=clause,
                    ))
            elif baseline_std and current_std:
                # 标准存在，比较条款
                baseline_clauses = {c.id: c for c in baseline_std.clauses}
                current_clauses = {c.id: c for c in current_std.clauses}

                all_clause_ids = set(baseline_clauses.keys()) | set(current_clauses.keys())

                for clause_id in all_clause_ids:
                    old_clause = baseline_clauses.get(clause_id)
                    new_clause = current_clauses.get(clause_id)

                    if old_clause and not new_clause:
                        changes.append(ClauseChange(
                            change_type=DeltaType.CLAUSE_REMOVED,
                            clause=old_clause,
                            old_clause=old_clause,
                        ))
                    elif not old_clause and new_clause:
                        changes.append(ClauseChange(
                            change_type=DeltaType.CLAUSE_ADDED,
                            clause=new_clause,
                        ))
                    elif old_clause and new_clause:
                        # 检查是否修改
                        if old_clause.content != new_clause.content or \
                           old_clause.title != new_clause.title:
                            changes.append(ClauseChange(
                                change_type=DeltaType.CLAUSE_MODIFIED,
                                clause=new_clause,
                                old_clause=old_clause,
                            ))

        return changes

    def detect_keyword_conflicts(
        self, standard_a: Standard, standard_b: Standard
    ) -> list[Conflict]:
        """
        检测关键词层面的互斥冲突

        Args:
            standard_a: 标准A
            standard_b: 标准B

        Returns:
            list[Conflict]: 检测到的冲突列表
        """
        conflicts = []

        for clause_a in standard_a.clauses:
            for clause_b in standard_b.clauses:
                conflict = self._check_keyword_conflict(clause_a, clause_b)
                if conflict:
                    conflicts.append(conflict)

        return conflicts

    def _check_keyword_conflict(self, clause_a: Clause, clause_b: Clause) -> Optional[Conflict]:
        """检查两条款之间是否存在关键词冲突"""
        # 先检查主题是否相关
        if not self._are_topically_related(clause_a, clause_b):
            return None

        content_a = clause_a.content
        content_a_lower = content_a.lower()

        # 检查一方有否定词，一方有相关操作
        a_has_negation = any(w in content_a_lower for w in self.NEGATION_WORDS)

        # 找到共享关键词
        shared_keywords = self._find_shared_keywords(clause_a, clause_b)

        # 如果A有否定词，B有相关操作且共享关键词
        if a_has_negation and shared_keywords:
            return self._create_conflict(
                clause_a,
                clause_b,
                ConflictType.DIRECT_CONTRADICTION,
                Severity.CRITICAL,
                "条款A含否定性表述，条款B涉及相关操作",
                "请确认操作的合规性，可能存在直接矛盾",
            )

        return None

    def detect_threshold_conflicts(
        self, standard_a: Standard, standard_b: Standard
    ) -> list[Conflict]:
        """
        检测阈值层面的冲突

        Args:
            standard_a: 标准A（卫健委）
            standard_b: 标准B（医保局）

        Returns:
            list[Conflict]: 检测到的冲突列表
        """
        conflicts = []

        for clause_a in standard_a.clauses:
            for clause_b in standard_b.clauses:
                conflict = self._check_threshold_conflict(clause_a, clause_b)
                if conflict:
                    conflicts.append(conflict)

        return conflicts

    def _check_threshold_conflict(self, clause_a: Clause, clause_b: Clause) -> Optional[Conflict]:
        """检查两条款之间是否存在阈值冲突"""
        # 必须主题相关
        if not self._are_topically_related(clause_a, clause_b):
            return None

        content_a = clause_a.content
        content_b = clause_b.content

        # 住院天数相关冲突
        if any(k in content_a for k in ['住院天数', '平均住院日']) and any(
            k in content_b for k in ['住院天数', '30天', '异常审核']
        ):
            nhc_days = self._extract_days_threshold(content_a)
            nhsa_days = self._extract_days_threshold(content_b)

            if nhc_days and nhsa_days:
                if '平均住院日' in content_a and nhsa_days > nhc_days:
                    return self._create_conflict(
                        clause_a,
                        clause_b,
                        ConflictType.THRESHOLD_MISMATCH,
                        Severity.WARNING,
                        f"卫健委要求平均住院日控制目标为{nhc_days}天，"
                        f"医保将单次住院超过{nhsa_days}天作为异常审核标准，两者关注点不同但可能产生管理压力",
                        "建议：严格控制平均住院日，避免触发医保异常审核",
                    )

        # 抗菌药物相关
        if any(k in content_a for k in ['抗菌药物', 'DDDs', '使用强度']) and any(
            k in content_b for k in ['药敏', '细菌培养', '抗菌药物']
        ):
            if '特殊使用级' in content_a or '碳青霉烯' in content_b or '替加环素' in content_b:
                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.CALIBER_INCONSISTENCY,
                    Severity.INFO,
                    "卫健委关注抗菌药物使用强度（DDDs）指标，"
                    "医保要求特殊级抗菌药物需提供药敏结果方可支付，关注点不同",
                    "建议：使用特殊级抗菌药物时，确保取得药敏结果并详细记录，以满足医保审核要求",
                )

        return None

    def _extract_days_threshold(self, content: str) -> Optional[int]:
        """从内容中提取天数阈值"""
        patterns = [
            r'不超过\s*(\d+)\s*天',
            r'超过\s*(\d+)\s*天',
            r'控制.*?(\d+)\s*天',
            r'(\d+)\s*天以内',
            r'(\d+)\s*天内',
        ]
        for pattern in patterns:
            match = re.search(pattern, content)
            if match:
                return int(match.group(1))
        return None

    def detect_semantic_conflicts(
        self, standard_a: Standard, standard_b: Standard
    ) -> list[Conflict]:
        """
        检测语义层面的矛盾

        Args:
            standard_a: 标准A
            standard_b: 标准B

        Returns:
            list[Conflict]: 检测到的冲突列表
        """
        conflicts = []

        for clause_a in standard_a.clauses:
            for clause_b in standard_b.clauses:
                conflict = self._check_semantic_conflict(clause_a, clause_b)
                if conflict:
                    conflicts.append(conflict)

        return conflicts

    def _check_semantic_conflict(self, clause_a: Clause, clause_b: Clause) -> Optional[Conflict]:
        """检查两条款之间是否存在语义冲突"""
        # 必须主题相关
        if not self._are_topically_related(clause_a, clause_b):
            return None

        content_a = clause_a.content
        content_b = clause_b.content

        # DRG分组 vs 临床路径
        if any(k in content_a for k in ['DRG', 'DIP', '分组']) and any(
            k in content_b for k in ['临床路径', '单病种', '入组率']
        ):
            return self._create_conflict(
                clause_a,
                clause_b,
                ConflictType.SEMANTIC_OVERLAP,
                Severity.WARNING,
                "DRG/DIP分组规则与单病种临床路径管理目标不完全一致，"
                "可能存在入组患者需要同时满足两套标准的情况",
                "建议：在执行临床路径时，注意DRG分组的合规性要求",
            )

        # 诊断与操作匹配
        if any(k in content_a for k in ['诊断', '手术指征']) and any(
            k in content_b for k in ['诊断', '操作', '匹配', '胆囊', '冠脉']
        ):
            return self._create_conflict(
                clause_a,
                clause_b,
                ConflictType.DIRECT_CONTRADICTION,
                Severity.CRITICAL,
                "诊断与操作的匹配要求可能在不同标准中有不同表述，"
                "需确保主诊断与手术操作的一致性",
                "建议：严格核对诊断与操作的匹配性，避免因不匹配导致医保拒付",
            )

        # 分解住院 vs 住院管理（只有住院管理相关的条款才与分解住院有张力）
        if ('分解住院' in content_b) and ('7天' in content_b):
            topic_a = self._get_topic(clause_a)
            if topic_a == '住院管理' or '平均住院日' in content_a or '住院' in content_a:
                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.THRESHOLD_MISMATCH,
                    Severity.INFO,
                    "医保规定7天内因同一疾病再入院视为分解住院，"
                    "与卫健委缩短住院天数的管理目标存在潜在张力",
                    "建议：在控制住院天数的同时，注意评估患者出院风险，避免短期内再入院",
                )

        return None

    def detect_cross_references(
        self, standard_a: Standard, standard_b: Standard
    ) -> list[Conflict]:
        """
        检测两标准对同一概念的不同定义（口径不一致）

        Args:
            standard_a: 标准A
            standard_b: 标准B

        Returns:
            list[Conflict]: 检测到的冲突列表
        """
        conflicts = []

        for clause_a in standard_a.clauses:
            for clause_b in standard_b.clauses:
                conflict = self._check_cross_reference(clause_a, clause_b)
                if conflict:
                    conflicts.append(conflict)

        return conflicts

    def detect_caliber_mismatches(
        self, standard_a: Standard, standard_b: Standard
    ) -> list[Conflict]:
        """
        检测两标准间口径不一致（同一概念使用不同指标衡量）

        Args:
            standard_a: 标准A（通常为卫健委）
            standard_b: 标准B（通常为医保局）

        Returns:
            list[Conflict]: 检测到的口径不一致列表
        """
        conflicts = []

        for clause_a in standard_a.clauses:
            for clause_b in standard_b.clauses:
                conflict = self._check_caliber_mismatch(clause_a, clause_b)
                if conflict:
                    conflicts.append(conflict)

        return conflicts

    def _check_caliber_mismatch(self, clause_a: Clause, clause_b: Clause) -> Optional[Conflict]:
        """检查两条款之间是否存在口径不一致"""
        # 必须主题相关
        if not self._are_topically_related(clause_a, clause_b):
            return None

        content_a = clause_a.content
        content_b = clause_b.content

        # 抗菌药物使用强度 vs 抗菌药物费用占比
        if self._match_concept_group(clause_a, clause_b, '抗菌药物指标'):
            # 检查是否一个是使用强度型，一个是费用占比型
            a_is_intensity = any(k in content_a for k in ['使用强度', 'DDDs', '百人天'])
            b_is_cost_ratio = any(k in content_b for k in ['费用占比', '药占比', '抗菌药物费用', '支出'])

            if a_is_intensity and b_is_cost_ratio:
                # 尝试提取阈值
                threshold_a = self._extract_ddds_threshold(content_a)
                threshold_b = self._extract_percentage_threshold(content_b)

                description = "卫健委以'抗菌药物使用强度（DDDs/百人天）'作为管理指标，"
                description += "医保局以'抗菌药物费用占比'作为审核维度，两者口径不同"

                if threshold_a and threshold_b:
                    description += f"（卫健委目标≤{threshold_a}DDDs/百人天，医保关注费用占比{threshold_b}%）"

                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.CALIBER_INCONSISTENCY,
                    Severity.WARNING,
                    description,
                    "建议：同时关注抗菌药物使用强度和费用占比，确保双重达标。"
                    "注意：降低使用强度不一定带来费用占比下降，需综合管理。",
                )

        # 平均住院日 vs 单次住院天数
        if self._match_concept_group(clause_a, clause_b, '住院管理指标'):
            a_is_avg_days = '平均住院日' in content_a
            b_is_single_days = any(k in content_b for k in ['单次住院', '30天', '住院天数上限', '异常审核'])

            if a_is_avg_days and b_is_single_days:
                nhc_days = self._extract_days_threshold(content_a)

                description = "卫健委以'平均住院日'（整体均值）作为管理指标，"
                description += "医保局以'单次住院天数'（单次上限）作为审核维度"

                if nhc_days:
                    description += f"，卫健委要求三级医院≤{nhc_days}天"

                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.CALIBER_INCONSISTENCY,
                    Severity.INFO,
                    description,
                    "建议：控制平均住院日的同时，关注单次住院天数上限，避免个别患者超长住院触发医保审核。",
                )

        # 分解收费定义差异
        if self._match_concept_group(clause_a, clause_b, '计费合规指标'):
            # 检查双方是否都提到分解收费但定义/场景不同
            if '分解收费' in content_a and '分解收费' in content_b:
                # 检查是否有不同的修饰或场景限定
                if not self._same_context(content_a, content_b, '分解收费'):
                    return self._create_conflict(
                        clause_a,
                        clause_b,
                        ConflictType.CALIBER_INCONSISTENCY,
                        Severity.INFO,
                        "卫健委和医保局都对'分解收费'有规定，但可能从不同角度界定（卫健委侧重收费合规性，医保侧重基金安全）",
                        "建议：严格遵守两套标准中对分解收费的界定，确保操作合规。",
                    )

        return None

    def _match_concept_group(self, clause_a: Clause, clause_b: Clause, concept_name: str) -> bool:
        """检查两条款是否属于同一概念组（描述同一事物但口径不同）"""
        if concept_name not in self.CONCEPT_GROUPS:
            return False

        concept = self.CONCEPT_GROUPS[concept_name]
        nhc_keywords = concept.get('nhc', [])
        nhsa_keywords = concept.get('nhsa', [])

        content_a = clause_a.content
        content_b = clause_b.content

        # 检查A条款是否包含NHC关键词
        a_has_nhc = any(k in content_a for k in nhc_keywords)
        # 检查B条款是否包含NHSA关键词
        b_has_nhsa = any(k in content_b for k in nhsa_keywords)

        # 或者反过来
        a_has_nhsa = any(k in content_a for k in nhsa_keywords)
        b_has_nhc = any(k in content_b for k in nhc_keywords)

        # 需要一个来自NHC，一个来自NHSA
        return (a_has_nhc and b_has_nhsa) or (a_has_nhsa and b_has_nhc)

    def _extract_ddds_threshold(self, content: str) -> Optional[float]:
        """从内容中提取DDDs阈值"""
        patterns = [
            r'(\d+(?:\.\d+)?)\s*DDDs?',
            r'≤\s*(\d+(?:\.\d+)?)\s*DDDs?',
            r'不超过\s*(\d+(?:\.\d+)?)\s*DDDs?',
            r'每百人天\s*(\d+(?:\.\d+)?)\s*DDDs?',
        ]
        for pattern in patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                return float(match.group(1))
        return None

    def _extract_percentage_threshold(self, content: str) -> Optional[float]:
        """从内容中提取百分比阈值"""
        patterns = [
            r'(\d+(?:\.\d+)?)\s*%',
            r'不超过\s*(\d+(?:\.\d+)?)\s*%',
            r'不得超\s*(\d+(?:\.\d+)?)\s*%',
        ]
        for pattern in patterns:
            match = re.search(pattern, content)
            if match:
                return float(match.group(1))
        return None

    def _same_context(self, content_a: str, content_b: str, keyword: str) -> bool:
        """检查两段内容中关键词的上下文是否相似"""
        # 简单实现：检查关键词周围20个字符内是否有其他限定词
        def get_context(text: str, kw: str, window: int = 20) -> str:
            pos = text.find(kw)
            if pos == -1:
                return ""
            start = max(0, pos - window)
            end = min(len(text), pos + len(kw) + window)
            return text[start:end]

        ctx_a = get_context(content_a, keyword)
        ctx_b = get_context(content_b, keyword)

        # 检查是否有共同的修饰词
        shared_modifiers = ['禁止', '不得', '严禁', '严格', '必须']
        has_shared = any(m in ctx_a and m in ctx_b for m in shared_modifiers)

        return has_shared

    def _check_cross_reference(self, clause_a: Clause, clause_b: Clause) -> Optional[Conflict]:
        """检查两条款之间是否存在口径不一致"""
        # 必须主题相关
        if not self._are_topically_related(clause_a, clause_b):
            return None

        content_a = clause_a.content
        content_b = clause_b.content

        # 抗菌药物使用强度 vs 抗菌药物费用占比
        if any(k in content_a for k in ['使用强度', 'DDDs', '抗菌药物使用强度']) and any(
            k in content_b for k in ['费用占比', '药占比', '抗菌药物费用']
        ):
            return self._create_conflict(
                clause_a,
                clause_b,
                ConflictType.CALIBER_INCONSISTENCY,
                Severity.INFO,
                "卫健委以'抗菌药物使用强度（DDDs）'为指标，"
                "医保可能以'抗菌药物费用占比'为审核维度，口径不一致",
                "建议：同时关注使用强度和费用占比，确保双重达标",
            )

        # 住院天数 vs 平均住院日
        if '平均住院日' in content_a and any(
            k in content_b for k in ['住院天数', '长期住院', '30天']
        ):
            nhc_days = self._extract_days_threshold(content_a)
            nhsa_days = self._extract_days_threshold(content_b)
            if nhc_days and nhsa_days and nhc_days < nhsa_days:
                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.CALIBER_INCONSISTENCY,
                    Severity.WARNING,
                    f"卫健委以'平均住院日'作为管理指标（目标{nhc_days}天），"
                    f"医保以'单次住院天数'作为审核标准（{nhsa_days}天阈值），"
                    f"两者口径不同，可能产生管理目标与审核标准的错位",
                    "建议：严格控制平均住院日的同时，关注单次住院天数上限",
                )

        # 检查互认规则与病历完成时限的潜在冲突（只有病历管理相关的才匹配）
        if any(k in content_a for k in ['病历', '入院记录', '完成']) and any(
            k in content_b for k in ['互认', '复查', '重复检查']
        ):
            topic_a = self._get_topic(clause_a)
            if topic_a == '病历管理':
                return self._create_conflict(
                    clause_a,
                    clause_b,
                    ConflictType.CONDITION_CONFLICT,
                    Severity.INFO,
                    "卫健委要求病历按时完成，医保要求检查结果互认，"
                    "可能在复查和病历记录要求上产生执行层面的张力",
                    "建议：在需要复查时，详细记录原因说明，满足双方要求",
                )

        return None

    def _find_shared_keywords(self, clause_a: Clause, clause_b: Clause) -> list[str]:
        """查找两条款之间的共享关键词"""
        keywords_a = set(clause_a.keywords)
        keywords_b = set(clause_b.keywords)
        shared = keywords_a & keywords_b
        return list(shared)

    def _create_conflict(
        self,
        clause_a: Clause,
        clause_b: Clause,
        conflict_type: ConflictType,
        severity: Severity,
        description: str,
        recommendation: str,
    ) -> Conflict:
        """创建冲突对象"""
        return Conflict(
            id=self._generate_conflict_id(),
            clause_a=clause_a,
            clause_b=clause_b,
            conflict_type=conflict_type,
            severity=severity,
            description=description,
            recommendation=recommendation,
        )

    def _deduplicate_conflicts(self, conflicts: list[Conflict]) -> list[Conflict]:
        """去除重复的冲突（基于条款对去重，保留第一个）"""
        seen = set()
        unique = []

        for conflict in conflicts:
            # 基于条款ID对去重（不同冲突类型的同一对条款只保留第一个）
            key = frozenset([conflict.clause_a.id, conflict.clause_b.id])
            if key not in seen:
                seen.add(key)
                unique.append(conflict)

        return unique

    def _generate_summary(
        self, conflicts: list[Conflict], standards: list[Standard]
    ) -> dict:
        """生成冲突摘要"""
        # 按类型统计
        by_type = {}
        for c in conflicts:
            type_key = c.conflict_type.value
            by_type[type_key] = by_type.get(type_key, 0) + 1

        # 按严重程度统计
        by_severity = {}
        for c in conflicts:
            sev_key = c.severity.value
            by_severity[sev_key] = by_severity.get(sev_key, 0) + 1

        # 按来源统计
        by_source = {}
        for std in standards:
            source_key = std.source.value
            by_source[source_key] = by_source.get(source_key, 0) + len(std.clauses)

        return {
            'total_conflicts': len(conflicts),
            'by_type': by_type,
            'by_severity': by_severity,
            'standards_count': len(standards),
            'clauses_count': sum(len(s.clauses) for s in standards),
            'by_source': by_source,
    }

    def detect_all_optimized(self, standards: list[Standard]) -> TensionMap:
        """
        优化版冲突检测：使用预过滤和缓存提升大规模检测性能

        优化策略：
        1. 预过滤索引：基于主题关键词共现快速排除无关条款对
        2. 缓存机制：对相同输入文件跳过重复检测

        Args:
            standards: 标准列表

        Returns:
            TensionMap: 包含所有检测到的冲突的张力地图
        """
        # 生成输入指纹用于缓存
        cache_key = self._compute_standards_fingerprint(standards)

        # 检查缓存
        if cache_key in self._detection_cache:
            cached_result = self._detection_cache[cache_key]
            # 返回缓存结果的副本（避免修改原缓存）
            return TensionMap(
                conflicts=cached_result.conflicts.copy(),
                summary=cached_result.summary.copy(),
                source_files=cached_result.source_files.copy(),
            )

        # 分离卫健委和医保局标准
        nhc_standards = [s for s in standards if s.source == StandardSource.NHC]
        nhsa_standards = [s for s in standards if s.source == StandardSource.NHSA]

        # 构建预过滤索引
        nhc_index = self._build_topic_index(nhc_standards)
        nhsa_index = self._build_topic_index(nhsa_standards)

        conflicts = []

        # 两两比对卫健委和医保局标准（使用预过滤）
        for nhc_std in nhc_standards:
            for nhsa_std in nhsa_standards:
                # 使用预过滤获取可能相关的条款对
                candidate_pairs = self._get_candidate_pairs(
                    nhc_std, nhsa_std, nhc_index, nhsa_index
                )

                # 对候选对进行详细检测
                for clause_a, clause_b in candidate_pairs:
                    # 检测阈值冲突
                    conflict = self._check_threshold_conflict(clause_a, clause_b)
                    if conflict:
                        conflicts.append(conflict)
                        continue

                    # 检测跨标准口径不一致
                    conflict = self._check_cross_reference(clause_a, clause_b)
                    if conflict:
                        conflicts.append(conflict)
                        continue

                    # 检测语义冲突
                    conflict = self._check_semantic_conflict(clause_a, clause_b)
                    if conflict:
                        conflicts.append(conflict)
                        continue

                    # 检测口径不一致（使用不同指标衡量同一概念）
                    conflict = self._check_caliber_mismatch(clause_a, clause_b)
                    if conflict:
                        conflicts.append(conflict)

        # 去重
        unique_conflicts = self._deduplicate_conflicts(conflicts)

        # 生成摘要
        summary = self._generate_summary(unique_conflicts, standards)

        # 构建张力地图
        source_files = [f"{std.source.value}:{std.id}" for std in standards]

        tension_map = TensionMap(
            conflicts=unique_conflicts,
            summary=summary,
            source_files=source_files,
        )

        # 缓存结果
        self._detection_cache[cache_key] = tension_map

        return tension_map

    def _build_topic_index(self, standards: list[Standard]) -> dict[str, list[tuple]]:
        """
        构建主题索引：topic -> [(clause, standard), ...]

        用于快速查找同一主题下的所有条款，避免全量比对
        """
        index = {}
        for std in standards:
            for clause in std.clauses:
                topic = self._get_topic(clause)
                if topic:
                    if topic not in index:
                        index[topic] = []
                    index[topic].append((clause, std))
        return index

    def _get_candidate_pairs(
        self,
        nhc_std: Standard,
        nhsa_std: Standard,
        nhc_index: dict[str, list],
        nhsa_index: dict[str, list],
    ) -> list[tuple]:
        """
        获取可能相关的条款对（基于主题索引预过滤）

        策略：
        1. 同一主题的条款直接作为候选
        2. 相关主题的条款也作为候选
        """
        candidate_pairs = []
        processed_pairs = set()

        # 遍历NHC条款，找到可能相关的NHSA条款
        for nhc_clause in nhc_std.clauses:
            nhc_topic = self._get_topic(nhc_clause)
            if not nhc_topic:
                # 无主题条款，与所有NHSA条款比对（保守策略）
                for nhsa_clause in nhsa_std.clauses:
                    pair_key = (nhc_clause.id, nhsa_clause.id)
                    if pair_key not in processed_pairs:
                        candidate_pairs.append((nhc_clause, nhsa_clause))
                        processed_pairs.add(pair_key)
                continue

            # 同一主题
            if nhc_topic in nhsa_index:
                for nhsa_clause, _ in nhsa_index[nhc_topic]:
                    pair_key = (nhc_clause.id, nhsa_clause.id)
                    if pair_key not in processed_pairs:
                        candidate_pairs.append((nhc_clause, nhsa_clause))
                        processed_pairs.add(pair_key)

            # 相关主题
            related_topics = self._get_related_topics(nhc_topic)
            for related_topic in related_topics:
                if related_topic in nhsa_index:
                    for nhsa_clause, _ in nhsa_index[related_topic]:
                        pair_key = (nhc_clause.id, nhsa_clause.id)
                        if pair_key not in processed_pairs:
                            candidate_pairs.append((nhc_clause, nhsa_clause))
                            processed_pairs.add(pair_key)

        return candidate_pairs

    def _get_related_topics(self, topic: str) -> list[str]:
        """获取相关主题列表"""
        related_topics_map = {
            '抗菌药物': ['单病种', '住院管理'],
            '住院管理': ['单病种', '收费合规', '抗菌药物'],
            '单病种': ['诊断操作', '抗菌药物'],
            '诊断操作': ['单病种', '收费合规'],
            '收费合规': ['诊断操作', '住院管理'],
        }
        return related_topics_map.get(topic, [])

    def _compute_standards_fingerprint(self, standards: list[Standard]) -> str:
        """
        计算标准的指纹哈希，用于缓存校验

        基于标准ID、版本、条款数量和内容哈希生成
        """
        fingerprint_data = []
        for std in sorted(standards, key=lambda s: s.id):
            clause_hashes = []
            for clause in sorted(std.clauses, key=lambda c: c.id):
                clause_hash = hashlib.md5(
                    f"{clause.id}{clause.content}".encode()
                ).hexdigest()[:8]
                clause_hashes.append(clause_hash)

            fingerprint_data.append(
                f"{std.id}:{std.version}:{len(std.clauses)}:{','.join(clause_hashes)}"
            )

        fingerprint_str = "|".join(fingerprint_data)
        return hashlib.md5(fingerprint_str.encode()).hexdigest()

    def _check_cache_valid(self, cache_key: str, standards: list[Standard]) -> bool:
        """验证缓存是否仍然有效"""
        return cache_key in self._detection_cache


def detect_conflicts(standards: list[Standard]) -> TensionMap:
    """
    便捷函数：检测标准间的冲突

    Args:
        standards: 标准列表

    Returns:
        TensionMap: 冲突张力地图
    """
    detector = ConflictDetector()
    return detector.detect_all(standards)