"""
CLI命令行入口
支持指定标准文件路径、输出目录、LLM选项，输出完整分析报告
"""
import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from .loaders import DirectoryLoader, LoaderFactory
from .parser import ClauseParser
from .conflict_detector import ConflictDetector
from .llm_explainer import LLMExplainer, LLMConfig
from .visualizer import TensionVisualizer
from .strategy_advisor import generate_strategic_advice

# 全局控制台实例
console = Console()
# 是否使用纯文本模式（无彩色输出）
use_plain = False
# 是否使用JSON Lines输出模式
use_jsonl = False


def get_console() -> Console:
    """获取控制台实例，支持plain模式"""
    if use_plain:
        return Console(no_color=True)
    return console


def print_progress(stages: list[str], current_stage: int, total: int) -> None:
    """
    显示分析各阶段进度

    Args:
        stages: 阶段名称列表
        current_stage: 当前阶段索引（从1开始）
        total: 总阶段数
    """
    if use_plain:
        print(f"[{'=' * 20}] 阶段 {current_stage}/{total}: {stages[current_stage - 1] if current_stage <= len(stages) else ''}")
        return

    c = console
    stage_name = stages[current_stage - 1] if current_stage <= len(stages) else f"阶段 {current_stage}"
    progress_bar = f"[bold cyan]{'█' * current_stage}{'░' * (total - current_stage)}[/bold cyan]"
    c.print(f"\n{progress_bar} [bold]阶段 {current_stage}/{total}[/bold] - [yellow]{stage_name}[/yellow]")


def print_conflict_table(conflicts: list, plain: bool = False) -> None:
    """
    用彩色表格展示冲突列表（severity着色）

    Args:
        conflicts: 冲突列表
        plain: 是否使用纯文本模式
    """
    if not conflicts:
        if plain or use_plain:
            print("未检测到冲突")
        else:
            console.print("[dim]未检测到冲突[/dim]")
        return

    if plain or use_plain:
        print(f"\n{'=' * 80}")
        print(f"{'序号':<6} {'严重程度':<10} {'冲突类型':<25} {'条款A':<15} {'条款B':<15}")
        print(f"{'=' * 80}")
        for i, conflict in enumerate(conflicts, 1):
            print(f"{i:<6} {conflict.severity.value:<10} {conflict.conflict_type.value:<25} "
                  f"{conflict.clause_a.code:<15} {conflict.clause_b.code:<15}")
        print(f"{'=' * 80}\n")
        return

    table = Table(title="[bold]冲突列表[/bold]", show_lines=True)

    table.add_column("序号", style="cyan", width=4, justify="right")
    table.add_column("严重程度", width=10, justify="center")
    table.add_column("冲突类型", style="white", width=25)
    table.add_column("条款A", style="magenta", width=15)
    table.add_column("条款B", style="magenta", width=15)
    table.add_column("描述（截断）", width=35)

    severity_styles = {
        "critical": "bold red",
        "warning": "bold yellow",
        "info": "bold blue"
    }

    conflict_type_labels = {
        "direct_contradiction": "直接矛盾",
        "caliber_inconsistency": "口径不一致",
        "threshold_mismatch": "阈值不匹配",
        "condition_conflict": "条件冲突",
        "semantic_overlap": "语义重叠"
    }

    for i, conflict in enumerate(conflicts, 1):
        severity_style = severity_styles.get(conflict.severity.value, "white")
        type_label = conflict_type_labels.get(conflict.conflict_type.value, conflict.conflict_type.value)
        desc = conflict.description[:30] + "..." if len(conflict.description) > 30 else conflict.description

        table.add_row(
            str(i),
            f"[{severity_style}]{conflict.severity.value.upper()}[/{severity_style}]",
            type_label,
            conflict.clause_a.code,
            conflict.clause_b.code,
            desc
        )

    console.print(table)
    console.print()


