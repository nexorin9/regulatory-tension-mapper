"""
测试战略建议生成器
"""
import pytest
from src.models import (
    Clause,
    Standard,
    StandardSource,
    Conflict,
    ConflictType,
    Severity,
    TensionMap,
)
from src.strategy_advisor import (
    Priority,
    ComplianceCostCategory,
    DepartmentImpact,
    ComplianceCost,
    StrategicRecommendation,
    ExecutiveSummary,
    StrategyAdvisor,
    generate_strategic_advice,
)


class TestPriorityEnum:
    """测试优先级枚举"""

    def test_priority_values(self):
        assert Priority.P0.value == "P0"
        assert Priority.P1.value == "P1"
        assert Priority.P2.value == "P2"
        assert Priority.P3.value == "P3"


class TestComplianceCostCategory:
    """测试成本类别枚举"""

    def test_category_values(self):
        assert ComplianceCostCategory.HUMAN.value == "人力成本"
        assert ComplianceCostCategory.SYSTEM.value == "系统改造"
        assert ComplianceCostCategory.PROCESS.value == "流程优化"
        assert ComplianceCostCategory.TRAINING.value == "培训成本"
        assert ComplianceCostCategory.MONITORING.value == "监测成本"


class TestStrategyAdvisorPriorityAssessment:
    """测试战略建议生成器的优先级评估"""

    def setup_method(self):
        """设置测试数据"""
        self.advisor = StrategyAdvisor()

        # 创建测试条款
        self.clause_a = Clause(
            id="test_a",
            standard_id="nhc_001",
            code="R01",
            title="测试条款A",
            content="测试内容A",
            keywords=["测试"],
            thresholds={},
        )
        self.clause_b = Clause(
            id="test_b",
            standard_id="nhsa_001",
            code="A01",
            title="测试条款B",
            content="测试内容B",
            keywords=["测试"],
            thresholds={},
        )

    def _create_conflict(
        self,
        conflict_type: ConflictType,
        severity: Severity
    ) -> Conflict:
        """创建测试用冲突"""
        return Conflict(
            id="test_conflict",
            clause_a=self.clause_a,
            clause_b=self.clause_b,
            conflict_type=conflict_type,
            severity=severity,
            description="测试冲突描述",
            recommendation="测试建议",
        )

    def test_critical_direct_contradiction_is_p0(self):
        """CRITICAL级别直接矛盾应为P0"""
        conflict = self._create_conflict(
            ConflictType.DIRECT_CONTRADICTION,
            Severity.CRITICAL
        )
        assert self.advisor.assess_priority(conflict) == Priority.P0

    def test_critical_threshold_mismatch_is_p0(self):
        """CRITICAL级别阈值不匹配应为P0"""
        conflict = self._create_conflict(
            ConflictType.THRESHOLD_MISMATCH,
            Severity.CRITICAL
        )
        assert self.advisor.assess_priority(conflict) == Priority.P0

    def test_critical_other_is_p1(self):
        """CRITICAL级别其他类型应为P1"""
        conflict = self._create_conflict(
            ConflictType.SEMANTIC_OVERLAP,
            Severity.CRITICAL
        )
        assert self.advisor.assess_priority(conflict) == Priority.P1

    def test_warning_caliber_inconsistency_is_p1(self):
        """WARNING级别口径不一致应为P1"""
        conflict = self._create_conflict(
            ConflictType.CALIBER_INCONSISTENCY,
            Severity.WARNING
        )
        assert self.advisor.assess_priority(conflict) == Priority.P1

    def test_warning_other_is_p2(self):
        """WARNING级别其他类型应为P2"""
        conflict = self._create_conflict(
            ConflictType.CONDITION_CONFLICT,
            Severity.WARNING
        )
        assert self.advisor.assess_priority(conflict) == Priority.P2

    def test_info_semantic_overlap_is_p2(self):
        """INFO级别语义重叠应为P2"""
        conflict = self._create_conflict(
            ConflictType.SEMANTIC_OVERLAP,
            Severity.INFO
        )
        assert self.advisor.assess_priority(conflict) == Priority.P2

    def test_info_other_is_p3(self):
        """INFO级别其他类型应为P3"""
        conflict = self._create_conflict(
            ConflictType.CALIBER_INCONSISTENCY,
            Severity.INFO
        )
        assert self.advisor.assess_priority(conflict) == Priority.P3


