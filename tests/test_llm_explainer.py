"""
LLM冲突解释器测试
"""
import pytest
from unittest.mock import patch, MagicMock

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from src.models import (
    Clause,
    Standard,
    StandardSource,
    Conflict,
    ConflictType,
    Severity,
)
from src.llm_explainer import (
    LLMExplainer,
    LLMConfig,
    ConflictExplanation,
    explain_conflicts,
)


@pytest.fixture
def sample_conflict():
    """创建示例冲突"""
    clause_a = Clause(
        id="nhc_001",
        standard_id="nhc_std_001",
        code="R01",
        title="抗菌药物使用强度控制",
        content="抗菌药物使用强度应控制在不超过40DDDs",
        keywords=["抗菌药物", "DDDs", "使用强度"],
        thresholds={"max_ddds": 40},
    )

    clause_b = Clause(
        id="nhsa_001",
        standard_id="nhsa_std_001",
        code="A01",
        title="碳青霉烯类用药审核",
        content="碳青霉烯类抗菌药物需提供药敏结果方可支付",
        keywords=["碳青霉烯", "药敏", "抗菌药物"],
        thresholds={},
    )

    conflict = Conflict(
        id="conflict_0001",
        clause_a=clause_a,
        clause_b=clause_b,
        conflict_type=ConflictType.CALIBER_INCONSISTENCY,
        severity=Severity.INFO,
        description="卫健委关注抗菌药物使用强度（DDDs）指标，医保要求特殊级抗菌药物需提供药敏结果",
        recommendation="建议：使用特殊级抗菌药物时，确保取得药敏结果并详细记录",
    )

    return conflict


@pytest.fixture
def sample_conflicts(sample_conflict):
    """创建多个示例冲突"""
    clause_c = Clause(
        id="nhc_002",
        standard_id="nhc_std_001",
        code="R07",
        title="平均住院日控制",
        content="三级医院平均住院日应控制在8天以内",
        keywords=["平均住院日", "住院"],
        thresholds={"max_days": 8},
    )

    clause_d = Clause(
        id="nhsa_002",
        standard_id="nhsa_std_001",
        code="A03",
        title="住院天数异常审核",
        content="单次住院超过30天视为异常，需提交说明",
        keywords=["住院天数", "30天", "异常审核"],
        thresholds={"max_days": 30},
    )

    conflict2 = Conflict(
        id="conflict_0002",
        clause_a=clause_c,
        clause_b=clause_d,
        conflict_type=ConflictType.THRESHOLD_MISMATCH,
        severity=Severity.WARNING,
        description="卫健委要求平均住院日8天，医保以30天为异常审核标准",
        recommendation="建议：严格控制平均住院日，避免触发医保异常审核",
    )

    return [sample_conflict, conflict2]


class TestLLMConfig:
    """测试LLM配置"""

    def test_default_config(self):
        """测试默认配置"""
        config = LLMConfig()
        assert config.api_key == ""
        assert config.api_url == ""
        assert config.model == "claude-sonnet-4-20250514"
        assert config.max_tokens == 1024
        assert config.temperature == 0.7

    def test_custom_config(self):
        """测试自定义配置"""
        config = LLMConfig(
            api_key="test_key",
            api_url="https://api.test.com",
            model="gpt-4",
            max_tokens=2048,
            temperature=0.5,
        )
        assert config.api_key == "test_key"
        assert config.api_url == "https://api.test.com"
        assert config.model == "gpt-4"
        assert config.max_tokens == 2048
        assert config.temperature == 0.5


class TestConflictExplanation:
    """测试冲突解释结果"""

    def test_to_dict(self):
        """测试序列化"""
        explanation = ConflictExplanation(
            conflict_id="test_001",
            explanation="测试解释",
            impact="测试影响",
            recommendation="测试建议",
            raw_response="原始响应",
        )

        result = explanation.to_dict()
        assert result["conflict_id"] == "test_001"
        assert result["explanation"] == "测试解释"
        assert result["impact"] == "测试影响"
        assert result["recommendation"] == "测试建议"
        assert result["raw_response"] == "原始响应"