def print_summary_card(summary: dict, plain: bool = False) -> None:
    """
    用卡片样式展示总览统计

    Args:
        summary: 总览统计数据字典
        plain: 是否使用纯文本模式
    """
    total_conflicts = summary.get('total_conflicts', 0)
    by_type = summary.get('by_type', {})
    by_severity = summary.get('by_severity', {})

    if plain or use_plain:
        print(f"\n{'=' * 50}")
        print(f"总冲突数: {total_conflicts}")
        print("\n按冲突类型:")
        for ctype, count in by_type.items():
            print(f"  - {ctype}: {count}")
        print("\n按严重程度:")
        for severity, count in by_severity.items():
            print(f"  - {severity}: {count}")
        print(f"{'=' * 50}\n")
        return

    # 创建统计卡片
    critical_count = by_severity.get('critical', 0)
    warning_count = by_severity.get('warning', 0)
    info_count = by_severity.get('info', 0)

    summary_text = Text()
    summary_text.append(f"  总冲突数: [bold cyan]{total_conflicts}[/bold cyan]\n\n")

    summary_text.append("  [bold]按冲突类型:[/bold]\n")
    for ctype, count in by_type.items():
        summary_text.append(f"    • {ctype}: [yellow]{count}[/yellow]\n")

    summary_text.append("\n  [bold]按严重程度:[/bold]\n")
    if critical_count > 0:
        summary_text.append(f"    🔴 严重(Critical): [bold red]{critical_count}[/bold red]\n")
    if warning_count > 0:
        summary_text.append(f"    🟡 警告(Warning): [bold yellow]{warning_count}[/bold yellow]\n")
    if info_count > 0:
        summary_text.append(f"    🔵 提示(Info): [bold blue]{info_count}[/bold blue]\n")

    panel = Panel(
        summary_text,
        title="[bold]张力地图总览[/bold]",
        border_style="cyan",
        padding=(1, 2)
    )
    console.print(panel)
    console.print()


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="regulatory-tension-mapper",
        description="多监管张力映射器 - 检测卫健委与医保局监管标准之间的冲突",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 分析单个卫健委和医保局标准文件
  python -m src.cli --nhc-file data/standards/nhc.json --nhsa-file data/standards/nhsa.json

  # 使用目录批量加载标准
  python -m src.cli --standards-dir data/standards

  # 禁用LLM解释，仅用规则检测
  python -m src.cli --nhc-file data/standards/nhc.json --nhsa-file data/standards/nhsa.json --no-llm

  # 指定输出目录
  python -m src.cli --standards-dir data/standards --output-dir ./my_output

  # 输出JSON Lines格式
  python -m src.cli --standards-dir data/standards --jsonl

  # 静默模式仅输出JSONL（无日志）
  python -m src.cli --standards-dir data/standards --jsonl --quiet
        """
    )

    # 输入文件参数
    input_group = parser.add_argument_group("输入文件")
    input_group.add_argument(
        "--nhc-file",
        type=str,
        help="卫健委标准文件路径（支持 JSON/YAML/TXT）"
    )
    input_group.add_argument(
        "--nhsa-file",
        type=str,
        help="医保局标准文件路径（支持 JSON/YAML/TXT）"
    )
    input_group.add_argument(
        "--standards-dir",
        type=str,
        help="标准文件目录（批量加载，支持 JSON/YAML/TXT）"
    )

    # 增量分析参数
    incremental_group = parser.add_argument_group("增量分析")
    incremental_group.add_argument(
        "--incremental",
        action="store_true",
        help="启用增量分析模式，仅报告新增冲突"
    )
    incremental_group.add_argument(
        "--baseline",
        type=str,
        help="基线版本标准目录（用于增量分析）"
    )

    # 输出参数
    output_group = parser.add_argument_group("输出选项")
    output_group.add_argument(
        "--output-dir",
        type=str,
        default="./output",
        help="输出目录路径（默认: ./output）"
    )
    output_group.add_argument(
        "--jsonl",
        action="store_true",
        help="以JSON Lines格式输出冲突列表（每行一个JSON对象）"
    )

    # LLM配置参数
    llm_group = parser.add_argument_group("LLM配置")
    llm_group.add_argument(
        "--no-llm",
        action="store_true",
        help="禁用LLM解释，仅使用规则引擎"
    )
    llm_group.add_argument(
        "--model",
        type=str,
        default="claude-sonnet-4-20250514",
        help="LLM模型名称（默认: claude-sonnet-4-20250514）"
    )
    llm_group.add_argument(
        "--api-url",
        type=str,
        default="",
        help="OpenAI兼容API端点（如需使用代理或自定义端点）"
    )
    llm_group.add_argument(
        "--api-key",
        type=str,
        default="",
        help="API密钥（也可通过环境变量 ANTHROPIC_API_KEY 设置）"
    )

    # 其他选项
    other_group = parser.add_argument_group("其他选项")
    other_group.add_argument(
        "--plain",
        action="store_true",
        help="禁用彩色输出（兼容无终端环境）"
    )
    other_group.add_argument(
        "--quiet",
        action="store_true",
        help="静默模式（与--jsonl连用时无日志输出）"
    )

    return parser


def load_standards(
    nhc_file: Optional[str],
    nhsa_file: Optional[str],
    standards_dir: Optional[str]
) -> list:
    """加载标准文件"""
    standards = []
    c = get_console()

    # 如果指定了目录，批量加载
    if standards_dir:
        dir_loader = DirectoryLoader()
        loaded = dir_loader.load_directory(standards_dir)
        standards.extend(loaded)
        c.print(f"[green]从目录 {standards_dir} 加载了 {len(loaded)} 个标准文件[/green]")

    # 单独加载卫健委文件
    if nhc_file:
        try:
            std = LoaderFactory.load(nhc_file)
            standards.append(std)
            c.print(f"[green]加载卫健委标准:[/green] {std.name} ([cyan]{len(std.clauses)}[/cyan] 条条款)")
        except Exception as e:
            c.print(f"[bold red]加载卫健委标准文件失败:[/bold red] {e}", file=sys.stderr)
            sys.exit(1)

    # 单独加载医保局文件
    if nhsa_file:
        try:
            std = LoaderFactory.load(nhsa_file)
            standards.append(std)
            c.print(f"[green]加载医保局标准:[/green] {std.name} ([cyan]{len(std.clauses)}[/cyan] 条条款)")
        except Exception as e:
            c.print(f"[bold red]加载医保局标准文件失败:[/bold red] {e}", file=sys.stderr)
            sys.exit(1)

    if not standards:
        c.print("[bold red]错误:[/bold red] 未指定任何标准文件", file=sys.stderr)
        sys.exit(1)

    return standards


def parse_clauses(standards: list) -> None:
    """解析所有标准的条款"""
    c = get_console()
    parser = ClauseParser()
    total_parsed = 0

    for standard in standards:
        for clause in standard.clauses:
            parser.parse_clause(clause)
            total_parsed += 1

    c.print(f"[green]解析了 {total_parsed} 条条款[/green]")


def detect_conflicts_cli(standards: list) -> dict:
    """检测冲突"""
    c = get_console()
    detector = ConflictDetector()
    tension_map = detector.detect_all(standards)

    c.print(f"\n[bold]检测到 [yellow]{len(tension_map.conflicts)}[/yellow] 个冲突[/bold]")
    if tension_map.conflicts:
        print_conflict_table(tension_map.conflicts)

    return tension_map


def explain_conflicts_cli(
    tension_map: dict,
    use_llm: bool = True,
    model: str = "claude-sonnet-4-20250514",
    api_url: str = "",
    api_key: str = ""
) -> list:
    """解释冲突"""
    c = get_console()
    if not tension_map.conflicts:
        return []

    if not use_llm:
        c.print("\n[cyan]使用规则模板生成解释...[/cyan]")
        explainer = LLMExplainer()
        explanations = explainer.explain_batch(tension_map.conflicts)
    else:
        c.print("\n[cyan]使用LLM生成冲突解释...[/cyan]")
        config = LLMConfig(
            api_key=api_key,
            api_url=api_url,
            model=model
        )
        explainer = LLMExplainer(config)
        explanations = explainer.explain_batch(tension_map.conflicts)

    return explanations


def save_results(
    tension_map: dict,
    explanations: list,
    output_dir: str
) -> dict:
    """保存结果"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    visualizer = TensionVisualizer(tension_map)
    saved_files = visualizer.save_visualizations(str(output_path))

    # 保存文本摘要
    summary_path = output_path / "summary.txt"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("多监管张力映射报告 - 摘要\n")
        f.write("=" * 60 + "\n\n")

        summary = tension_map.summary
        f.write(f"总冲突数: {summary.get('total_conflicts', 0)}\n\n")

        f.write("按冲突类型:\n")
        for ctype, count in summary.get('by_type', {}).items():
            f.write(f"  - {ctype}: {count}\n")

        f.write("\n按严重程度:\n")
        for severity, count in summary.get('by_severity', {}).items():
            f.write(f"  - {severity}: {count}\n")

        f.write("\n" + "=" * 60 + "\n")
        f.write("冲突详情\n")
        f.write("=" * 60 + "\n\n")

        for i, conflict in enumerate(tension_map.conflicts, 1):
            f.write(f"[{i}] {conflict.clause_a.code} vs {conflict.clause_b.code}\n")
            f.write(f"    类型: {conflict.conflict_type.value}\n")
            f.write(f"    严重程度: {conflict.severity.value}\n")
            f.write(f"    描述: {conflict.description}\n")
            f.write(f"    建议: {conflict.recommendation}\n")

            # 查找对应的解释
            for exp in explanations:
                if exp.conflict_id == conflict.id:
                    f.write(f"    LLM解释: {exp.explanation}\n")
                    f.write(f"    影响: {exp.impact}\n")
                    f.write(f"    整改建议: {exp.recommendation}\n")
                    break

            f.write("\n")

    saved_files["summary_txt"] = str(summary_path)

    c = get_console()
    c.print(f"\n[green]结果已保存到 {output_dir}:[/green]")
    for name, path in saved_files.items():
        c.print(f"  [cyan]•[/cyan] {name}: {path}")

    return saved_files