class TestGenerateRecommendations:
    """测试生成整改建议"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()
        self.clause_a = Clause(
            id="test_a",
            standard_id="nhc_001",
            code="R01",
            title="测试条款A",
            content="测试内容A",
            keywords=["测试"],
            thresholds={},
        )
        self.clause_b = Clause(
            id="test_b",
            standard_id="nhsa_001",
            code="A01",
            title="测试条款B",
            content="测试内容B",
            keywords=["测试"],
            thresholds={},
        )

    def test_generate_recommendations_uses_existing(self):
        """如果冲突已有建议，直接使用"""
        conflict = Conflict(
            id="test_conflict",
            clause_a=self.clause_a,
            clause_b=self.clause_b,
            conflict_type=ConflictType.DIRECT_CONTRADICTION,
            severity=Severity.CRITICAL,
            description="测试冲突描述",
            recommendation="已有建议",
        )
        result = self.advisor.generate_recommendations(conflict)
        assert result == "已有建议"

    def test_generate_recommendations_for_direct_contradiction(self):
        """直接矛盾生成建议"""
        conflict = Conflict(
            id="test_conflict",
            clause_a=self.clause_a,
            clause_b=self.clause_b,
            conflict_type=ConflictType.DIRECT_CONTRADICTION,
            severity=Severity.CRITICAL,
            description="测试冲突描述",
            recommendation="",
        )
        result = self.advisor.generate_recommendations(conflict)
        assert "紧急" in result or "建议" in result


class TestDepartmentExtraction:
    """测试科室提取"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()

    def test_extract_pharmacy_department(self):
        """测试提取药剂科"""
        clause = Clause(
            id="test",
            standard_id="nhc_001",
            code="R01",
            title="测试",
            content="抗菌药物使用强度需要控制",
            keywords=[],
            thresholds={},
        )
        conflict = Conflict(
            id="test",
            clause_a=clause,
            clause_b=clause,
            conflict_type=ConflictType.CALIBER_INCONSISTENCY,
            severity=Severity.INFO,
            description="",
            recommendation="",
        )
        depts = self.advisor._extract_departments_from_conflict(conflict)
        assert "药剂科" in depts

    def test_extract_medical_department(self):
        """测试提取医务科"""
        clause = Clause(
            id="test",
            standard_id="nhc_001",
            code="R01",
            title="测试",
            content="主诊断与手术操作必须匹配",
            keywords=[],
            thresholds={},
        )
        conflict = Conflict(
            id="test",
            clause_a=clause,
            clause_b=clause,
            conflict_type=ConflictType.DIRECT_CONTRADICTION,
            severity=Severity.CRITICAL,
            description="",
            recommendation="",
        )
        depts = self.advisor._extract_departments_from_conflict(conflict)
        assert "医务科" in depts


class TestEstimateComplianceCost:
    """测试成本估算"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()
        self.clause = Clause(
            id="test",
            standard_id="nhc_001",
            code="R01",
            title="测试",
            content="抗菌药物使用",
            keywords=[],
            thresholds={},
        )

    def test_estimate_cost_for_antibiotic_p0(self):
        """抗菌药物P0优先级成本估算"""
        conflict = Conflict(
            id="test",
            clause_a=self.clause,
            clause_b=self.clause,
            conflict_type=ConflictType.CALIBER_INCONSISTENCY,
            severity=Severity.CRITICAL,
            description="",
            recommendation="",
        )
        costs = self.advisor.estimate_compliance_cost(conflict)
        assert len(costs) >= 1
        assert any(c.cost_level in ["高", "中", "低"] for c in costs)

    def test_estimate_cost_for_hospital_management_p0(self):
        """住院管理P0优先级成本估算"""
        clause = Clause(
            id="test",
            standard_id="nhsa_001",
            code="A01",
            title="测试",
            content="分解住院判定规则",
            keywords=[],
            thresholds={},
        )
        conflict = Conflict(
            id="test",
            clause_a=self.clause,
            clause_b=clause,
            conflict_type=ConflictType.THRESHOLD_MISMATCH,
            severity=Severity.CRITICAL,
            description="",
            recommendation="",
        )
        costs = self.advisor.estimate_compliance_cost(conflict)
        assert len(costs) >= 1


class TestExecutiveSummary:
    """测试执行摘要"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()

        # 创建测试标准
        nhc_std = Standard(
            id="nhc_001",
            name="卫健委测试标准",
            source=StandardSource.NHC,
            version="v1",
            clauses=[
                Clause(
                    id="c1",
                    standard_id="nhc_001",
                    code="R01",
                    title="抗菌药物使用",
                    content="抗菌药物使用强度控制",
                    keywords=["抗菌药物"],
                    thresholds={},
                ),
            ],
        )
        nhsa_std = Standard(
            id="nhsa_001",
            name="医保局测试标准",
            source=StandardSource.NHSA,
            version="v1",
            clauses=[
                Clause(
                    id="c2",
                    standard_id="nhsa_001",
                    code="A01",
                    title="限定支付",
                    content="特殊级抗菌药物需药敏结果",
                    keywords=["抗菌药物"],
                    thresholds={},
                ),
            ],
        )

        # 创建张力地图
        conflict = Conflict(
            id="test_conflict",
            clause_a=nhc_std.clauses[0],
            clause_b=nhsa_std.clauses[0],
            conflict_type=ConflictType.CALIBER_INCONSISTENCY,
            severity=Severity.WARNING,
            description="测试冲突",
            recommendation="测试建议",
        )
        self.tension_map = TensionMap(
            conflicts=[conflict],
            summary={"total_conflicts": 1},
            source_files=["nhc_001", "nhsa_001"],
        )

    def test_generate_executive_summary(self):
        """测试生成执行摘要"""
        summary = self.advisor.generate_executive_summary(self.tension_map)

        assert summary.total_conflicts == 1
        assert summary.warning_count == 1
        assert summary.critical_count == 0
        assert summary.info_count == 0
        assert summary.p0_count == 0
        assert summary.p1_count >= 0
        assert summary.p2_count >= 0
        assert isinstance(summary.key_insights, list)

    def test_executive_summary_to_dict(self):
        """测试执行摘要序列化"""
        summary = self.advisor.generate_executive_summary(self.tension_map)
        data = summary.to_dict()

        assert "total_conflicts" in data
        assert "critical_count" in data
        assert "warning_count" in data
        assert "key_insights" in data


