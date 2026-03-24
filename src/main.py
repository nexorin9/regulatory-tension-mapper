"""
模块化入口
提供可以被其他模块导入使用的函数
"""
from typing import Optional

from .loaders import DirectoryLoader, LoaderFactory
from .parser import ClauseParser
from .conflict_detector import ConflictDetector
from .llm_explainer import LLMExplainer, LLMConfig
from .visualizer import TensionVisualizer
from .models import Standard, TensionMap
from .strategy_advisor import generate_strategic_advice


def load_standards(
    nhc_file: Optional[str] = None,
    nhsa_file: Optional[str] = None,
    standards_dir: Optional[str] = None
) -> list[Standard]:
    """
    加载监管标准文件

    Args:
        nhc_file: 卫健委标准文件路径
        nhsa_file: 医保局标准文件路径
        standards_dir: 标准文件目录

    Returns:
        list[Standard]: 加载的标准列表
    """
    standards = []

    if standards_dir:
        dir_loader = DirectoryLoader()
        standards.extend(dir_loader.load_directory(standards_dir))

    if nhc_file:
        standards.append(LoaderFactory.load(nhc_file))

    if nhsa_file:
        standards.append(LoaderFactory.load(nhsa_file))

    return standards


def analyze_standards(
    standards: list[Standard],
    use_llm: bool = True,
    llm_config: Optional[LLMConfig] = None
) -> tuple[TensionMap, list]:
    """
    分析标准间的冲突

    Args:
        standards: 标准列表
        use_llm: 是否使用LLM解释
        llm_config: LLM配置

    Returns:
        tuple[TensionMap, list]: (张力地图, 解释列表)
    """
    # 解析条款
    parser = ClauseParser()
    for standard in standards:
        parser.parse_batch(standard.clauses)

    # 检测冲突
    detector = ConflictDetector()
    tension_map = detector.detect_all(standards)

    # 解释冲突
    explanations = []
    if tension_map.conflicts:
        if use_llm:
            explainer = LLMExplainer(llm_config) if llm_config else LLMExplainer()
        else:
            explainer = LLMExplainer()
        explanations = explainer.explain_batch(tension_map.conflicts)

    return tension_map, explanations


def generate_report(
    tension_map: TensionMap,
    explanations: list,
    output_dir: str = "./output"
) -> dict:
    """
    生成可视化报告

    Args:
        tension_map: 张力地图
        explanations: 解释列表
        output_dir: 输出目录

    Returns:
        dict: 保存的文件路径
    """
    visualizer = TensionVisualizer(tension_map)
    return visualizer.save_visualizations(output_dir)


def run_analysis(
    nhc_file: Optional[str] = None,
    nhsa_file: Optional[str] = None,
    standards_dir: Optional[str] = None,
    output_dir: str = "./output",
    use_llm: bool = True,
    llm_config: Optional[LLMConfig] = None
) -> dict:
    """
    运行完整分析流程

    Args:
        nhc_file: 卫健委标准文件路径
        nhsa_file: 医保局标准文件路径
        standards_dir: 标准文件目录
        output_dir: 输出目录
        use_llm: 是否使用LLM解释
        llm_config: LLM配置

    Returns:
        dict: 包含张力地图、解释和保存文件路径的字典
    """
    # 加载标准
    standards = load_standards(nhc_file, nhsa_file, standards_dir)

    # 分析
    tension_map, explanations = analyze_standards(standards, use_llm, llm_config)

    # 生成战略建议
    strategic_advice = None
    if tension_map.conflicts:
        strategic_advice = generate_strategic_advice(tension_map)

    # 生成报告
    saved_files = generate_report(tension_map, explanations, output_dir)

    return {
        "standards": standards,
        "tension_map": tension_map,
        "explanations": explanations,
        "strategic_advice": strategic_advice,
        "saved_files": saved_files,
    }


def generate_strategic_advice_main(tension_map: TensionMap) -> dict:
    """
    生成战略建议（便捷函数）

    Args:
        tension_map: 张力地图

    Returns:
        dict: 战略建议报告
    """
    return generate_strategic_advice(tension_map)