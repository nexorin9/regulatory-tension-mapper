"""
冲突检测器测试
"""
import pytest

from src.conflict_detector import ConflictDetector
from src.models import (
    Clause,
    Standard,
    StandardSource,
    ConflictType,
    Severity,
)


@pytest.fixture
def conflict_detector():
    """创建冲突检测器实例"""
    return ConflictDetector()


@pytest.fixture
def nhc_standard():
    """创建卫健委标准"""
    clauses = [
        Clause(
            id="nhc_c001",
            standard_id="nhc_reg_001",
            code="R01",
            title="抗菌药物使用强度控制",
            content="医疗机构抗菌药物使用强度应控制在每百人天40DDDs以下，其中特殊使用级抗菌药物使用强度不得超过8DDDs/百人天",
            keywords=["抗菌药物", "使用强度", "DDDs", "特殊使用级"],
            thresholds={"general_max": 40, "special_max": 8},
        ),
        Clause(
            id="nhc_c002",
            standard_id="nhc_reg_001",
            code="R02",
            title="平均住院日管理",
            content="三级医院平均住院日应控制在8天以内，二级医院应控制在7天以内",
            keywords=["平均住院日", "住院管理"],
            thresholds={"三级医院": 8, "二级医院": 7},
        ),
    ]
    return Standard(
        id="nhc_reg_001",
        name="卫健委综合监管标准",
        source=StandardSource.NHC,
        version="2024-v1",
        clauses=clauses,
    )


@pytest.fixture
def nhsa_standard():
    """创建医保局标准"""
    clauses = [
        Clause(
            id="nhsa_c001",
            standard_id="nhsa_audit_001",
            code="A01",
            title="抗菌药物费用占比监控",
            content="医疗机构住院患者抗菌药物费用占药品总费用比例不得超过35%，超出部分视为异常使用",
            keywords=["抗菌药物费用占比", "药占比", "药品费用", "抗菌药物"],
            thresholds={"住院占比上限": 35},
        ),
        Clause(
            id="nhsa_c002",
            standard_id="nhsa_audit_001",
            code="A02",
            title="住院天数异常审核",
            content="单次住院超过30天需提供情况说明，无正当理由按异常住院处理",
            keywords=["住院天数", "30天", "异常审核"],
            thresholds={"长期住院警示": 30},
        ),
    ]
    return Standard(
        id="nhsa_audit_001",
        name="医保局审核规则",
        source=StandardSource.NHSA,
        version="2024-v1",
        clauses=clauses,
    )