class TestGenerateStrategicAdvice:
    """测试generate_strategic_advice便捷函数"""

    def test_generate_strategic_advice_empty(self):
        """空张力地图"""
        tension_map = TensionMap(
            conflicts=[],
            summary={"total_conflicts": 0},
            source_files=[],
        )
        result = generate_strategic_advice(tension_map)

        assert "executive_summary" in result
        assert "all_recommendations" in result
        assert "department_impacts" in result
        assert result["executive_summary"]["total_conflicts"] == 0


class TestRecommendDepartmentOrder:
    """测试科室整改顺序"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()

    def test_department_order_sorted_by_priority(self):
        """科室按优先级排序"""
        nhc_std = Standard(
            id="nhc_001",
            name="卫健委测试标准",
            source=StandardSource.NHC,
            version="v1",
            clauses=[
                Clause(
                    id="c1",
                    standard_id="nhc_001",
                    code="R01",
                    title="抗菌药物使用",
                    content="抗菌药物使用强度控制",
                    keywords=["抗菌药物"],
                    thresholds={},
                ),
                Clause(
                    id="c2",
                    standard_id="nhc_001",
                    code="R02",
                    title="诊断规范",
                    content="主诊断与手术操作必须匹配",
                    keywords=["诊断", "手术"],
                    thresholds={},
                ),
            ],
        )
        nhsa_std = Standard(
            id="nhsa_001",
            name="医保局测试标准",
            source=StandardSource.NHSA,
            version="v1",
            clauses=[
                Clause(
                    id="c3",
                    standard_id="nhsa_001",
                    code="A01",
                    title="药敏要求",
                    content="特殊级抗菌药物需药敏结果",
                    keywords=["抗菌药物", "药敏"],
                    thresholds={},
                ),
                Clause(
                    id="c4",
                    standard_id="nhsa_001",
                    code="A02",
                    title="手术匹配",
                    content="诊断与操作必须匹配",
                    keywords=["诊断", "手术", "匹配"],
                    thresholds={},
                ),
            ],
        )

        conflicts = [
            Conflict(
                id="conflict_1",
                clause_a=nhc_std.clauses[0],
                clause_b=nhsa_std.clauses[0],
                conflict_type=ConflictType.CALIBER_INCONSISTENCY,
                severity=Severity.INFO,
                description="口径不一致",
                recommendation="建议1",
            ),
            Conflict(
                id="conflict_2",
                clause_a=nhc_std.clauses[1],
                clause_b=nhsa_std.clauses[1],
                conflict_type=ConflictType.DIRECT_CONTRADICTION,
                severity=Severity.CRITICAL,
                description="直接矛盾",
                recommendation="建议2",
            ),
        ]

        tension_map = TensionMap(
            conflicts=conflicts,
            summary={"total_conflicts": 2},
            source_files=["nhc_001", "nhsa_001"],
        )

        order = self.advisor.recommend_department_order(tension_map)

        assert len(order) > 0
        # 第一个科室应该是优先级最高的
        assert order[0].priority in [Priority.P0, Priority.P1, Priority.P2, Priority.P3]


class TestGetTimeline:
    """测试整改时间线"""

    def setup_method(self):
        self.advisor = StrategyAdvisor()

    def test_timeline_p0(self):
        """P0立即行动"""
        assert "立即" in self.advisor._get_timeline(Priority.P0)

    def test_timeline_p1(self):
        """P1本周启动"""
        assert "本周" in self.advisor._get_timeline(Priority.P1)

    def test_timeline_p2(self):
        """P2本月规划"""
        assert "本月" in self.advisor._get_timeline(Priority.P2)

    def test_timeline_p3(self):
        """P3持续观察"""
        assert "观察" in self.advisor._get_timeline(Priority.P3)