def generate_and_save_strategic_advice(
    tension_map: dict,
    output_dir: str
) -> str:
    """生成并保存战略建议"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 生成战略建议
    strategic_report = generate_strategic_advice(tension_map)
    summary = strategic_report["executive_summary"]

    # 保存战略建议JSON
    strategy_json_path = output_path / "strategy_advice.json"
    with open(strategy_json_path, "w", encoding="utf-8") as f:
        json.dump(strategic_report, f, ensure_ascii=False, indent=2)

    # 保存战略建议文本摘要
    strategy_txt_path = output_path / "strategy_summary.txt"
    with open(strategy_txt_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("多监管张力映射 - 战略建议摘要\n")
        f.write("=" * 60 + "\n\n")

        # 执行摘要
        f.write("【执行摘要】\n")
        f.write(f"总冲突数: {summary['total_conflicts']}\n")
        f.write(f"  - 严重(Critical): {summary['critical_count']}\n")
        f.write(f"  - 警告(Warning): {summary['warning_count']}\n")
        f.write(f"  - 提示(Info): {summary['info_count']}\n\n")

        f.write("优先级分布:\n")
        f.write(f"  - P0（立即整改）: {summary['p0_count']}项\n")
        f.write(f"  - P1（本周整改）: {summary['p1_count']}项\n")
        f.write(f"  - P2（本月整改）: {summary['p2_count']}项\n")
        f.write(f"  - P3（观察）: {summary['p3_count']}项\n\n")

        # 重点整改项目
        f.write("【重点整改项目】\n")
        for item in summary.get("top_priority_items", []):
            f.write(f"\n[{item['priority']}] {item['conflict_id']}\n")
            f.write(f"  建议: {item['recommendation'][:80]}...\n")
            f.write(f"  涉及科室: {', '.join(item['affected_departments'])}\n")
            f.write(f"  时间线: {item['timeline']}\n")

        # 科室整改顺序
        f.write("\n【科室整改顺序】\n")
        for dept in summary.get("department_order", []):
            f.write(f"  [{dept['priority']}] {dept['department']}: ")
            f.write(f"{dept['conflict_count']}个冲突, 预估成本: {dept['estimated_cost_level']}\n")

        # 总体成本估算
        f.write("\n【总体成本估算】\n")
        f.write(f"{summary['total_estimated_costs']}\n")

        # 关键洞察
        f.write("\n【关键洞察】\n")
        for insight in summary.get("key_insights", []):
            f.write(f"  - {insight}\n")

    return str(strategy_txt_path)


class JsonlExporter:
    """JSON Lines格式导出器"""

    @staticmethod
    def export_conflict(conflict, explanation: Optional[dict] = None) -> dict:
        """
        将单个冲突导出为JSON Lines格式的字典

        Args:
            conflict: Conflict对象
            explanation: 可选的冲突解释

        Returns:
            dict: 适合JSON Line格式的字典
        """
        record = {
            "conflict_id": conflict.id,
            "type": conflict.conflict_type.value,
            "severity": conflict.severity.value,
            "clause_a_id": conflict.clause_a.id,
            "clause_a_code": conflict.clause_a.code,
            "clause_b_id": conflict.clause_b.id,
            "clause_b_code": conflict.clause_b.code,
            "description": conflict.description,
            "recommendation": conflict.recommendation,
        }

        if explanation:
            record["explanation"] = explanation.get("explanation", "")
            record["impact"] = explanation.get("impact", "")
            record["recommendation_detail"] = explanation.get("recommendation", "")

        return record

    @staticmethod
    def export_conflicts(conflicts: list, explanations: list) -> list[dict]:
        """
        将冲突列表导出为JSON Lines格式的字典列表

        Args:
            conflicts: Conflict对象列表
            explanations: 冲突解释列表

        Returns:
            list[dict]: JSON Lines格式的字典列表
        """
        # 建立conflict_id到explanation的映射
        explanation_map = {}
        for exp in explanations:
            explanation_map[exp.conflict_id] = {
                "explanation": exp.explanation,
                "impact": exp.impact,
                "recommendation": exp.recommendation,
            }

        result = []
        for conflict in conflicts:
            exp = explanation_map.get(conflict.id)
            record = JsonlExporter.export_conflict(conflict, exp)
            result.append(record)

        return result

    @staticmethod
    def write_jsonl(conflicts: list, explanations: list, output_file: str) -> None:
        """
        将冲突列表以JSON Lines格式写入文件

        Args:
            conflicts: Conflict对象列表
            explanations: 冲突解释列表
            output_file: 输出文件路径
        """
        records = JsonlExporter.export_conflicts(conflicts, explanations)
        with open(output_file, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    @staticmethod
    def output_jsonl(conflicts: list, explanations: list) -> str:
        """
        将冲突列表以JSON Lines格式输出到stdout

        Args:
            conflicts: Conflict对象列表
            explanations: 冲突解释列表

        Returns:
            str: JSON Lines格式的字符串
        """
        records = JsonlExporter.export_conflicts(conflicts, explanations)
        output_lines = []
        for record in records:
            output_lines.append(json.dumps(record, ensure_ascii=False))
        return "\n".join(output_lines)


def main():
    """主函数"""
    global use_plain, use_jsonl

    import io

    parser = create_parser()
    args = parser.parse_args()

    # 设置纯文本模式
    use_plain = args.plain
    # 设置JSON Lines输出模式
    use_jsonl = args.jsonl
    c = get_console()

    # 静默模式：临时抑制所有控制台输出
    original_stdout = sys.stdout
    suppress_output = args.quiet and use_jsonl
    if suppress_output:
        sys.stdout = io.StringIO()

    # 增量分析模式
    if args.incremental:
        if not args.baseline:
            c.print("[bold red]错误:[/bold red] 增量分析模式需要指定 --baseline 参数", file=sys.stderr)
            sys.exit(1)

        c.print("[bold cyan]正在执行增量分析...[/bold cyan]")
        baseline_dir = args.baseline
        current_dir = args.standards_dir or (args.nhc_file and args.nhsa_file)

        if not current_dir:
            c.print("[bold red]错误:[/bold red] 增量分析需要指定当前标准（--standards-dir 或 --nhc-file --nhsa-file）", file=sys.stderr)
            sys.exit(1)

        # 加载基线标准
        c.print(f"\n[cyan]正在加载基线标准 from {baseline_dir}...[/cyan]")
        baseline_loader = DirectoryLoader()
        baseline_standards = baseline_loader.load_directory(baseline_dir)
        c.print(f"[green]加载了 {len(baseline_standards)} 个基线标准[/green]")

        # 解析基线条款
        parse_clauses(baseline_standards)

        # 加载当前标准
        c.print("\n[cyan]正在加载当前标准...[/cyan]")
        if args.standards_dir:
            current_standards = load_standards(args.nhc_file, args.nhsa_file, args.standards_dir)
        else:
            current_standards = load_standards(args.nhc_file, args.nhsa_file, None)

        # 解析当前条款
        parse_clauses(current_standards)

        # 执行增量分析
        c.print("\n[cyan]正在执行增量分析...[/cyan]")
        detector = ConflictDetector()
        delta_result = detector.detect_delta(baseline_standards, current_standards)

        # 输出增量结果摘要
        delta_summary = delta_result.get_summary()
        c.print("\n[bold cyan]=== 增量分析结果 ===[/bold cyan]")
        c.print(f"  新增冲突: [yellow]{delta_summary['new_conflicts']}[/yellow]")
        c.print(f"  消失冲突: [yellow]{delta_summary['removed_conflicts']}[/yellow]")
        c.print(f"  新增条款: [yellow]{delta_summary['clauses_added']}[/yellow]")
        c.print(f"  移除条款: [yellow]{delta_summary['clauses_removed']}[/yellow]")
        c.print(f"  修改条款: [yellow]{delta_summary['clauses_modified']}[/yellow]")

        if delta_result.delta_map.conflicts:
            c.print("\n[bold]新增冲突详情:[/bold]")
            print_conflict_table(delta_result.delta_map.conflicts)

        # 保存增量报告
        output_path = Path(args.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 保存增量冲突JSON
        delta_json_path = output_path / "delta_conflicts.json"
        with open(delta_json_path, "w", encoding="utf-8") as f:
            json.dump({
                "delta_summary": delta_summary,
                "new_conflicts": [c.to_dict() for c in delta_result.delta_map.conflicts],
            }, f, ensure_ascii=False, indent=2)
        c.print(f"\n[green]增量冲突报告已保存: {delta_json_path}[/green]")

        c.print("\n[bold green]增量分析完成![/bold green]")
        return 0

    # 正常全量分析模式
    # 加载标准文件
    c.print("[bold cyan]正在加载标准文件...[/bold cyan]")
    standards = load_standards(
        args.nhc_file,
        args.nhsa_file,
        args.standards_dir
    )

    # 解析条款
    c.print("\n[bold cyan]正在解析条款...[/bold cyan]")
    parse_clauses(standards)

    # 检测冲突
    c.print("\n[bold cyan]正在检测冲突...[/bold cyan]")
    tension_map = detect_conflicts_cli(standards)

    # 输出冲突总览卡片
    if tension_map.summary:
        print_summary_card(tension_map.summary)

    # 解释冲突
    explanations = []
    if tension_map.conflicts:
        explanations = explain_conflicts_cli(
            tension_map,
            use_llm=not args.no_llm,
            model=args.model,
            api_url=args.api_url,
            api_key=args.api_key
        )

    # JSON Lines格式输出
    if use_jsonl:
        # 恢复stdout以输出JSONL
        if suppress_output:
            sys.stdout = original_stdout
        jsonl_output = JsonlExporter.output_jsonl(tension_map.conflicts, explanations)
        print(jsonl_output)
        if args.quiet:
            # 静默模式只输出JSONL
            return 0
        # 重新抑制输出以便继续处理
        if suppress_output:
            sys.stdout = io.StringIO()

    # 生成战略建议
    if tension_map.conflicts:
        c.print("\n[bold cyan]正在生成战略建议...[/bold cyan]")
        strategy_path = generate_and_save_strategic_advice(
            tension_map,
            args.output_dir
        )
        c.print(f"[green]战略建议已保存: {strategy_path}[/green]")

    # 保存结果
    c.print("\n[bold cyan]正在保存结果...[/bold cyan]")
    save_results(
        tension_map,
        explanations,
        args.output_dir
    )

    # 保存JSON Lines格式文件
    if use_jsonl:
        output_path = Path(args.output_dir)
        jsonl_path = output_path / "conflicts.jsonl"
        JsonlExporter.write_jsonl(tension_map.conflicts, explanations, str(jsonl_path))
        c.print(f"  [cyan]•[/cyan] jsonl: {jsonl_path}")

    c.print("\n[bold green]分析完成![/bold green]")
    return 0


if __name__ == "__main__":
    sys.exit(main())