class TestLLMExplainer:
    """测试LLM解释器"""

    def test_init_default(self):
        """测试默认初始化"""
        explainer = LLMExplainer()
        assert explainer.config is not None
        assert isinstance(explainer.config, LLMConfig)

    def test_init_with_config(self):
        """测试使用自定义配置初始化"""
        config = LLMConfig(api_key="test_key", model="gpt-4")
        explainer = LLMExplainer(config)
        assert explainer.config.api_key == "test_key"
        assert explainer.config.model == "gpt-4"

    def test_conflict_type_names(self):
        """测试冲突类型名称映射"""
        explainer = LLMExplainer()
        assert explainer.CONFLICT_TYPE_NAMES[ConflictType.DIRECT_CONTRADICTION] == "直接矛盾"
        assert explainer.CONFLICT_TYPE_NAMES[ConflictType.CALIBER_INCONSISTENCY] == "口径不一致"
        assert explainer.CONFLICT_TYPE_NAMES[ConflictType.THRESHOLD_MISMATCH] == "阈值不匹配"
        assert explainer.CONFLICT_TYPE_NAMES[ConflictType.CONDITION_CONFLICT] == "条件冲突"
        assert explainer.CONFLICT_TYPE_NAMES[ConflictType.SEMANTIC_OVERLAP] == "语义重叠"

    def test_severity_names(self):
        """测试严重程度名称映射"""
        explainer = LLMExplainer()
        assert explainer.SEVERITY_NAMES[Severity.CRITICAL] == "严重"
        assert explainer.SEVERITY_NAMES[Severity.WARNING] == "警告"
        assert explainer.SEVERITY_NAMES[Severity.INFO] == "提示"

    def test_build_conflict_prompt(self, sample_conflict):
        """测试提示词构建"""
        explainer = LLMExplainer()
        prompt = explainer.build_conflict_prompt(sample_conflict)

        # 验证提示词包含关键信息
        assert "抗菌药物使用强度控制" in prompt
        assert "碳青霉烯类用药审核" in prompt
        assert "口径不一致" in prompt
        assert "提示" in prompt
        assert "卫健委" in prompt
        assert "医保局" in prompt

    def test_build_conflict_prompt_all_types(self, sample_conflict):
        """测试各类冲突类型的提示词构建"""
        explainer = LLMExplainer()

        for conflict_type in ConflictType:
            sample_conflict.conflict_type = conflict_type
            prompt = explainer.build_conflict_prompt(sample_conflict)
            assert len(prompt) > 0
            assert "冲突类型" in prompt

    def test_explain_conflict_without_api_key(self, sample_conflict):
        """测试无API key时使用规则模板"""
        explainer = LLMExplainer()
        result = explainer.explain_conflict(sample_conflict)

        assert isinstance(result, ConflictExplanation)
        assert result.conflict_id == "conflict_0001"
        assert len(result.explanation) > 0
        assert len(result.impact) > 0
        assert len(result.recommendation) > 0
        assert "[规则模板生成]" in result.raw_response

    @pytest.mark.skipif(not ANTHROPIC_AVAILABLE, reason="anthropic not installed")
    def test_explain_conflict_with_mock_anthropic(self, sample_conflict):
        """测试使用mock的Anthropic API"""
        config = LLMConfig(api_key="mock_key")
        explainer = LLMExplainer(config)

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text='{"explanation": "测试解释", "impact": "测试影响", "recommendation": "测试建议"}')]

        with patch.object(anthropic.Anthropic, 'messages') as mock_messages:
            mock_messages.create.return_value = mock_response

            # 重新初始化客户端
            explainer._client = None
            explainer._get_client()

            result = explainer.explain_conflict(sample_conflict)

            assert isinstance(result, ConflictExplanation)
            assert result.explanation == "测试解释"
            assert result.impact == "测试影响"
            assert result.recommendation == "测试建议"

    def test_parse_llm_response_with_json_block(self):
        """测试解析带JSON代码块的响应"""
        explainer = LLMExplainer()

        response = '''
        这里是一些说明文字。

        ```json
        {
            "explanation": "冲突原因说明",
            "impact": "对医院的影响",
            "recommendation": "整改建议"
        }
        ```

        这里是一些后续文字。
        '''

        result = explainer._parse_llm_response(response)
        assert result["explanation"] == "冲突原因说明"
        assert result["impact"] == "对医院的影响"
        assert result["recommendation"] == "整改建议"

    def test_parse_llm_response_with_json_object(self):
        """测试解析纯JSON对象响应"""
        explainer = LLMExplainer()

        response = '{"explanation": "说明1", "impact": "影响1", "recommendation": "建议1"}'

        result = explainer._parse_llm_response(response)
        assert result["explanation"] == "说明1"
        assert result["impact"] == "影响1"
        assert result["recommendation"] == "建议1"

    def test_parse_llm_response_invalid_json(self):
        """测试解析无效JSON"""
        explainer = LLMExplainer()

        response = "这不是有效的JSON格式"

        result = explainer._parse_llm_response(response)
        assert result == {}

    def test_explain_batch_sequential(self, sample_conflicts):
        """测试顺序批量解释"""
        explainer = LLMExplainer()
        results = explainer.explain_batch(sample_conflicts, use_concurrency=False)

        assert len(results) == 2
        assert all(isinstance(r, ConflictExplanation) for r in results)
        assert results[0].conflict_id == "conflict_0001"
        assert results[1].conflict_id == "conflict_0002"

    def test_explain_batch_concurrent(self, sample_conflicts):
        """测试并发批量解释"""
        explainer = LLMExplainer()
        results = explainer.explain_batch(sample_conflicts, use_concurrency=True)

        assert len(results) == 2
        assert all(isinstance(r, ConflictExplanation) for r in results)

    def test_explain_with_fallback(self, sample_conflicts):
        """测试降级解释"""
        explainer = LLMExplainer()
        results = explainer.explain_with_fallback(sample_conflicts)

        assert len(results) == 2
        assert all("[规则模板生成]" in r.raw_response for r in results)