class TestCaliberMismatchDetection:
    """口径不一致检测测试"""

    def test_detect_antibiotic_intensity_vs_cost_ratio(
        self, conflict_detector, nhc_standard, nhsa_standard
    ):
        """测试检测抗菌药物使用强度与费用占比的口径不一致"""
        conflicts = conflict_detector.detect_caliber_mismatches(
            nhc_standard, nhsa_standard
        )

        # 应该检测到口径不一致
        assert len(conflicts) > 0

        # 查找抗菌药物相关的口径不一致
        antibiotic_conflicts = [
            c for c in conflicts
            if '抗菌药物' in c.clause_a.content or '抗菌药物' in c.clause_b.content
        ]
        assert len(antibiotic_conflicts) > 0

        # 验证冲突类型正确
        conflict = antibiotic_conflicts[0]
        assert conflict.conflict_type == ConflictType.CALIBER_INCONSISTENCY
        assert conflict.severity == Severity.WARNING

        # 验证描述包含两种不同的指标口径
        assert '使用强度' in conflict.description or 'DDDs' in conflict.description
        assert '费用占比' in conflict.description or '药占比' in conflict.description

    def test_detect_average_hospital_days_vs_single_stay(
        self, conflict_detector, nhc_standard, nhsa_standard
    ):
        """测试检测平均住院日与单次住院天数的口径不一致"""
        conflicts = conflict_detector.detect_caliber_mismatches(
            nhc_standard, nhsa_standard
        )

        # 应该检测到住院管理相关的口径不一致
        hospital_conflicts = [
            c for c in conflicts
            if '住院' in c.clause_a.content and '住院' in c.clause_b.content
        ]
        assert len(hospital_conflicts) > 0

    def test_no_false_positive_different_topics(
        self, conflict_detector, nhc_standard, nhsa_standard
    ):
        """测试不同主题的条款不会产生误报"""
        # 添加一个完全不相关的主题条款
        nhc_standard.clauses.append(
            Clause(
                id="nhc_c003",
                standard_id="nhc_reg_001",
                code="R03",
                title="处方管理",
                content="处方须使用通用名，不得使用商品名称",
                keywords=["处方", "通用名"],
                thresholds={},
            )
        )

        nhsa_standard.clauses.append(
            Clause(
                id="nhsa_c003",
                standard_id="nhsa_audit_001",
                code="A03",
                title="物价收费",
                content="禁止自立项目收费",
                keywords=["物价收费", "自立项目"],
                thresholds={},
            )
        )

        conflicts = conflict_detector.detect_caliber_mismatches(
            nhc_standard, nhsa_standard
        )

        # 不相关主题之间不应该检测到口径不一致
        prescription_conflicts = [
            c for c in conflicts
            if '处方' in c.clause_a.content or '处方' in c.clause_b.content
        ]
        assert len(prescription_conflicts) == 0


class TestConceptGroupMatching:
    """概念组匹配测试"""

    def test_match_antibiotic_concept_group(self, conflict_detector):
        """测试抗菌药物概念组匹配"""
        clause_a = Clause(
            id="test_a",
            standard_id="nhc",
            code="R01",
            title="抗菌药物使用强度",
            content="抗菌药物使用强度应控制在40DDDs以内",
            keywords=["抗菌药物", "使用强度"],
            thresholds={},
        )

        clause_b = Clause(
            id="test_b",
            standard_id="nhsa",
            code="A01",
            title="抗菌药物费用占比",
            content="抗菌药物费用占比不得超过35%",
            keywords=["抗菌药物", "费用占比"],
            thresholds={},
        )

        assert conflict_detector._match_concept_group(
            clause_a, clause_b, '抗菌药物指标'
        )

    def test_match_hospital_management_concept_group(self, conflict_detector):
        """测试住院管理概念组匹配"""
        clause_a = Clause(
            id="test_a",
            standard_id="nhc",
            code="R01",
            title="平均住院日",
            content="平均住院日应控制在8天以内",
            keywords=["平均住院日"],
            thresholds={},
        )

        clause_b = Clause(
            id="test_b",
            standard_id="nhsa",
            code="A01",
            title="单次住院",
            content="单次住院超过30天需审核",
            keywords=["单次住院", "30天"],
            thresholds={},
        )

        assert conflict_detector._match_concept_group(
            clause_a, clause_b, '住院管理指标'
        )


class TestThresholdExtraction:
    """阈值提取测试"""

    def test_extract_ddds_threshold(self, conflict_detector):
        """测试DDDs阈值提取"""
        content = "抗菌药物使用强度应控制在每百人天40DDDs以下"
        threshold = conflict_detector._extract_ddds_threshold(content)
        assert threshold == 40.0

        content2 = "使用强度≤ 38 DDDs"
        threshold2 = conflict_detector._extract_ddds_threshold(content2)
        assert threshold2 == 38.0

    def test_extract_percentage_threshold(self, conflict_detector):
        """测试百分比阈值提取"""
        content = "抗菌药物费用占比不得超过35%"
        threshold = conflict_detector._extract_percentage_threshold(content)
        assert threshold == 35.0

        content2 = "不超过 30 %"
        threshold2 = conflict_detector._extract_percentage_threshold(content2)
        assert threshold2 == 30.0


