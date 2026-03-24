"""
基于规则的NLP条款解析器
从监管标准文本中提取关键词、阈值、触发条件等结构化信息
"""
import re

from .models import Clause


class ClauseParser:
    """条款解析器：从文本中提取结构化信息"""

    # 比较运算符模式
    COMPARISON_PATTERNS = [
        # 不超过/不低于/应大于/应小于/须大于/须小于 等
        (r'不超过|不低于|应大于|应小于|须大于|须小于|不得大于|不得小于', 'comparison'),
        # 不超过X%、不低于X%等（带数值的比较）
        (r'(不超过|不低于|应大于|应小于|须大于|须小于)\s*(\d+(?:\.\d+)?)\s*(%?|倍?|次?|天|人|元|小时|分钟)?', 'comparison_value'),
    ]

    # 否定词/禁止词模式
    NEGATION_PATTERNS = [
        (r'禁止', 'prohibition'),
        (r'不得', 'prohibition'),
        (r'严禁', 'prohibition'),
        (r'必须不', 'prohibition'),
        (r'不应', 'prohibition'),
        (r'不准', 'prohibition'),
        (r'不允许', 'prohibition'),
    ]

    # 条件句模式
    CONDITION_PATTERNS = [
        (r'当(?:若|假如|要是)([^,，]+?)(?:时|的情况下|的话)', 'condition_if'),
        (r'若([^,，]+?)[，,]?则', 'condition_then'),
        (r'当([^,，]+?)(?:时|情况下)', 'condition_when'),
        (r'(?:除非|除[^,，]+?外)', 'condition_unless'),
    ]

    # 阈值数字模式
    THRESHOLD_NUMBER_PATTERN = re.compile(
        r'(\d+(?:\.\d+)?)\s*(%|倍|次|天|人|元|小时|分钟|秒|ddds?|DDDs?|床|人次|件|种)?'
    )

    # 关键词列表（用于预提取）
    DOMAIN_KEYWORDS = [
        # 药品相关
        '抗生素', '抗菌药物', '抗感染', '激素', '止痛', '镇静', '化疗', '生物制品',
        '血液制品', '白蛋白', '免疫球蛋白', '碳青霉烯', '喹诺酮', '头孢', '青霉素',
        # 计费相关
        '分解收费', '重复收费', '自立项目', '超标准收费', '串换项目', '虚记',
        '分解住院', '挂床', '冒名', '虚假', '过度', '不合规',
        # 诊断相关
        '主诊断', '副诊断', '手术操作', '入院记录', '病程记录', '出院小结',
        '诊断', '治疗', '手术', '麻醉', '输血', '护理',
        # 病历相关
        '病历', '医嘱', '处方', '申请单', '报告单', '知情同意', '告知',
        # 指标相关
        '使用强度', '费用占比', '药占比', '耗占比', '检查占比', '住院天数',
        '床位周转', '再入院率', '死亡率', '感染率', '并发症',
        # DRG/DIP相关
        'DRG', 'DIP', '分组', '权重', '费率', '支付', '结算', '限额',
        '限定支付', '支付限制', '审核规则', '智能审核',
    ]

    def __init__(self):
        """初始化解析器"""
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """预编译正则表达式以提升性能"""
        self._comparison_re = []
        for pattern, ptype in self.COMPARISON_PATTERNS:
            self._comparison_re.append((re.compile(pattern, re.IGNORECASE), ptype))

        self._negation_re = []
        for pattern, ptype in self.NEGATION_PATTERNS:
            self._negation_re.append((re.compile(pattern, re.IGNORECASE), ptype))

        self._condition_re = []
        for pattern, ptype in self.CONDITION_PATTERNS:
            self._condition_re.append((re.compile(pattern, re.IGNORECASE), ptype))

    def parse(self, text: str) -> dict:
        """
        解析文本，提取结构化信息

        Args:
            text: 条款文本内容

        Returns:
            dict: 包含 keywords, thresholds, conditions, negations 的字典
        """
        if not text:
            return {
                'keywords': [],
                'thresholds': {},
                'conditions': [],
                'negations': [],
                'has_negation': False,
            }

        keywords = self._extract_keywords(text)
        thresholds = self._extract_thresholds(text)
        conditions = self._extract_conditions(text)
        negations = self._extract_negations(text)

        return {
            'keywords': keywords,
            'thresholds': thresholds,
            'conditions': conditions,
            'negations': negations,
            'has_negation': len(negations) > 0,
        }

    def _extract_keywords(self, text: str) -> list[str]:
        """提取领域关键词"""
        found = []
        text_lower = text.lower()
        for keyword in self.DOMAIN_KEYWORDS:
            if keyword.lower() in text_lower:
                found.append(keyword)
        return found

    def _extract_thresholds(self, text: str) -> dict[str, any]:
        """提取阈值信息"""
        thresholds = {}

        # 提取比较表达式和阈值
        for pattern, ptype in self._comparison_re:
            matches = pattern.finditer(text, re.IGNORECASE)
            for match in matches:
                threshold_key = f'threshold_{len(thresholds)}'
                if ptype == 'comparison_value' and match.groups():
                    groups = match.groups()
                    thresholds[threshold_key] = {
                        'type': ptype,
                        'operator': groups[0] if groups[0] else match.group(),
                        'value': float(groups[1]) if groups[1] else None,
                        'unit': groups[2] if len(groups) > 2 and groups[2] else '',
                        'position': match.start(),
                    }
                else:
                    thresholds[threshold_key] = {
                        'type': ptype,
                        'match': match.group(),
                        'position': match.start(),
                    }

        # 提取数字型阈值
        number_matches = self.THRESHOLD_NUMBER_PATTERN.finditer(text)
        for match in number_matches:
            value = float(match.group(1))
            unit = match.group(2) or ''

            # 判断阈值的方向（大于/小于/等于）
            context_start = max(0, match.start() - 10)
            context = text[context_start:match.end() + 10]

            direction = self._determine_threshold_direction(context)

            threshold_key = f'numeric_{len([k for k in thresholds if k.startswith("numeric")])}'
            thresholds[threshold_key] = {
                'type': 'numeric',
                'value': value,
                'unit': unit,
                'direction': direction,
                'position': match.start(),
            }

        # 特定阈值模式
        specific_patterns = [
            # ≤40DDDs / ≤ 40 DDDs
            (r'≤\s*(\d+(?:\.\d+)?)\s*(?:DDDs?|ddds?)', 'antibiotic_intensity'),
            # ≤30天、≥7天
            (r'[≤≥]\s*(\d+(?:\.\d+)?)\s*天', 'days'),
            # ≤60%
            (r'[≤≥]\s*(\d+(?:\.\d+)?)\s*%', 'percentage'),
            # 不超过X元
            (r'不超(?:过)?\s*(\d+(?:\.\d+)?)\s*元', 'amount'),
        ]

        for pattern, ttype in specific_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                threshold_key = f'{ttype}_{len([k for k in thresholds if k.startswith(ttype)])}'
                thresholds[threshold_key] = {
                    'type': ttype,
                    'value': float(match.group(1)),
                    'match': match.group(),
                    'position': match.start(),
                }

        return thresholds

    def _determine_threshold_direction(self, context: str) -> str:
        """根据上下文判断阈值的方向"""
        context_lower = context.lower()

        if re.search(r'(?:不大?|不超?|低于?|小于?|少于?)', context_lower):
            return 'lte'  # less than or equal
        elif re.search(r'(?:不低?|大于?|多于?|高于?)', context_lower):
            return 'gte'  # greater than or equal
        elif re.search(r'(?:等于?|＝|exactly)', context_lower):
            return 'eq'
        elif re.search(r'(?:大?(?:于|等)|多|高|超)', context_lower):
            return 'gt'
        elif re.search(r'(?:小(?:于|等)|少|低)', context_lower):
            return 'lt'

        return 'unknown'

    def _extract_conditions(self, text: str) -> list[dict]:
        """提取条件触发信息"""
        conditions = []

        for pattern, ctype in self._condition_re:
            matches = pattern.finditer(text)
            for match in matches:
                condition_text = match.group()
                conditions.append({
                    'type': ctype,
                    'text': condition_text,
                    'position': match.start(),
                })

        return conditions

    def _extract_negations(self, text: str) -> list[dict]:
        """提取否定词/禁止词"""
        negations = []

        for pattern, ntype in self._negation_re:
            matches = pattern.finditer(text)
            for match in matches:
                negations.append({
                    'type': ntype,
                    'text': match.group(),
                    'position': match.start(),
                })

        return negations

    def parse_clause(self, clause: Clause) -> Clause:
        """
        解析 Clause 对象，更新其 keywords 和 thresholds

        Args:
            clause: 原始 Clause 对象

        Returns:
            Clause: 更新后的 Clause 对象（原始对象也被就地修改）
        """
        parsed = self.parse(clause.content)

        # 合并关键词（去重）
        all_keywords = list(set(clause.keywords + parsed['keywords']))

        # 更新阈值
        if parsed['thresholds']:
            # 如果 clause 已有阈值，合并（新的覆盖旧的）
            merged_thresholds = dict(clause.thresholds)
            merged_thresholds.update(parsed['thresholds'])
        else:
            merged_thresholds = parsed['thresholds']

        # 标记潜在冲突
        has_conflict_potential = (
            parsed['has_negation'] or
            len(parsed['thresholds']) > 1 or
            len(parsed['conditions']) > 0
        )

        # 更新 clause 属性
        clause.keywords = all_keywords
        clause.thresholds = merged_thresholds
        clause.conflict_potential = clause.conflict_potential or has_conflict_potential

        return clause

    def parse_batch(self, clauses: list[Clause]) -> list[Clause]:
        """
        批量解析条款

        Args:
            clauses: Clause 对象列表

        Returns:
            list[Clause]: 解析后的 Clause 列表
        """
        return [self.parse_clause(clause) for clause in clauses]


def parse_clause_content(content: str) -> dict:
    """
    便捷函数：解析文本内容

    Args:
        content: 条款文本

    Returns:
        dict: 解析结果
    """
    parser = ClauseParser()
    return parser.parse(content)
