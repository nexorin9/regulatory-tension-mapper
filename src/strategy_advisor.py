"""
战略建议生成器
基于冲突检测结果，生成面向医院管理者的战略建议：优先级排序、科室整改顺序、资源估算
"""
from dataclasses import dataclass
from enum import Enum

from .models import Conflict, ConflictType, Severity, TensionMap


class Priority(str, Enum):
    """整改优先级枚举"""
    P0 = "P0"  # 立即整改
    P1 = "P1"  # 本周整改
    P2 = "P2"  # 本月整改
    P3 = "P3"  # 观察


class ComplianceCostCategory(str, Enum):
    """整改成本类别"""
    HUMAN = "人力成本"  # 人员培训、时间投入
    SYSTEM = "系统改造"  # 信息系统改造
    PROCESS = "流程优化"  # 流程再造
    TRAINING = "培训成本"  # 专项培训
    MONITORING = "监测成本"  # 持续监测


@dataclass
class DepartmentImpact:
    """科室影响评估"""
    department: str  # 科室名称
    conflict_count: int  # 涉及的冲突数量
    priority: Priority  # 综合优先级
    affected_dimensions: list[str]  # 受影响的管理维度
    estimated_cost_level: str  # 预估成本等级（高/中/低）


@dataclass
class ComplianceCost:
    """整改成本估算"""
    category: ComplianceCostCategory
    description: str
    cost_level: str  # 高/中/低
    estimated_days: int  # 预估整改天数
    details: str  # 详细说明


@dataclass
class StrategicRecommendation:
    """单条战略建议"""
    conflict_id: str
    priority: Priority
    recommendation: str
    affected_departments: list[str]
    estimated_costs: list[ComplianceCost]
    timeline: str  # 整改时间线


@dataclass
class ExecutiveSummary:
    """执行摘要（面向院长）"""
    total_conflicts: int
    critical_count: int
    warning_count: int
    info_count: int

    p0_count: int
    p1_count: int
    p2_count: int
    p3_count: int

    top_priority_items: list[StrategicRecommendation]
    department_order: list[DepartmentImpact]
    total_estimated_costs: str
    key_insights: list[str]

    def to_dict(self) -> dict:
        return {
            "total_conflicts": self.total_conflicts,
            "critical_count": self.critical_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "p0_count": self.p0_count,
            "p1_count": self.p1_count,
            "p2_count": self.p2_count,
            "p3_count": self.p3_count,
            "top_priority_items": [
                {
                    "conflict_id": r.conflict_id,
                    "priority": r.priority.value,
                    "recommendation": r.recommendation,
                    "affected_departments": r.affected_departments,
                    "timeline": r.timeline,
                }
                for r in self.top_priority_items
            ],
            "department_order": [
                {
                    "department": d.department,
                    "conflict_count": d.conflict_count,
                    "priority": d.priority.value,
                    "affected_dimensions": d.affected_dimensions,
                    "estimated_cost_level": d.estimated_cost_level,
                }
                for d in self.department_order
            ],
            "total_estimated_costs": self.total_estimated_costs,
            "key_insights": self.key_insights,
        }