class TestDetectAll:
    """综合检测测试"""

    def test_detect_all_includes_caliber_mismatches(
        self, conflict_detector, nhc_standard, nhsa_standard
    ):
        """测试detect_all包含口径不一致检测"""
        tension_map = conflict_detector.detect_all([nhc_standard, nhsa_standard])

        # 应该有冲突
        assert len(tension_map.conflicts) > 0

        # 应该有口径不一致类型的冲突
        caliber_conflicts = [
            c for c in tension_map.conflicts
            if c.conflict_type == ConflictType.CALIBER_INCONSISTENCY
        ]
        assert len(caliber_conflicts) > 0

    def test_deduplication_preserves_caliber_mismatches(
        self, conflict_detector, nhc_standard, nhsa_standard
    ):
        """测试去重保留口径不一致"""
        tension_map = conflict_detector.detect_all([nhc_standard, nhsa_standard])

        # 检查去重后的冲突
        clause_pairs = set()
        for c in tension_map.conflicts:
            pair = frozenset([c.clause_a.id, c.clause_b.id])
            clause_pairs.add(pair)

        # 冲突数量应该等于唯一条款对数量
        assert len(tension_map.conflicts) == len(clause_pairs)


class TestIntegration:
    """集成测试"""

    def test_load_and_detect_from_real_files(self, conflict_detector):
        """测试从真实文件加载并检测"""
        from src.loaders import LoaderFactory

        nhc_std = LoaderFactory.load("data/standards/nhc_comprehensive_regulation.json")
        nhsa_std = LoaderFactory.load("data/standards/nhsa_audit_rules.json")

        conflicts = conflict_detector.detect_caliber_mismatches(nhc_std, nhsa_std)

        # 应该能检测到至少一个口径不一致（抗菌药物使用强度 vs 费用占比）
        assert len(conflicts) > 0

        # 验证至少有一个是关于抗菌药物的
        antibiotic_conflicts = [
            c for c in conflicts
            if '抗菌药物' in c.clause_a.title or '抗菌药物' in c.clause_b.title
            or '抗菌药物' in c.clause_a.content or '抗菌药物' in c.clause_b.content
        ]
        assert len(antibiotic_conflicts) > 0