class TestExplainConflictsFunction:
    """测试便捷函数"""

    def test_explain_conflicts(self, sample_conflicts):
        """测试explain_conflicts函数"""
        results = explain_conflicts(sample_conflicts)

        assert len(results) == 2
        assert all(isinstance(r, ConflictExplanation) for r in results)


class TestFallbackTemplates:
    """测试规则模板"""

    def test_all_conflict_types_have_templates(self):
        """测试所有冲突类型都有对应模板"""
        explainer = LLMExplainer()

        for conflict_type in ConflictType:
            assert conflict_type in explainer.FALLBACK_TEMPLATES
            template = explainer.FALLBACK_TEMPLATES[conflict_type]
            assert "explanation" in template
            assert "impact" in template
            assert "recommendation" in template

    def test_fallback_adds_severity_prefix(self, sample_conflict):
        """测试降级时根据严重程度添加前缀"""
        explainer = LLMExplainer()

        # CRITICAL级别
        sample_conflict.severity = Severity.CRITICAL
        result = explainer._explain_with_template(sample_conflict)
        assert "【严重风险】" in result.impact

        # WARNING级别
        sample_conflict.severity = Severity.WARNING
        result = explainer._explain_with_template(sample_conflict)
        assert "【需要注意】" in result.impact

        # INFO级别（无前缀）
        sample_conflict.severity = Severity.INFO
        result = explainer._explain_with_template(sample_conflict)
        assert "【" not in result.impact


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