class StrategyAdvisor:
    """战略建议生成器"""

    # 科室关键词映射
    DEPARTMENT_KEYWORDS = {
        '药剂科': ['抗菌药物', '药品', '处方', '药占比', '用药', 'DDDs', '药物'],
        '医务科': ['诊断', '手术', '操作', '匹配', '主诊断', '手术指征', '医疗质量'],
        '质控科': ['病历', '质控', '完成时限', '入院记录', '病程记录', '医疗质量'],
        '医保办': ['医保', 'DRG', 'DIP', '分组', '支付', '限定支付', '审核', '拒付'],
        '信息科': ['系统', '数据', '接口', '信息化', '互联互通', '电子病历'],
        '护理部': ['护理', '分级护理', '生命体征', '护理记录', '会诊'],
        '检验科': ['检查', '检验', '互认', '血制品', '输血', '白蛋白'],
        '放射科': ['检查', '影像', '放射', '互认', '重复检查'],
        '手术室': ['手术', '操作', '手术分级', '耗材', '计费'],
        '住院处': ['住院', '平均住院日', '分解住院', '再入院', '住院天数'],
        '物价科': ['收费', '计费', '分解收费', '物价', '自立项目', '重复收费'],
        '临床科室': ['临床路径', '单病种', '入组率', '变异率', 'DRG', 'DIP'],
    }

    # 成本估算模板
    COST_TEMPLATES = {
        # 抗菌药物相关
        ('抗菌药物', 'P0'): ComplianceCost(
            category=ComplianceCostCategory.SYSTEM,
            description="抗菌药物使用监测系统改造",
            cost_level="高",
            estimated_days=30,
            details="需要改造处方点评系统，增加抗菌药物DDDs实时监测功能",
        ),
        ('抗菌药物', 'P1'): ComplianceCost(
            category=ComplianceCostCategory.TRAINING,
            description="抗菌药物合理使用培训",
            cost_level="中",
            estimated_days=14,
            details="组织临床科室医师学习抗菌药物使用规范",
        ),
        # 住院管理相关
        ('住院', 'P0'): ComplianceCost(
            category=ComplianceCostCategory.PROCESS,
            description="分解住院防控流程建立",
            cost_level="中",
            estimated_days=21,
            details="建立患者出院风险评估和随访机制，防止短期内再入院",
        ),
        # DRG/DIP相关
        ('DRG', 'P0'): ComplianceCost(
            category=ComplianceCostCategory.SYSTEM,
            description="DRG分组器系统升级",
            cost_level="高",
            estimated_days=45,
            details="升级DRG系统，增加智能分组提示和费用预警功能",
        ),
        ('DRG', 'P1'): ComplianceCost(
            category=ComplianceCostCategory.TRAINING,
            description="DRG付费管理培训",
            cost_level="中",
            estimated_days=21,
            details="组织临床科室学习DRG分组规则和付费逻辑",
        ),
        # 计费合规
        ('收费', 'P0'): ComplianceCost(
            category=ComplianceCostCategory.SYSTEM,
            description="物价收费合规审核系统",
            cost_level="高",
            estimated_days=30,
            details="建立诊疗项目收费自动校验系统，防止分解收费",
        ),
        # 病历相关
        ('病历', 'P1'): ComplianceCost(
            category=ComplianceCostCategory.PROCESS,
            description="病历按时完成管理制度",
            cost_level="低",
            estimated_days=7,
            details="完善病历质控考核机制，确保24小时完成入院记录",
        ),
        # 默认模板
        ('default', 'P0'): ComplianceCost(
            category=ComplianceCostCategory.PROCESS,
            description="紧急合规整改",
            cost_level="高",
            estimated_days=14,
            details="需要多部门协作，制定紧急整改方案",
        ),
        ('default', 'P1'): ComplianceCost(
            category=ComplianceCostCategory.TRAINING,
            description="合规培训与流程优化",
            cost_level="中",
            estimated_days=14,
            details="组织相关培训，优化业务流程",
        ),
        ('default', 'P2'): ComplianceCost(
            category=ComplianceCostCategory.MONITORING,
            description="持续监测",
            cost_level="低",
            estimated_days=7,
            details="建立常规监测机制，定期评估整改效果",
        ),
        ('default', 'P3'): ComplianceCost(
            category=ComplianceCostCategory.MONITORING,
            description="观察评估",
            cost_level="低",
            estimated_days=1,
            details="当前无需立即行动，持续关注即可",
        ),
    }

    def __init__(self):
        """初始化战略建议生成器"""
        pass

    def assess_priority(self, conflict: Conflict) -> Priority:
        """
        根据冲突类型和严重程度评估优先级

        Args:
            conflict: 冲突对象

        Returns:
            Priority: 优先级
        """
        # CRITICAL级别且为直接矛盾或阈值不匹配 → P0
        if conflict.severity == Severity.CRITICAL:
            if conflict.conflict_type in [
                ConflictType.DIRECT_CONTRADICTION,
                ConflictType.THRESHOLD_MISMATCH,
            ]:
                return Priority.P0
            return Priority.P1

        # WARNING级别
        if conflict.severity == Severity.WARNING:
            if conflict.conflict_type in [
                ConflictType.DIRECT_CONTRADICTION,
                ConflictType.CALIBER_INCONSISTENCY,
            ]:
                return Priority.P1
            return Priority.P2

        # INFO级别 → P2或P3
        if conflict.severity == Severity.INFO:
            if conflict.conflict_type in [
                ConflictType.SEMANTIC_OVERLAP,
                ConflictType.CONDITION_CONFLICT,
            ]:
                return Priority.P2
            return Priority.P3

        return Priority.P3

    def generate_recommendations(self, conflict: Conflict) -> str:
        """
        为每个冲突生成具体整改建议

        Args:
            conflict: 冲突对象

        Returns:
            str: 整改建议
        """
        # 如果冲突已有建议，直接使用
        if conflict.recommendation:
            return conflict.recommendation

        # 根据冲突类型生成建议
        conflict_desc = f"{conflict.clause_a.code} vs {conflict.clause_b.code}"

        type_recommendations = {
            ConflictType.DIRECT_CONTRADICTION: (
                f"【紧急】{conflict_desc} 存在直接矛盾，"
                "建议医务科牵头，组织相关科室会商，明确执行标准和责任划分，"
                "形成书面决议并报主管院长审批后执行。"
            ),
            ConflictType.CALIBER_INCONSISTENCY: (
                f"{conflict_desc} 存在口径不一致，"
                "建议医保办牵头解读两套标准的差异，制定符合双方要求的操作规范，"
                "对临床科室进行专项培训，确保执行一致。"
            ),
            ConflictType.THRESHOLD_MISMATCH: (
                f"{conflict_desc} 存在阈值不匹配，"
                "建议质控科重新评估阈值设定，在满足卫健委管理要求的前提下，"
                "确保不触发医保审核红线，可考虑分阶段整改。"
            ),
            ConflictType.CONDITION_CONFLICT: (
                f"{conflict_desc} 存在条件冲突，"
                "建议相关科室梳理操作流程，在不同条件下执行不同标准时，"
                "做好记录和说明，确保可追溯。"
            ),
            ConflictType.SEMANTIC_OVERLAP: (
                f"{conflict_desc} 存在语义重叠，"
                "建议医务科组织相关科室统一术语定义，"
                "明确在不同场景下以哪套标准为主，避免执行歧义。"
            ),
        }

        return type_recommendations.get(
            conflict.conflict_type,
            f"{conflict_desc} 建议相关科室对照检查，确保操作合规。"
        )

    def recommend_department_order(
        self, tension_map: TensionMap
    ) -> list[DepartmentImpact]:
        """
        按科室影响范围排序整改顺序

        Args:
            tension_map: 张力地图

        Returns:
            list[DepartmentImpact]: 科室影响列表（按优先级排序）
        """
        # 统计每个科室涉及的冲突数量
        department_stats = {}

        for conflict in tension_map.conflicts:
            # 收集涉及的科室
            departments = self._extract_departments_from_conflict(conflict)

            for dept in departments:
                if dept not in department_stats:
                    department_stats[dept] = {
                        'conflict_count': 0,
                        'conflicts': [],
                        'affected_dimensions': set(),
                    }
                department_stats[dept]['conflict_count'] += 1
                department_stats[dept]['conflicts'].append(conflict)
                # 记录受影响的管理维度
                self._extract_dimensions(conflict, department_stats[dept]['affected_dimensions'])

        # 转换为 DepartmentImpact 列表
        department_impacts = []
        for dept, stats in department_stats.items():
            # 计算综合优先级（取最高优先级）
            priorities = [self.assess_priority(c) for c in stats['conflicts']]
            if Priority.P0 in priorities:
                overall_priority = Priority.P0
            elif Priority.P1 in priorities:
                overall_priority = Priority.P1
            elif Priority.P2 in priorities:
                overall_priority = Priority.P2
            else:
                overall_priority = Priority.P3

            # 估算成本等级
            cost_level = self._estimate_department_cost(dept, stats['conflicts'])

            department_impacts.append(
                DepartmentImpact(
                    department=dept,
                    conflict_count=stats['conflict_count'],
                    priority=overall_priority,
                    affected_dimensions=list(stats['affected_dimensions']),
                    estimated_cost_level=cost_level,
                )
            )

        # 按优先级排序（先P0后P1，再按冲突数量降序）
        priority_order = {Priority.P0: 0, Priority.P1: 1, Priority.P2: 2, Priority.P3: 3}
        department_impacts.sort(
            key=lambda x: (priority_order[x.priority], -x.conflict_count)
        )

        return department_impacts

    def _extract_departments_from_conflict(self, conflict: Conflict) -> list[str]:
        """从冲突中提取涉及的科室"""
        # 合并条款内容进行关键词匹配
        combined_content = (
            conflict.clause_a.content + " " + conflict.clause_b.content
        )

        departments = []
        for dept, keywords in self.DEPARTMENT_KEYWORDS.items():
            if any(kw in combined_content for kw in keywords):
                departments.append(dept)

        # 如果没有匹配到任何科室，返回"其他"
        if not departments:
            departments = ["其他"]

        return departments

    def _extract_dimensions(self, conflict: Conflict, dimensions_set: set):
        """提取受影响的管理维度"""
        content = conflict.clause_a.content + " " + conflict.clause_b.content

        dimension_keywords = {
            '用药管理': ['抗菌药物', '药品', '用药', 'DDDs', '处方'],
            '费用管理': ['收费', '计费', '物价', 'DRG', 'DIP', '支付'],
            '病历管理': ['病历', '入院记录', '完成时限'],
            '住院管理': ['住院', '平均住院日', '分解住院'],
            '诊疗规范': ['诊断', '手术', '操作', '匹配'],
            '检查检验': ['检查', '检验', '互认', '血制品'],
        }

        for dimension, keywords in dimension_keywords.items():
            if any(kw in content for kw in keywords):
                dimensions_set.add(dimension)

    def _estimate_department_cost(
        self, department: str, conflicts: list[Conflict]
    ) -> str:
        """估算科室整改成本等级"""
        has_high_cost = any(
            c.severity == Severity.CRITICAL
            or c.conflict_type == ConflictType.DIRECT_CONTRADICTION
            for c in conflicts
        )
        has_medium_cost = any(
            c.severity == Severity.WARNING
            or c.conflict_type == ConflictType.CALIBER_INCONSISTENCY
            for c in conflicts
        )

        if has_high_cost:
            return "高"
        elif has_medium_cost:
            return "中"
        else:
            return "低"

    def estimate_compliance_cost(self, conflict: Conflict) -> list[ComplianceCost]:
        """
        估算整改所需资源（人力/系统改造/培训）

        Args:
            conflict: 冲突对象

        Returns:
            list[ComplianceCost]: 成本估算列表
        """
        priority = self.assess_priority(conflict)
        costs = []

        # 分析冲突内容中的关键词
        content = (conflict.clause_a.content + " " + conflict.clause_b.content).lower()

        # 根据关键词和优先级查找成本模板
        cost_keywords = [
            ('抗菌药物', '抗菌药'),
            ('住院', '住院管理'),
            ('DRG', 'DIP', '分组'),
            ('收费', '计费', '物价'),
            ('病历', '质控'),
            ('诊断', '手术', '操作'),
            ('检查', '检验', '互认'),
        ]

        matched_keyword = 'default'
        for keywords in cost_keywords:
            if any(kw in content for kw in keywords):
                matched_keyword = keywords[0]
                break

        # 获取主要成本
        main_cost_key = (matched_keyword, priority.value)
        if main_cost_key in self.COST_TEMPLATES:
            costs.append(self.COST_TEMPLATES[main_cost_key])
        else:
            costs.append(self.COST_TEMPLATES[('default', priority.value)])

        # 如果是P0或P1，可能需要额外的监测成本
        if priority in [Priority.P0, Priority.P1]:
            monitoring_cost = ComplianceCost(
                category=ComplianceCostCategory.MONITORING,
                description="整改效果持续监测",
                cost_level="低",
                estimated_days=30,
                details="整改完成后需持续监测至少30天，确保整改效果稳定",
            )
            costs.append(monitoring_cost)

        return costs

    def generate_executive_summary(self, tension_map: TensionMap) -> ExecutiveSummary:
        """
        生成面向院长的执行摘要（中文）

        Args:
            tension_map: 张力地图

        Returns:
            ExecutiveSummary: 执行摘要
        """
        # 统计各级别冲突数量
        critical_count = len(tension_map.get_conflicts_by_severity(Severity.CRITICAL))
        warning_count = len(tension_map.get_conflicts_by_severity(Severity.WARNING))
        info_count = len(tension_map.get_conflicts_by_severity(Severity.INFO))

        # 为每个冲突评估优先级
        priorities = [self.assess_priority(c) for c in tension_map.conflicts]
        p0_count = priorities.count(Priority.P0)
        p1_count = priorities.count(Priority.P1)
        p2_count = priorities.count(Priority.P2)
        p3_count = priorities.count(Priority.P3)

        # 生成重点整改项目
        recommendations_with_priority = []
        for conflict in tension_map.conflicts:
            priority = self.assess_priority(conflict)
            recommendation = self.generate_recommendations(conflict)
            departments = self._extract_departments_from_conflict(conflict)
            costs = self.estimate_compliance_cost(conflict)

            recommendations_with_priority.append(
                StrategicRecommendation(
                    conflict_id=conflict.id,
                    priority=priority,
                    recommendation=recommendation,
                    affected_departments=departments,
                    estimated_costs=costs,
                    timeline=self._get_timeline(priority),
                )
            )

        # 按优先级排序，取前5个作为重点
        recommendations_with_priority.sort(
            key=lambda x: (
                {Priority.P0: 0, Priority.P1: 1, Priority.P2: 2, Priority.P3: 3}[x.priority],
                x.conflict_id,
            )
        )
        top_priority_items = recommendations_with_priority[:5]

        # 科室排序
        department_order = self.recommend_department_order(tension_map)

        # 总体成本估算
        total_costs = self._summarize_costs(tension_map)

        # 关键洞察
        key_insights = self._generate_key_insights(tension_map, critical_count, warning_count)

        return ExecutiveSummary(
            total_conflicts=len(tension_map.conflicts),
            critical_count=critical_count,
            warning_count=warning_count,
            info_count=info_count,
            p0_count=p0_count,
            p1_count=p1_count,
            p2_count=p2_count,
            p3_count=p3_count,
            top_priority_items=top_priority_items,
            department_order=department_order,
            total_estimated_costs=total_costs,
            key_insights=key_insights,
        )

    def _get_timeline(self, priority: Priority) -> str:
        """获取整改时间线"""
        timelines = {
            Priority.P0: "立即行动（1-3天内启动）",
            Priority.P1: "本周启动（7天内完成方案）",
            Priority.P2: "本月规划（30天内推进）",
            Priority.P3: "持续观察（季度评估）",
        }
        return timelines.get(priority, "待定")

    def _summarize_costs(self, tension_map: TensionMap) -> str:
        """汇总整改成本"""
        total_days = 0
        high_cost_count = 0
        medium_cost_count = 0

        for conflict in tension_map.conflicts:
            costs = self.estimate_compliance_cost(conflict)
            for cost in costs:
                total_days += cost.estimated_days
                if cost.cost_level == "高":
                    high_cost_count += 1
                elif cost.cost_level == "中":
                    medium_cost_count += 1

        if high_cost_count > 2:
            cost_summary = f"预计总整改周期{total_days}天，涉及{high_cost_count}项高成本改造，建议分批推进"
        elif high_cost_count > 0 or medium_cost_count > 3:
            cost_summary = f"预计总整改周期{total_days}天，以中等成本改造为主，可在1-2个月内完成"
        else:
            cost_summary = f"预计总整改周期{total_days}天，主要为流程优化和培训，成本可控"

        return cost_summary

    def _generate_key_insights(
        self, tension_map: TensionMap, critical_count: int, warning_count: int
    ) -> list[str]:
        """生成关键洞察"""
        insights = []

        # 冲突类型分析
        type_counts = {}
        for c in tension_map.conflicts:
            type_key = c.conflict_type.value
            type_counts[type_key] = type_counts.get(type_key, 0) + 1

        most_common_type = max(type_counts, key=type_counts.get) if type_counts else None

        if critical_count > 0:
            insights.append(
                f"存在{critical_count}项严重冲突，其中{most_common_type}类冲突最为突出，需优先处理"
            )
        else:
            insights.append(
                f"未发现严重冲突，以{most_common_type}类问题为主，整改压力相对可控"
            )

        # 高频问题维度
        if type_counts.get('caliber_inconsistency', 0) >= 2:
            insights.append(
                "卫健委与医保局在同一管理维度上存在口径差异，建议梳理两套指标体系的对应关系"
            )

        if type_counts.get('threshold_mismatch', 0) >= 2:
            insights.append(
                "阈值设定存在不一致，建议多部门会商确定符合双方要求的阈值标准"
            )

        if type_counts.get('semantic_overlap', 0) >= 1:
            insights.append(
                "DRG/DIP与临床路径管理存在语义重叠，建议明确两套体系的优先级和适用场景"
            )

        # 整改建议
        if critical_count > 0:
            insights.append(
                "建议成立专项整改小组，由医务科牵头，医保办、质控科参与，制定统一整改方案"
            )
        else:
            insights.append(
                "建议将整改任务纳入科室月度考核，定期跟踪整改进展"
            )

        return insights

    def generate_full_report(self, tension_map: TensionMap) -> dict:
        """
        生成完整的战略建议报告

        Args:
            tension_map: 张力地图

        Returns:
            dict: 完整报告字典
        """
        summary = self.generate_executive_summary(tension_map)

        return {
            "executive_summary": summary.to_dict(),
            "all_recommendations": [
                {
                    "conflict_id": r.conflict_id,
                    "priority": r.priority.value,
                    "recommendation": r.recommendation,
                    "affected_departments": r.affected_departments,
                    "estimated_costs": [
                        {
                            "category": c.category.value,
                            "description": c.description,
                            "cost_level": c.cost_level,
                            "estimated_days": c.estimated_days,
                            "details": c.details,
                        }
                        for c in r.estimated_costs
                    ],
                    "timeline": r.timeline,
                }
                for r in sorted(
                    [
                        StrategicRecommendation(
                            conflict_id=c.id,
                            priority=self.assess_priority(c),
                            recommendation=self.generate_recommendations(c),
                            affected_departments=self._extract_departments_from_conflict(c),
                            estimated_costs=self.estimate_compliance_cost(c),
                            timeline=self._get_timeline(self.assess_priority(c)),
                        )
                        for c in tension_map.conflicts
                    ],
                    key=lambda x: (
                        {Priority.P0: 0, Priority.P1: 1, Priority.P2: 2, Priority.P3: 3}[
                            x.priority
                        ],
                        x.conflict_id,
                    ),
                )
            ],
            "department_impacts": [
                {
                    "department": d.department,
                    "conflict_count": d.conflict_count,
                    "priority": d.priority.value,
                    "affected_dimensions": d.affected_dimensions,
                    "estimated_cost_level": d.estimated_cost_level,
                }
                for d in summary.department_order
            ],
        }


def generate_strategic_advice(tension_map: TensionMap) -> dict:
    """
    便捷函数：生成战略建议

    Args:
        tension_map: 张力地图

    Returns:
        dict: 战略建议报告
    """
    advisor = StrategyAdvisor()
    return advisor.generate_full_report(tension_map)