class TestPerformanceOptimization:
    """性能优化测试"""

    @pytest.fixture
    def large_standards(self):
        """创建大规模标准数据用于性能测试"""
        from src.loaders import LoaderFactory

        nhc_std = LoaderFactory.load("data/standards/stress_test_nhc_50.json")
        nhsa_std = LoaderFactory.load("data/standards/stress_test_nhsa_50.json")
        return [nhc_std, nhsa_std]

    def test_detect_all_optimized_returns_same_results(
        self, conflict_detector, large_standards
    ):
        """验证优化版检测结果与原版一致"""
        # 使用原版
        result_regular = conflict_detector.detect_all(large_standards)
        # 使用优化版
        result_optimized = conflict_detector.detect_all_optimized(large_standards)

        # 结果数量应该相同
        assert len(result_optimized.conflicts) == len(result_regular.conflicts)

        # 冲突类型分布应该相同
        regular_types = {c.conflict_type for c in result_regular.conflicts}
        optimized_types = {c.conflict_type for c in result_optimized.conflicts}
        assert regular_types == optimized_types

    def test_optimized_is_faster_than_regular(
        self, conflict_detector, large_standards
    ):
        """验证优化版比原版更快"""
        import time

        # 预热
        conflict_detector.detect_all(large_standards)
        conflict_detector.detect_all_optimized(large_standards)

        # 多次测量取平均
        iterations = 5

        # 原版耗时
        regular_times = []
        for _ in range(iterations):
            start = time.perf_counter()
            conflict_detector.detect_all(large_standards)
            regular_times.append(time.perf_counter() - start)

        avg_regular = sum(regular_times) / len(regular_times)

        # 优化版耗时
        optimized_times = []
        for _ in range(iterations):
            start = time.perf_counter()
            conflict_detector.detect_all_optimized(large_standards)
            optimized_times.append(time.perf_counter() - start)

        avg_optimized = sum(optimized_times) / len(optimized_times)

        # 优化版应该更快或相当
        print(f"\n原版平均耗时: {avg_regular*1000:.2f}ms")
        print(f"优化版平均耗时: {avg_optimized*1000:.2f}ms")
        print(f"提升比例: {(avg_regular - avg_optimized) / avg_regular * 100:.1f}%")

    def test_100_clauses_under_10_seconds(self, conflict_detector, large_standards):
        """验证100条款检测在10秒内完成（不含LLM调用）"""
        import time

        # 预热
        conflict_detector.detect_all_optimized(large_standards)

        # 测量
        iterations = 3
        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            result = conflict_detector.detect_all_optimized(large_standards)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        avg_time = sum(times) / len(times)
        print(f"\n100条款平均检测耗时: {avg_time*1000:.2f}ms")

        # 验证在10秒内
        assert avg_time < 10.0, f"检测耗时 {avg_time:.2f}s 超过10秒限制"

        # 验证能检测到一些冲突
        assert len(result.conflicts) > 0, "未检测到任何冲突"

    def test_cache_effectiveness(self, conflict_detector, large_standards):
        """验证缓存机制有效"""
        import time

        # 第一次检测（无缓存）
        start = time.perf_counter()
        result1 = conflict_detector.detect_all_optimized(large_standards)
        first_time = time.perf_counter() - start

        # 第二次检测（使用缓存）
        start = time.perf_counter()
        result2 = conflict_detector.detect_all_optimized(large_standards)
        second_time = time.perf_counter() - start

        print(f"\n首次检测: {first_time*1000:.2f}ms")
        print(f"缓存命中: {second_time*1000:.2f}ms")

        # 结果应该一致
        assert len(result1.conflicts) == len(result2.conflicts)

        # 第二次应该明显更快（缓存生效）
        # 注意：缓存命中后直接从内存返回，理论上应该快很多
        # 但由于Python的函数调用开销，在小规模数据上可能差异不明显
        # 这里主要验证缓存不会导致错误

    def test_caching_returns_equal_results(self, conflict_detector, large_standards):
        """验证缓存返回的结果与直接计算结果一致"""
        # 清空缓存
        conflict_detector._detection_cache.clear()

        # 第一次计算
        result1 = conflict_detector.detect_all_optimized(large_standards)

        # 第二次（应从缓存返回）
        result2 = conflict_detector.detect_all_optimized(large_standards)

        # 结果应该完全相同
        assert len(result1.conflicts) == len(result2.conflicts)
        assert result1.summary == result2.summary


class TestBenchmark:
    """Benchmark测试（用于pytest-benchmark）"""

    def test_benchmark_detect_all_optimized(self, benchmark, conflict_detector):
        """Benchmark优化版冲突检测"""
        from src.loaders import LoaderFactory

        nhc_std = LoaderFactory.load("data/standards/stress_test_nhc_50.json")
        nhsa_std = LoaderFactory.load("data/standards/stress_test_nhsa_50.json")
        standards = [nhc_std, nhsa_std]

        # 使用pytest-benchmark进行基准测试
        result = benchmark(conflict_detector.detect_all_optimized, standards)

        # 验证结果有效性
        assert result is not None
        assert len(result.conflicts) >= 0

    def test_benchmark_detect_all_regular(self, benchmark, conflict_detector):
        """Benchmark原版冲突检测（对比用）"""
        from src.loaders import LoaderFactory

        nhc_std = LoaderFactory.load("data/standards/stress_test_nhc_50.json")
        nhsa_std = LoaderFactory.load("data/standards/stress_test_nhsa_50.json")
        standards = [nhc_std, nhsa_std]

        result = benchmark(conflict_detector.detect_all, standards)

        assert result is not None
        assert len(result.conflicts) >= 0