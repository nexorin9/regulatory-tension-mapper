"""
LLM冲突解释器
使用LLM对检测到的冲突进行自然语言解释，生成通俗易懂的冲突说明和整改建议
"""
import os
import json
from typing import Optional
from dataclasses import dataclass

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from .models import Conflict, ConflictType, Severity


@dataclass
class LLMConfig:
    """LLM配置"""
    api_key: str = ""
    api_url: str = ""  # OpenAI兼容端点
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 1024
    temperature: float = 0.7


@dataclass
class ConflictExplanation:
    """冲突解释结果"""
    conflict_id: str
    explanation: str  # 冲突原因解释
    impact: str  # 对医院的影响
    recommendation: str  # 整改建议
    raw_response: str = ""  # 原始LLM响应

    def to_dict(self) -> dict:
        return {
            "conflict_id": self.conflict_id,
            "explanation": self.explanation,
            "impact": self.impact,
            "recommendation": self.recommendation,
            "raw_response": self.raw_response,
        }


class LLMExplainer:
    """LLM冲突解释器"""

    # 冲突类型中文名称映射
    CONFLICT_TYPE_NAMES = {
        ConflictType.DIRECT_CONTRADICTION: "直接矛盾",
        ConflictType.CALIBER_INCONSISTENCY: "口径不一致",
        ConflictType.THRESHOLD_MISMATCH: "阈值不匹配",
        ConflictType.CONDITION_CONFLICT: "条件冲突",
        ConflictType.SEMANTIC_OVERLAP: "语义重叠",
    }

    # 严重程度中文名称映射
    SEVERITY_NAMES = {
        Severity.CRITICAL: "严重",
        Severity.WARNING: "警告",
        Severity.INFO: "提示",
    }

    # 规则模板（当LLM不可用时使用）
    FALLBACK_TEMPLATES = {
        ConflictType.DIRECT_CONTRADICTION: {
            "explanation": "卫健委与医保局标准对同一事项给出了直接矛盾的要求，一方允许/鼓励，另一方禁止/限制。",
            "impact": "医院在执行时面临两难境地，可能导致合规风险。",
            "recommendation": "建议优先满足更严格的监管要求，同时保留充分的说明文档以备审计。",
        },
        ConflictType.CALIBER_INCONSISTENCY: {
            "explanation": "两套标准使用不同的计算口径或评估维度，虽然指标名称相似但实际含义不同。",
            "impact": "可能导致医院在应对不同监管检查时需要满足多套标准，增加管理复杂度。",
            "recommendation": "建议同时满足两套口径的要求，建立双口径监测体系。",
        },
        ConflictType.THRESHOLD_MISMATCH: {
            "explanation": "两套标准对同一指标设置了不同的高限或低限要求，形成约束条件的不匹配。",
            "impact": "当医院按一方标准控制指标时，可能触发另一方的审核机制。",
            "recommendation": "建议按照更严格的标准执行，同时监控另一标准的阈值边界。",
        },
        ConflictType.CONDITION_CONFLICT: {
            "explanation": "两套标准在触发条件或适用场景上存在重叠但不完全一致的规定。",
            "impact": "可能导致某些操作在一种情况下合规，在另一种情况下不合规。",
            "recommendation": "建议仔细评估操作场景，确保同时满足两套标准的条件要求。",
        },
        ConflictType.SEMANTIC_OVERLAP: {
            "explanation": "两套标准涉及的管理目标有重叠部分，但侧重点和实现路径不完全一致。",
            "impact": "可能需要同时满足两套标准的要求，增加协调成本。",
            "recommendation": "建议在执行时综合考虑两套标准的目标，寻找共同满足的方案。",
        },
    }

    def __init__(self, config: Optional[LLMConfig] = None):
        """
        初始化LLM解释器

        Args:
            config: LLM配置，若为None则从环境变量加载
        """
        self.config = config or self._load_config_from_env()
        self._client = None

    def _load_config_from_env(self) -> LLMConfig:
        """从环境变量加载配置"""
        config = LLMConfig()

        # 优先从环境变量读取
        config.api_key = os.getenv("ANTHROPIC_API_KEY", "")

        # 支持OpenAI兼容端点
        config.api_url = os.getenv("OPENAI_API_URL", os.getenv("API_URL", ""))

        # 模型配置
        config.model = os.getenv("LLM_MODEL", config.model)

        return config

    def _get_client(self):
        """获取LLM客户端"""
        if self._client is not None:
            return self._client

        if not self.config.api_key:
            return None

        if ANTHROPIC_AVAILABLE and not self.config.api_url:
            # 使用Anthropic官方API
            self._client = anthropic.Anthropic(api_key=self.config.api_key)
        else:
            # 使用OpenAI兼容端点
            try:
                from openai import OpenAI
                self._client = OpenAI(
                    api_key=self.config.api_key,
                    base_url=self.config.api_url or None,
                )
            except ImportError:
                self._client = None

        return self._client

    def build_conflict_prompt(self, conflict: Conflict) -> str:
        """
        为冲突构造LLM提示词

        Args:
            conflict: 冲突对象

        Returns:
            str: 构造的提示词
        """
        conflict_type_name = self.CONFLICT_TYPE_NAMES.get(
            conflict.conflict_type, conflict.conflict_type.value
        )
        severity_name = self.SEVERITY_NAMES.get(conflict.severity, conflict.severity.value)

        # 获取条款A信息
        clause_a = conflict.clause_a
        clause_a_info = f"【{clause_a.code}】{clause_a.title}\n内容：{clause_a.content}"

        # 获取条款B信息
        clause_b = conflict.clause_b
        clause_b_info = f"【{clause_b.code}】{clause_b.title}\n内容：{clause_b.content}"

        prompt = f"""你是一位医院合规管理专家，擅长解读卫健委和医保局监管标准的差异。

## 冲突背景

当前发现了一条监管标准间的张力（冲突），详情如下：

### 冲突基本信息
- **冲突类型**：{conflict_type_name}
- **严重程度**：{severity_name}
- **当前描述**：{conflict.description}
- **初步建议**：{conflict.recommendation}

### 条款A（通常为卫健委标准）
{clause_a_info}

### 条款B（通常为医保局标准）
{clause_b_info}

## 任务要求

请分析上述冲突，生成一份清晰、易懂的解释，包含：

1. **冲突原因**：用通俗的语言解释为什么这两条标准会产生张力，什么情况下会触发这个问题
2. **对医院的影响**：站在医院管理者的角度，说明这个问题可能带来什么风险或麻烦
3. **整改建议**：给出具体、可操作的整改建议，帮助医院化解这个张力

## 输出格式
请用JSON格式输出，结构如下：
```json
{{
  "explanation": "冲突原因说明",
  "impact": "对医院的影响",
  "recommendation": "整改建议"
}}
```

注意：
- 使用简体中文
- 语言要通俗易懂，适合医院管理层阅读
- 建议要具体可操作
- 不要添加额外的解释或说明，直接输出JSON
"""
        return prompt

    def explain_conflict(self, conflict: Conflict) -> ConflictExplanation:
        """
        对单个冲突生成LLM解释

        Args:
            conflict: 冲突对象

        Returns:
            ConflictExplanation: 解释结果
        """
        client = self._get_client()

        if client is None:
            # 使用规则模板
            return self._explain_with_template(conflict)

        try:
            prompt = self.build_conflict_prompt(conflict)

            # 尝试Anthropic API
            if isinstance(client, anthropic.Anthropic):
                response = client.messages.create(
                    model=self.config.model,
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                    messages=[{"role": "user", "content": prompt}],
                )
                raw_response = response.content[0].text
            else:
                # OpenAI兼容端点
                response = client.chat.completions.create(
                    model=self.config.model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                )
                raw_response = response.choices[0].message.content

            # 解析JSON响应
            explanation = self._parse_llm_response(raw_response)

            return ConflictExplanation(
                conflict_id=conflict.id,
                explanation=explanation.get("explanation", conflict.description),
                impact=explanation.get("impact", ""),
                recommendation=explanation.get("recommendation", conflict.recommendation),
                raw_response=raw_response,
            )

        except Exception as e:
            # 调用失败时使用规则模板
            fallback = self._explain_with_template(conflict)
            fallback.raw_response = f"[LLM调用失败: {str(e)}]"
            return fallback

    def _parse_llm_response(self, response: str) -> dict:
        """解析LLM响应，提取JSON内容"""
        # 尝试提取JSON代码块
        import re
        json_match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试直接解析整个响应
            json_str = response.strip()

        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # 尝试查找JSON对象
            json_match = re.search(r"\{.*\}", response, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass
            return {}

    def _explain_with_template(self, conflict: Conflict) -> ConflictExplanation:
        """使用规则模板生成解释"""
        template = self.FALLBACK_TEMPLATES.get(
            conflict.conflict_type,
            {
                "explanation": conflict.description,
                "impact": "该冲突可能对医院的合规管理带来挑战。",
                "recommendation": conflict.recommendation or "建议相关科室谨慎处理，必要时咨询监管部门。",
            }
        )

        # 根据严重程度调整影响描述
        impact = template["impact"]
        if conflict.severity == Severity.CRITICAL:
            impact = "【严重风险】" + impact
        elif conflict.severity == Severity.WARNING:
            impact = "【需要注意】" + impact

        return ConflictExplanation(
            conflict_id=conflict.id,
            explanation=template["explanation"],
            impact=impact,
            recommendation=template["recommendation"],
            raw_response="[规则模板生成]",
        )

    def explain_batch(
        self, conflicts: list[Conflict], use_concurrency: bool = True
    ) -> list[ConflictExplanation]:
        """
        批量解释所有冲突

        Args:
            conflicts: 冲突列表
            use_concurrency: 是否使用并发调用

        Returns:
            list[ConflictExplanation]: 解释结果列表
        """
        if use_concurrency:
            return self._explain_batch_concurrent(conflicts)
        else:
            return [self.explain_conflict(c) for c in conflicts]

    def _explain_batch_concurrent(
        self, conflicts: list[Conflict]
    ) -> list[ConflictExplanation]:
        """使用并发方式批量解释冲突"""
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed
        except ImportError:
            # Python 3.11及之前版本
            return self.explain_batch(conflicts, use_concurrency=False)

        results = []
        with ThreadPoolExecutor(max_workers=5) as executor:
            future_to_conflict = {
                executor.submit(self.explain_conflict, conflict): conflict
                for conflict in conflicts
            }

            for future in as_completed(future_to_conflict):
                conflict = future_to_conflict[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    # 出错时使用模板
                    fallback = self._explain_with_template(conflict)
                    fallback.raw_response = f"[并发执行失败: {str(e)}]"
                    results.append(fallback)

        # 按原始顺序返回
        id_to_result = {r.conflict_id: r for r in results}
        return [id_to_result.get(c.id, self._explain_with_template(c)) for c in conflicts]

    def explain_with_fallback(
        self, conflicts: list[Conflict]
    ) -> list[ConflictExplanation]:
        """
        解释冲突，优先尝试LLM，失败时自动降级到规则模板

        Args:
            conflicts: 冲突列表

        Returns:
            list[ConflictExplanation]: 解释结果列表
        """
        return self.explain_batch(conflicts, use_concurrency=False)


def explain_conflicts(conflicts: list[Conflict]) -> list[ConflictExplanation]:
    """
    便捷函数：对冲突列表生成解释

    Args:
        conflicts: 冲突列表

    Returns:
        list[ConflictExplanation]: 解释结果列表
    """
    explainer = LLMExplainer()
    return explainer.explain_batch(conflicts)
