"""
NLP条款解析器单元测试
"""
import pytest
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.parser import ClauseParser, parse_clause_content
from src.models import Clause, Standard, StandardSource


class TestClauseParser:
    """ClauseParser 单元测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.parser = ClauseParser()

    # === 关键词提取测试 ===

    def test_extract_keywords_antibiotic(self):
        """测试抗生素关键词提取"""
        text = "碳青霉烯类抗菌药物使用强度应不超过40DDDs"
        result = self.parser.parse(text)
        assert '抗菌药物' in result['keywords']
        # 碳青霉烯是抗菌药物的一类
        assert '碳青霉烯' in result['keywords']

    def test_extract_keywords_billing(self):
        """测试计费相关关键词提取"""
        text = "禁止分解收费、重复收费、自立项目收费"
        result = self.parser.parse(text)
        assert '分解收费' in result['keywords']
        assert '重复收费' in result['keywords']

    def test_extract_keywords_drg(self):
        """测试DRG相关关键词提取"""
        text = "DRG分组规则、支付限额、限定支付药品"
        result = self.parser.parse(text)
        assert 'DRG' in result['keywords']
        assert '分组' in result['keywords']
        assert '支付' in result['keywords']

    def test_extract_keywords_empty(self):
        """测试空文本关键词提取"""
        result = self.parser.parse("")
        assert result['keywords'] == []

    # === 阈值提取测试 ===

    def test_extract_threshold_ddds(self):
        """测试DDDs阈值提取"""
        text = "抗菌药物使用强度应不超过40DDDs"
        result = self.parser.parse(text)
        thresholds = result['thresholds']
        # 应能提取到数值 40
        numeric_values = [v['value'] for k, v in thresholds.items() if v['type'] == 'numeric']
        assert 40 in numeric_values

    def test_extract_threshold_days(self):
        """测试天数阈值提取"""
        text = "住院天数不超过30天"
        result = self.parser.parse(text)
        thresholds = result['thresholds']
        numeric_values = [v['value'] for k, v in thresholds.items() if v['type'] == 'numeric']
        assert 30 in numeric_values

    def test_extract_threshold_percentage(self):
        """测试百分比阈值提取"""
        text = "药占比应不超过60%"
        result = self.parser.parse(text)
        thresholds = result['thresholds']
        numeric_values = [v['value'] for k, v in thresholds.items() if v['type'] == 'numeric']
        assert 60 in numeric_values

    def test_extract_threshold_comparison_words(self):
        """测试比较词阈值提取"""
        text = "不超过、不低于、应大于、须小于"
        result = self.parser.parse(text)
        thresholds = result['thresholds']
        # 应包含 comparison 类型
        comparison_types = [v['type'] for v in thresholds.values()]
        assert 'comparison' in comparison_types

    def test_extract_threshold_amount(self):
        """测试金额阈值提取"""
        text = "单次费用不超过10000元"
        result = self.parser.parse(text)
        thresholds = result['thresholds']
        numeric_values = [v['value'] for k, v in thresholds.items() if v['type'] == 'numeric']
        assert 10000 in numeric_values

    # === 否定词提取测试 ===

    def test_extract_negation_prohibition(self):
        """测试禁止词提取"""
        text = "严禁分解收费、不得自立项目、禁止虚记"
        result = self.parser.parse(text)
        negations = result['negations']
        assert len(negations) >= 3
        negation_texts = [n['text'] for n in negations]
        assert '严禁' in negation_texts
        assert '不得' in negation_texts
        assert '禁止' in negation_texts

    def test_extract_negation_empty(self):
        """测试无否定词文本"""
        text = "鼓励使用基本药物"
        result = self.parser.parse(text)
        assert result['negations'] == []
        assert result['has_negation'] is False

    def test_extract_negation_compound(self):
        """测试复合否定词"""
        text = "必须不禁用、不得不少用"
        result = self.parser.parse(text)
        assert result['has_negation'] is True

    # === 条件句提取测试 ===

    def test_extract_condition_when(self):
        """测试条件句-当...时"""
        text = "当患者使用碳青霉烯类药物时，需提供药敏结果"
        result = self.parser.parse(text)
        assert len(result['conditions']) > 0
        condition_types = [c['type'] for c in result['conditions']]
        assert 'condition_when' in condition_types or 'condition_if' in condition_types

    def test_extract_condition_if_then(self):
        """测试条件句-若...则"""
        text = "若诊断为胆囊炎，则须匹配胆囊切除术操作"
        result = self.parser.parse(text)
        assert len(result['conditions']) > 0

    def test_extract_condition_empty(self):
        """测试无条件句文本"""
        text = "所有医疗机构应当遵守本规定"
        result = self.parser.parse(text)
        # 本规定不属于条件句
        assert len(result['conditions']) == 0

    # === parse_clause 测试 ===

    def test_parse_clause_updates_keywords(self):
        """测试parse_clause更新关键词"""
        clause = Clause(
            id="c001",
            standard_id="std001",
            code="R001",
            title="抗菌药物使用",
            content="碳青霉烯类抗菌药物使用强度应不超过40DDDs",
            keywords=["抗菌药物"],
            thresholds={},
            conflict_potential=False,
        )
        updated = self.parser.parse_clause(clause)
        assert "抗菌药物" in updated.keywords
        # 碳青霉烯被提取为关键词
        assert "碳青霉烯" in updated.keywords

    def test_parse_clause_updates_thresholds(self):
        """测试parse_clause更新阈值"""
        clause = Clause(
            id="c001",
            standard_id="std001",
            code="R001",
            title="抗菌药物使用",
            content="碳青霉烯类抗菌药物使用强度应不超过40DDDs",
            keywords=[],
            thresholds={},
            conflict_potential=False,
        )
        updated = self.parser.parse_clause(clause)
        assert len(updated.thresholds) > 0

    def test_parse_clause_sets_conflict_potential(self):
        """测试parse_clause标记潜在冲突"""
        clause = Clause(
            id="c001",
            standard_id="std001",
            code="R001",
            title="抗菌药物使用",
            content="碳青霉烯类抗菌药物使用强度应不超过40DDDs",
            keywords=[],
            thresholds={},
            conflict_potential=False,
        )
        updated = self.parser.parse_clause(clause)
        # 包含阈值，标记为潜在冲突
        assert updated.conflict_potential is True

    def test_parse_clause_merges_existing_data(self):
        """测试parse_clause合并已有数据"""
        clause = Clause(
            id="c001",
            standard_id="std001",
            code="R001",
            title="抗菌药物使用",
            content="碳青霉烯类抗菌药物使用强度应不超过40DDDs",
            keywords=["现有关键词"],
            thresholds={'existing': {'type': 'test', 'value': 1}},
            conflict_potential=False,
        )
        updated = self.parser.parse_clause(clause)
        assert "现有关键词" in updated.keywords
        assert "existing" in updated.thresholds

    # === parse_batch 测试 ===

    def test_parse_batch_multiple_clauses(self):
        """测试批量解析多个条款"""
        clauses = [
            Clause(
                id=f"c{i:03d}",
                standard_id="std001",
                code=f"R{i:03d}",
                title=f"条款{i}",
                content="碳青霉烯类抗菌药物使用强度应不超过40DDDs",
                keywords=[],
                thresholds={},
                conflict_potential=False,
            )
            for i in range(1, 4)
        ]
        results = self.parser.parse_batch(clauses)
        assert len(results) == 3
        for clause in results:
            assert clause.conflict_potential is True

    # === 边界情况测试 ===

    def test_parse_empty_content(self):
        """测试空内容"""
        result = self.parser.parse("")
        assert result['keywords'] == []
        assert result['thresholds'] == {}
        assert result['conditions'] == []
        assert result['negations'] == []
        assert result['has_negation'] is False

    def test_parse_none_content(self):
        """测试None内容"""
        result = self.parser.parse(None)
        assert result['keywords'] == []

    def test_parse_chinese_only(self):
        """测试纯中文无关键词"""
        text = "本规定自发布之日起施行"
        result = self.parser.parse(text)
        assert isinstance(result['keywords'], list)

    # === 便捷函数测试 ===

    def test_parse_clause_content_function(self):
        """测试便捷函数"""
        result = parse_clause_content("碳青霉烯类抗菌药物使用强度应不超过40DDDs")
        assert 'keywords' in result
        assert 'thresholds' in result
        assert 'conditions' in result
        assert 'negations' in result


class TestClauseParserIntegration:
    """集成测试：与实际标准数据一起测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.parser = ClauseParser()

    def test_parse_nhc_standard_clause(self):
        """测试解析卫健委标准条款"""
        # 模拟一条卫健委标准条款
        clause = Clause(
            id="nhc_c001",
            standard_id="nhc_regulation",
            code="NHC-2024-001",
            title="抗菌药物使用强度管理",
            content="碳青霉烯类抗菌药物使用强度应不超过40DDDs，当患者病情需要使用碳青霉烯类药物时，须提供药敏试验结果",
            keywords=[],
            thresholds={},
            conflict_potential=False,
        )
        updated = self.parser.parse_clause(clause)
        assert len(updated.keywords) > 0
        assert len(updated.thresholds) > 0
        assert updated.conflict_potential is True

    def test_parse_nhsa_standard_clause(self):
        """测试解析医保局标准条款"""
        # 模拟一条医保局标准条款
        clause = Clause(
            id="nhsa_c001",
            standard_id="nhsa_audit",
            code="NHSA-2024-001",
            title="限定支付药品审核",
            content="白蛋白限急救抢救使用，参保人员使用白蛋白须符合药品说明书适应症，禁止分解收费",
            keywords=[],
            thresholds={},
            conflict_potential=False,
        )
        # 先用parse获取has_negation信息
        parse_result = self.parser.parse(clause.content)
        updated = self.parser.parse_clause(clause)
        assert len(updated.keywords) > 0
        assert parse_result['has_negation'] is True
        assert updated.conflict_potential is True


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
