"""
可视化报告生成器
生成冲突热力图、条款关系图、冲突分类图表等可视化内容
"""
import json
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .models import ConflictType, Severity, TensionMap


class TensionVisualizer:
    """张力地图可视化器"""

    # 严重程度颜色映射
    SEVERITY_COLORS = {
        Severity.CRITICAL: "#dc2626",  # 红色
        Severity.WARNING: "#f59e0b",  # 橙色
        Severity.INFO: "#3b82f6",  # 蓝色
    }

    # 冲突类型颜色映射
    CONFLICT_TYPE_COLORS = {
        ConflictType.DIRECT_CONTRADICTION: "#dc2626",
        ConflictType.CALIBER_INCONSISTENCY: "#f59e0b",
        ConflictType.THRESHOLD_MISMATCH: "#eab308",
        ConflictType.CONDITION_CONFLICT: "#3b82f6",
        ConflictType.SEMANTIC_OVERLAP: "#8b5cf6",
    }

    # 冲突类型中文名称
    CONFLICT_TYPE_NAMES = {
        ConflictType.DIRECT_CONTRADICTION: "直接矛盾",
        ConflictType.CALIBER_INCONSISTENCY: "口径不一致",
        ConflictType.THRESHOLD_MISMATCH: "阈值不匹配",
        ConflictType.CONDITION_CONFLICT: "条件冲突",
        ConflictType.SEMANTIC_OVERLAP: "语义重叠",
    }

    # 严重程度中文名称
    SEVERITY_NAMES = {
        Severity.CRITICAL: "严重",
        Severity.WARNING: "警告",
        Severity.INFO: "提示",
    }

    def __init__(self, tension_map: TensionMap):
        """
        初始化可视化器

        Args:
            tension_map: 张力地图数据
        """
        self.tension_map = tension_map
        self.conflicts = tension_map.conflicts
        self.summary = tension_map.summary

    def render_heatmap(self) -> go.Figure:
        """
        生成冲突热力图

        Returns:
            plotly.graph_objects.Figure: 热力图对象
        """
        # 提取所有卫健委和医保局条款
        nhc_clauses = []
        nhsa_clauses = []

        for conflict in self.conflicts:
            clause_a_source = conflict.clause_a.standard_id.split("_")[0] if conflict.clause_a.standard_id else ""
            if "nhc" in clause_a_source.lower():
                if conflict.clause_a not in nhc_clauses:
                    nhc_clauses.append(conflict.clause_a)
                if conflict.clause_b not in nhsa_clauses:
                    nhsa_clauses.append(conflict.clause_b)
            else:
                if conflict.clause_b not in nhc_clauses:
                    nhc_clauses.append(conflict.clause_b)
                if conflict.clause_a not in nhsa_clauses:
                    nhsa_clauses.append(conflict.clause_a)

        if not nhc_clauses or not nhsa_clauses:
            # 如果没有冲突数据，创建空热力图
            fig = go.Figure()
            fig.update_layout(
                title="冲突热力图（无数据）",
                xaxis_title="医保局条款",
                yaxis_title="卫健委条款",
            )
            return fig

        nhc_labels = [c.code for c in nhc_clauses]
        nhsa_labels = [c.code for c in nhsa_clauses]

        # 创建冲突矩阵
        matrix = [[0 for _ in range(len(nhsa_labels))] for _ in range(len(nhc_labels))]

        for conflict in self.conflicts:
            for i, nc in enumerate(nhc_clauses):
                for j, ns in enumerate(nhsa_labels):
                    if (conflict.clause_a.id == nc.id and conflict.clause_b.code == ns) or \
                       (conflict.clause_b.id == nc.id and conflict.clause_a.code == ns):
                        # 根据严重程度设置权重
                        if conflict.severity == Severity.CRITICAL:
                            matrix[i][j] = 3
                        elif conflict.severity == Severity.WARNING:
                            matrix[i][j] = 2
                        else:
                            matrix[i][j] = 1

        # 创建热力图
        fig = go.Figure(data=go.Heatmap(
            z=matrix,
            x=nhsa_labels,
            y=nhc_labels,
            colorscale=[
                [0, "#f0f9ff"],
                [0.33, "#3b82f6"],
                [0.66, "#f59e0b"],
                [1, "#dc2626"]
            ],
            showscale=True,
            colorbar=dict(
                title="冲突强度",
                tickvals=[0.5, 1.5, 2.5, 3.5],
                ticktext=["无", "提示", "警告", "严重"]
            ),
            hovertemplate="卫健委: %{y}<br>医保局: %{x}<br>冲突强度: %{z}<extra></extra>",
        ))

        fig.update_layout(
            title=dict(
                text="卫健委 vs 医保局 冲突热力图",
                font=dict(size=18)
            ),
            xaxis=dict(
                title="医保局条款",
                side="bottom",
                tickangle=-45,
            ),
            yaxis=dict(
                title="卫健委条款",
                side="left",
            ),
            width=800,
            height=600,
            margin=dict(l=120, r=80, t=80, b=120),
        )

        return fig

    def render_conflict_graph(self) -> go.Figure:
        """
        生成冲突关系网络图

        Returns:
            plotly.graph_objects.Figure: 网络图对象
        """
        if not self.conflicts:
            fig = go.Figure()
            fig.update_layout(
                title="冲突关系图（无冲突数据）",
            )
            return fig

        # 创建节点和边
        nodes_nhc = {}  # {clause_id: (code, title, source)}
        nodes_nhsa = {}
        edges = []

        for conflict in self.conflicts:
            clause_a = conflict.clause_a
            clause_b = conflict.clause_b

            # 判断来源
            source_a = "nhc" if "nhc" in clause_a.standard_id.lower() else "nhsa"
            source_b = "nhc" if "nhc" in clause_b.standard_id.lower() else "nhsa"

            nodes_nhc[clause_a.id] = (clause_a.code, clause_a.title, source_a)
            nodes_nhsa[clause_b.id] = (clause_b.code, clause_b.title, source_b)

            edges.append({
                "source": clause_a.id,
                "target": clause_b.id,
                "severity": conflict.severity,
                "conflict_type": conflict.conflict_type,
            })

        # 为没有冲突关联的节点也添加进来
        for conflict in self.conflicts:
            for clause in [conflict.clause_a, conflict.clause_b]:
                source = "nhc" if "nhc" in clause.standard_id.lower() else "nhsa"
                if source == "nhc" and clause.id not in nodes_nhc:
                    nodes_nhc[clause.id] = (clause.code, clause.title, source)
                elif source == "nhsa" and clause.id not in nodes_nhsa:
                    nodes_nhsa[clause.id] = (clause.code, clause.title, source)

        # 合并所有节点
        all_nodes = {}
        for nid, (code, title, source) in nodes_nhc.items():
            all_nodes[nid] = (code, title, "卫健委")
        for nid, (code, title, source) in nodes_nhsa.items():
            all_nodes[nid] = (code, title, "医保局")

        if not all_nodes:
            fig = go.Figure()
            fig.update_layout(title="冲突关系图（无有效数据）")
            return fig

        # 创建节点位置（左右分布）
        nhc_nodes = [(nid, data) for nid, data in all_nodes.items() if "卫健委" in data[2]]
        nhsa_nodes = [(nid, data) for nid, data in all_nodes.items() if "医保局" in data[2]]

        node_positions = {}
        for i, (nid, _) in enumerate(nhc_nodes):
            node_positions[nid] = (0, i - len(nhc_nodes) / 2)
        for i, (nid, _) in enumerate(nhsa_nodes):
            node_positions[nid] = (1, i - len(nhsa_nodes) / 2)

        # 创建边
        edge_x = []
        edge_y = []
        edge_colors = []

        for edge in edges:
            if edge["source"] in node_positions and edge["target"] in node_positions:
                x0, y0 = node_positions[edge["source"]]
                x1, y1 = node_positions[edge["target"]]
                edge_x.extend([x0, x1, None])
                edge_y.extend([y0, y1, None])

                color = self.SEVERITY_COLORS.get(edge["severity"], "#999999")
                edge_colors.append(color)

        # 绘制边
        edge_trace = go.Scatter(
            x=edge_x,
            y=edge_y,
            line=dict(width=2, color="#999999"),
            hoverinfo="none",
            mode="lines",
        )

        # 绘制节点
        node_x = [pos[0] for pos in node_positions.values()]
        node_y = [pos[1] for pos in node_positions.values()]
        node_codes = [all_nodes[nid][0] for nid in node_positions.keys()]
        node_text = [f"{all_nodes[nid][0]}<br>{all_nodes[nid][1]}<br>({all_nodes[nid][2]})" for nid in node_positions.keys()]
        node_colors = ["#3b82f6" if "卫健委" in all_nodes[nid][2] else "#10b981" for nid in node_positions.keys()]

        node_trace = go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            hoverinfo="text",
            text=node_codes,
            hovertext=node_text,
            marker=dict(
                size=20,
                color=node_colors,
                line=dict(width=2, color="white"),
            ),
            textposition="middle center",
            textfont=dict(size=10, color="#1f2937"),
        )

        fig = go.Figure(data=[edge_trace, node_trace])

        fig.update_layout(
            title=dict(
                text="卫健委 vs 医保局 冲突关系网络图",
                font=dict(size=18)
            ),
            showlegend=False,
            xaxis=dict(
                showgrid=False,
                zeroline=False,
                showticklabels=False,
                range=[-0.5, 1.5],
            ),
            yaxis=dict(
                showgrid=False,
                zeroline=False,
                showticklabels=False,
            ),
            width=900,
            height=600,
            annotations=[
                dict(
                    x=0,
                    y=max(node_y) + 0.5 if node_y else 0.5,
                    xref="x",
                    yref="y",
                    text="卫健委条款",
                    showarrow=False,
                    font=dict(size=14, color="#3b82f6"),
                ),
                dict(
                    x=1,
                    y=max(node_y) + 0.5 if node_y else 0.5,
                    xref="x",
                    yref="y",
                    text="医保局条款",
                    showarrow=False,
                    font=dict(size=14, color="#10b981"),
                ),
            ],
            margin=dict(l=20, r=20, t=60, b=20),
        )

        return fig

    def render_summary_chart(self) -> go.Figure:
        """
        生成冲突类型分布饼图和严重程度柱状图

        Returns:
            plotly.graph_objects.Figure: 组合图表对象
        """
        # 统计冲突类型
        type_counts = {}
        for conflict in self.conflicts:
            ctype = conflict.conflict_type
            type_counts[ctype] = type_counts.get(ctype, 0) + 1

        type_labels = [self.CONFLICT_TYPE_NAMES.get(t, t.value) for t in type_counts.keys()]
        type_values = list(type_counts.values())
        type_colors = [self.CONFLICT_TYPE_COLORS.get(t, "#999999") for t in type_counts.keys()]

        # 统计严重程度
        severity_counts = {}
        for conflict in self.conflicts:
            severity = conflict.severity
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        severity_labels = [self.SEVERITY_NAMES.get(s, s.value) for s in severity_counts.keys()]
        severity_values = list(severity_counts.values())
        severity_colors = [self.SEVERITY_COLORS.get(s, "#999999") for s in severity_counts.keys()]

        # 创建子图
        fig = make_subplots(
            rows=1, cols=2,
            specs=[[{"type": "pie"}, {"type": "bar"}]],
            subplot_titles=["冲突类型分布", "严重程度分布"],
        )

        # 饼图
        if type_labels:
            fig.add_trace(
                go.Pie(
                    labels=type_labels,
                    values=type_values,
                    marker=dict(colors=type_colors),
                    textinfo="label+percent",
                    hoverinfo="label+value+percent",
                ),
                row=1, col=1
            )
        else:
            fig.add_trace(
                go.Pie(labels=["无数据"], values=[1], marker=dict(colors=["#e5e7eb"])),
                row=1, col=1
            )

        # 柱状图
        if severity_labels:
            fig.add_trace(
                go.Bar(
                    x=severity_labels,
                    y=severity_values,
                    marker_color=severity_colors,
                    text=severity_values,
                    textposition="outside",
                    hoverinfo="x+y",
                ),
                row=1, col=2
            )
        else:
            fig.add_trace(
                go.Bar(x=["无数据"], y=[0], marker_color=["#e5e7eb"]),
                row=1, col=2
            )

        fig.update_layout(
            title=dict(
                text="冲突统计分析",
                font=dict(size=18)
            ),
            showlegend=False,
            width=1000,
            height=400,
            margin=dict(l=80, r=80, t=80, b=80),
        )

        return fig

    def render_html_report(self) -> str:
        """
        生成完整的 HTML 报告

        Returns:
            str: HTML报告内容
        """
        # 生成各个图表
        heatmap_fig = self.render_heatmap()
        graph_fig = self.render_conflict_graph()
        summary_fig = self.render_summary_chart()

        # 转换为HTML
        heatmap_html = heatmap_fig.to_html(full_html=False, include_plotlyjs="cdn")
        graph_html = graph_fig.to_html(full_html=False, include_plotlyjs="cdn")
        summary_html = summary_fig.to_html(full_html=False, include_plotlyjs="cdn")

        # 生成冲突详情表格
        conflict_rows = ""
        for i, conflict in enumerate(self.conflicts, 1):
            severity_color = self.SEVERITY_COLORS.get(conflict.severity, "#999999")
            severity_name = self.SEVERITY_NAMES.get(conflict.severity, conflict.severity.value)
            conflict_type_name = self.CONFLICT_TYPE_NAMES.get(conflict.conflict_type, conflict.conflict_type.value)

            conflict_rows += f"""
            <tr>
                <td>{i}</td>
                <td>{conflict.clause_a.code}</td>
                <td>{conflict.clause_b.code}</td>
                <td style="color: {severity_color}; font-weight: bold;">{severity_name}</td>
                <td>{conflict_type_name}</td>
                <td>{conflict.description[:100]}...</td>
                <td>{conflict.recommendation[:100]}...</td>
            </tr>
            """

        # 生成摘要信息
        total = self.summary.get('total_conflicts', len(self.conflicts))
        by_type = self.summary.get('by_type', {})
        by_severity = self.summary.get('by_severity', {})

        summary_stats = f"""
        <div class="summary-grid">
            <div class="stat-card">
                <div class="stat-value">{total}</div>
                <div class="stat-label">总冲突数</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{len(self.conflicts)}</div>
                <div class="stat-label">冲突条目</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{sum(by_type.values())}</div>
                <div class="stat-label">按类型统计</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{sum(by_severity.values())}</div>
                <div class="stat-label">按严重程度</div>
            </div>
        </div>
        """

        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>多监管张力映射报告</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        .header {{
            background: white;
            border-radius: 16px;
            padding: 40px;
            margin-bottom: 24px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
            text-align: center;
        }}
        .header h1 {{
            color: #1f2937;
            font-size: 32px;
            margin-bottom: 12px;
        }}
        .header p {{
            color: #6b7280;
            font-size: 16px;
        }}
        .card {{
            background: white;
            border-radius: 16px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.1);
        }}
        .card h2 {{
            color: #1f2937;
            font-size: 20px;
            margin-bottom: 20px;
            padding-bottom: 12px;
            border-bottom: 2px solid #e5e7eb;
        }}
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 24px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 12px;
            padding: 24px;
            text-align: center;
            color: white;
        }}
        .stat-value {{
            font-size: 36px;
            font-weight: bold;
            margin-bottom: 8px;
        }}
        .stat-label {{
            font-size: 14px;
            opacity: 0.9;
        }}
        .chart-container {{
            margin: 20px 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        th, td {{
            padding: 12px 16px;
            text-align: left;
            border-bottom: 1px solid #e5e7eb;
        }}
        th {{
            background: #f9fafb;
            font-weight: 600;
            color: #374151;
        }}
        td {{
            color: #6b7280;
        }}
        tr:hover {{
            background: #f9fafb;
        }}
        .legend {{
            display: flex;
            gap: 20px;
            margin: 16px 0;
            flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
        }}
        .footer {{
            text-align: center;
            padding: 24px;
            color: white;
            opacity: 0.8;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>多监管张力映射报告</h1>
            <p>卫健委 vs 医保局 监管标准冲突分析</p>
        </div>

        <div class="card">
            <h2>冲突总览</h2>
            {summary_stats}
        </div>

        <div class="card">
            <h2>冲突统计分析</h2>
            <div class="legend">
                <span style="font-weight: 600; color: #374151;">严重程度：</span>
                <div class="legend-item">
                    <div class="legend-color" style="background: #dc2626;"></div>
                    <span>严重</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #f59e0b;"></div>
                    <span>警告</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #3b82f6;"></div>
                    <span>提示</span>
                </div>
            </div>
            <div class="chart-container">
                {summary_html}
            </div>
        </div>

        <div class="card">
            <h2>冲突热力图</h2>
            <p style="color: #6b7280; margin-bottom: 16px;">
                横轴为医保局条款，纵轴为卫健委条款，颜色越深表示冲突越严重
            </p>
            <div class="chart-container">
                {heatmap_html}
            </div>
        </div>

        <div class="card">
            <h2>冲突关系网络图</h2>
            <p style="color: #6b7280; margin-bottom: 16px;">
                蓝色节点代表卫健委条款，绿色节点代表医保局条款，线条颜色表示冲突严重程度
            </p>
            <div class="chart-container">
                {graph_html}
            </div>
        </div>

        <div class="card">
            <h2>冲突详情列表</h2>
            <table>
                <thead>
                    <tr>
                        <th>#</th>
                        <th>卫健委条款</th>
                        <th>医保局条款</th>
                        <th>严重程度</th>
                        <th>冲突类型</th>
                        <th>描述</th>
                        <th>建议</th>
                    </tr>
                </thead>
                <tbody>
                    {conflict_rows if conflict_rows else '<tr><td colspan="7" style="text-align: center;">无冲突数据</td></tr>'}
                </tbody>
            </table>
        </div>

        <div class="footer">
            <p>由多监管张力映射器自动生成 | 生成时间: {self._get_timestamp()}</p>
        </div>
    </div>
</body>
</html>
        """
        return html_content

    def save_visualizations(self, output_dir: str = "output") -> dict:
        """
        将所有可视化图表保存为文件

        Args:
            output_dir: 输出目录路径

        Returns:
            dict: 保存的文件路径字典
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        saved_files = {}

        # 保存热力图
        heatmap_fig = self.render_heatmap()
        heatmap_path = output_path / "heatmap.html"
        heatmap_fig.write_html(str(heatmap_path))
        saved_files["heatmap"] = str(heatmap_path)

        # 保存网络图
        graph_fig = self.render_conflict_graph()
        graph_path = output_path / "conflict_graph.html"
        graph_fig.write_html(str(graph_path))
        saved_files["conflict_graph"] = str(graph_path)

        # 保存统计图
        summary_fig = self.render_summary_chart()
        summary_path = output_path / "summary_charts.html"
        summary_fig.write_html(str(summary_path))
        saved_files["summary_charts"] = str(summary_path)

        # 保存完整HTML报告
        html_report = self.render_html_report()
        report_path = output_path / "report.html"
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html_report)
        saved_files["html_report"] = str(report_path)

        # 保存离线HTML报告
        offline_report = self.render_offline_html()
        offline_report_path = output_path / "report_offline.html"
        with open(offline_report_path, "w", encoding="utf-8") as f:
            f.write(offline_report)
        saved_files["offline_html_report"] = str(offline_report_path)

        # 保存冲突详情JSON
        conflicts_data = {
            "conflicts": [c.to_dict() for c in self.conflicts],
            "summary": self.summary,
        }
        conflicts_path = output_path / "conflicts.json"
        with open(conflicts_path, "w", encoding="utf-8") as f:
            json.dump(conflicts_data, f, ensure_ascii=False, indent=2)
        saved_files["conflicts_json"] = str(conflicts_path)

        return saved_files

    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _get_logo_base64(self) -> str:
        """获取logo的base64编码"""
        import base64
        logo_path = Path(__file__).parent.parent / "buymeacoffee.png"
        if logo_path.exists():
            with open(logo_path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        return ""

    def _get_strategic_advice_html(self) -> str:
        """生成战略建议HTML部分（离线版本，不依赖外部API）"""
        try:
            from .strategy_advisor import generate_strategic_advice
            advice = generate_strategic_advice(self.tension_map)
            if not advice or not advice.get("recommendations"):
                return "<p>暂无战略建议</p>"

            recommendations = advice.get("recommendations", [])
            priority_sections = {
                "P0": [],
                "P1": [],
                "P2": [],
                "P3": [],
            }

            for rec in recommendations:
                priority = rec.get("priority", "P3")
                if priority not in priority_sections:
                    priority = "P3"
                priority_sections[priority].append(rec)

            html_parts = []

            # P0 立即整改
            if priority_sections["P0"]:
                html_parts.append(self._render_priority_section("P0", "立即整改", priority_sections["P0"], "#dc2626"))

            # P1 本周整改
            if priority_sections["P1"]:
                html_parts.append(self._render_priority_section("P1", "本周整改", priority_sections["P1"], "#f59e0b"))

            # P2 本月整改
            if priority_sections["P2"]:
                html_parts.append(self._render_priority_section("P2", "本月整改", priority_sections["P2"], "#3b82f6"))

            # P3 观察
            if priority_sections["P3"]:
                html_parts.append(self._render_priority_section("P3", "观察", priority_sections["P3"], "#6b7280"))

            return "\n".join(html_parts)
        except Exception:
            return "<p>战略建议生成失败</p>"

    def _render_priority_section(self, priority_code: str, priority_label: str, recommendations: list, color: str) -> str:
        """渲染单个优先级区块"""
        items_html = []
        for rec in recommendations:
            clause_code = rec.get("clause_code", "未知")
            description = rec.get("description", "")
            action = rec.get("action", "")
            items_html.append(f"""
                <li class="advice-item">
                    <div class="advice-clause">{clause_code}</div>
                    <div class="advice-content">
                        <p class="advice-desc">{description}</p>
                        <p class="advice-action"><strong>整改措施：</strong>{action}</p>
                    </div>
                </li>
            """)

        return f"""
        <div class="priority-section" style="border-left: 4px solid {color};">
            <h4 class="priority-header" style="color: {color};">
                <span class="priority-badge" style="background: {color};">{priority_code}</span>
                {priority_label}（{len(recommendations)}项）
            </h4>
            <ul class="advice-list">
                {"".join(items_html)}
            </ul>
        </div>
        """

    def render_offline_html(self) -> str:
        """
        生成完全自包含的HTML报告（所有CSS/JS内联），无需网络即可查看

        Returns:
            str: 离线HTML报告内容
        """
        import plotly.io as pio

        # 生成各个图表，使用full_html=True和include_plotlyjs=True嵌入plotly库
        heatmap_fig = self.render_heatmap()
        graph_fig = self.render_conflict_graph()
        summary_fig = self.render_summary_chart()

        # 生成内嵌plotly的HTML
        heatmap_html = pio.to_html(heatmap_fig, full_html=True, include_plotlyjs=True, div_id="heatmap")
        graph_html = pio.to_html(graph_fig, full_html=True, include_plotlyjs=True, div_id="conflict_graph")
        summary_html = pio.to_html(summary_fig, full_html=True, include_plotlyjs=True, div_id="summary_chart")

        # 提取chart部分（去掉外层html/body标签）
        heatmap_html = self._extract_chart_body(heatmap_html)
        graph_html = self._extract_chart_body(graph_html)
        summary_html = self._extract_chart_body(summary_html)

        # 获取logo base64
        logo_base64 = self._get_logo_base64()
        logo_img = f'<img src="data:image/png;base64,{logo_base64}" alt="Logo" class="logo-img">' if logo_base64 else ""

        # 生成冲突详情表格
        conflict_rows = ""
        for i, conflict in enumerate(self.conflicts, 1):
            severity_color = self.SEVERITY_COLORS.get(conflict.severity, "#999999")
            severity_name = self.SEVERITY_NAMES.get(conflict.severity, conflict.severity.value)
            conflict_type_name = self.CONFLICT_TYPE_NAMES.get(conflict.conflict_type, conflict.conflict_type.value)
            clause_a_title = conflict.clause_a.title if conflict.clause_a.title else conflict.clause_a.content[:50]
            clause_b_title = conflict.clause_b.title if conflict.clause_b.title else conflict.clause_b.content[:50]

            conflict_rows += f"""
            <tr class="conflict-row" data-severity="{conflict.severity.value}">
                <td class="conflict-num">{i}</td>
                <td class="conflict-clause">
                    <div class="clause-code">{conflict.clause_a.code}</div>
                    <div class="clause-title">{clause_a_title}</div>
                </td>
                <td class="conflict-clause">
                    <div class="clause-code">{conflict.clause_b.code}</div>
                    <div class="clause-title">{clause_b_title}</div>
                </td>
                <td class="conflict-severity" style="color: {severity_color};">
                    <span class="severity-badge" style="background: {severity_color};">{severity_name}</span>
                </td>
                <td class="conflict-type">{conflict_type_name}</td>
                <td class="conflict-desc">{conflict.description}</td>
                <td class="conflict-rec">{conflict.recommendation}</td>
            </tr>
            """

        # 生成摘要信息
        total = self.summary.get('total_conflicts', len(self.conflicts))
        by_type = self.summary.get('by_type', {})
        by_severity = self.summary.get('by_severity', {})

        # 统计各类冲突数量
        type_stats_html = ""
        for ctype, count in by_type.items():
            type_name = self.CONFLICT_TYPE_NAMES.get(ctype, ctype.value if hasattr(ctype, 'value') else str(ctype))
            type_color = self.CONFLICT_TYPE_COLORS.get(ctype, "#999999")
            type_stats_html += f"""
                <span class="stat-tag" style="background: {type_color};">{type_name}: {count}</span>
            """

        severity_stats_html = ""
        for sev, count in by_severity.items():
            sev_name = self.SEVERITY_NAMES.get(sev, sev.value if hasattr(sev, 'value') else str(sev))
            sev_color = self.SEVERITY_COLORS.get(sev, "#999999")
            severity_stats_html += f"""
                <span class="stat-tag" style="background: {sev_color};">{sev_name}: {count}</span>
            """

        # 战略建议HTML
        strategic_advice_html = self._get_strategic_advice_html()

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>多监管张力映射报告（离线版）</title>
    <style>
        /* 全局样式 */
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f3f4f6;
            color: #1f2937;
            line-height: 1.6;
        }}

        /* 导航栏 */
        .navbar {{
            position: sticky;
            top: 0;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 0 20px;
            z-index: 1000;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .nav-list {{
            display: flex;
            list-style: none;
            max-width: 1200px;
            margin: 0 auto;
        }}
        .nav-item {{
            padding: 16px 20px;
        }}
        .nav-item a {{
            color: white;
            text-decoration: none;
            font-weight: 500;
            opacity: 0.9;
            transition: opacity 0.2s;
        }}
        .nav-item a:hover {{
            opacity: 1;
        }}

        /* 封面区域 */
        .cover {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 60px 20px;
            text-align: center;
        }}
        .cover-content {{
            max-width: 800px;
            margin: 0 auto;
        }}
        .logo-img {{
            width: 80px;
            height: auto;
            margin-bottom: 20px;
            border-radius: 8px;
        }}
        .cover h1 {{
            font-size: 36px;
            margin-bottom: 12px;
            font-weight: 700;
        }}
        .cover p {{
            font-size: 18px;
            opacity: 0.9;
        }}
        .cover .timestamp {{
            margin-top: 20px;
            font-size: 14px;
            opacity: 0.7;
        }}

        /* 主容器 */
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 24px 20px;
        }}

        /* 卡片样式 */
        .card {{
            background: white;
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.07);
        }}
        .card h2 {{
            color: #1f2937;
            font-size: 20px;
            margin-bottom: 20px;
            padding-bottom: 12px;
            border-bottom: 2px solid #e5e7eb;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .card h2::before {{
            content: "";
            display: inline-block;
            width: 4px;
            height: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 2px;
        }}

        /* 摘要统计 */
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 20px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 10px;
            padding: 20px;
            text-align: center;
            color: white;
        }}
        .stat-value {{
            font-size: 32px;
            font-weight: bold;
            margin-bottom: 4px;
        }}
        .stat-label {{
            font-size: 14px;
            opacity: 0.9;
        }}

        /* 统计标签 */
        .stats-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 16px;
        }}
        .stat-tag {{
            display: inline-block;
            padding: 6px 12px;
            border-radius: 20px;
            color: white;
            font-size: 13px;
            font-weight: 500;
        }}

        /* 图例 */
        .legend {{
            display: flex;
            gap: 20px;
            margin: 16px 0;
            flex-wrap: wrap;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 14px;
        }}
        .legend-color {{
            width: 14px;
            height: 14px;
            border-radius: 3px;
        }}

        /* 图表容器 */
        .chart-container {{
            margin: 20px 0;
            overflow-x: auto;
        }}

        /* 冲突详情表格 */
        .conflict-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 16px;
            font-size: 14px;
        }}
        .conflict-table th {{
            background: #f9fafb;
            padding: 12px 16px;
            text-align: left;
            font-weight: 600;
            color: #374151;
            border-bottom: 2px solid #e5e7eb;
        }}
        .conflict-table td {{
            padding: 12px 16px;
            border-bottom: 1px solid #e5e7eb;
            vertical-align: top;
        }}
        .conflict-table tr:hover {{
            background: #f9fafb;
        }}
        .conflict-num {{
            color: #6b7280;
            width: 40px;
        }}
        .clause-code {{
            font-weight: 600;
            color: #374151;
            margin-bottom: 4px;
        }}
        .clause-title {{
            color: #6b7280;
            font-size: 13px;
        }}
        .severity-badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 12px;
            color: white;
            font-size: 12px;
            font-weight: 500;
        }}
        .conflict-type {{
            color: #6b7280;
        }}
        .conflict-desc, .conflict-rec {{
            max-width: 250px;
        }}

        /* 战略建议 */
        .priority-section {{
            background: #f9fafb;
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 16px;
        }}
        .priority-header {{
            font-size: 16px;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .priority-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            color: white;
            font-size: 12px;
            font-weight: bold;
        }}
        .advice-list {{
            list-style: none;
        }}
        .advice-item {{
            display: flex;
            gap: 12px;
            padding: 12px 0;
            border-bottom: 1px solid #e5e7eb;
        }}
        .advice-item:last-child {{
            border-bottom: none;
        }}
        .advice-clause {{
            font-weight: 600;
            color: #667eea;
            min-width: 80px;
        }}
        .advice-content p {{
            margin-bottom: 4px;
            color: #4b5563;
        }}
        .advice-action {{
            color: #374151 !important;
        }}

        /* 页脚 */
        .footer {{
            text-align: center;
            padding: 24px;
            color: #6b7280;
            font-size: 14px;
        }}

        /* 附录 */
        .appendix-list {{
            list-style: none;
        }}
        .appendix-list li {{
            padding: 8px 0;
            border-bottom: 1px solid #e5e7eb;
        }}
        .appendix-list li:last-child {{
            border-bottom: none;
        }}

        /* 响应式 */
        @media (max-width: 768px) {{
            .nav-list {{
                overflow-x: auto;
            }}
            .summary-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}
            .conflict-table {{
                font-size: 12px;
            }}
            .conflict-table th, .conflict-table td {{
                padding: 8px;
            }}
        }}
    </style>
</head>
<body>
    <!-- 导航栏 -->
    <nav class="navbar">
        <ul class="nav-list">
            <li class="nav-item"><a href="#overview">冲突总览</a></li>
            <li class="nav-item"><a href="#details">冲突详情</a></li>
            <li class="nav-item"><a href="#strategy">战略建议</a></li>
            <li class="nav-item"><a href="#appendix">附录</a></li>
        </ul>
    </nav>

    <!-- 封面 -->
    <div class="cover">
        <div class="cover-content">
            {logo_img}
            <h1>多监管张力映射报告</h1>
            <p>卫健委 vs 医保局 监管标准冲突分析</p>
            <p class="timestamp">生成时间: {self._get_timestamp()}</p>
        </div>
    </div>

    <div class="container">
        <!-- 冲突总览 -->
        <div class="card" id="overview">
            <h2>冲突总览</h2>
            <div class="summary-grid">
                <div class="stat-card">
                    <div class="stat-value">{total}</div>
                    <div class="stat-label">总冲突数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{len(self.conflicts)}</div>
                    <div class="stat-label">冲突条目</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{sum(by_type.values()) if by_type else 0}</div>
                    <div class="stat-label">按类型统计</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{sum(by_severity.values()) if by_severity else 0}</div>
                    <div class="stat-label">按严重程度</div>
                </div>
            </div>

            <div class="legend">
                <span style="font-weight: 600; color: #374151;">严重程度：</span>
                <div class="legend-item">
                    <div class="legend-color" style="background: #dc2626;"></div>
                    <span>严重</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #f59e0b;"></div>
                    <span>警告</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: #3b82f6;"></div>
                    <span>提示</span>
                </div>
            </div>
            <div class="stats-row">
                <span style="font-weight: 600; color: #374151;">类型分布：</span>
                {type_stats_html if type_stats_html else '<span class="stat-tag" style="background: #6b7280;">无数据</span>'}
            </div>
            <div class="stats-row">
                <span style="font-weight: 600; color: #374151;">严重程度：</span>
                {severity_stats_html if severity_stats_html else '<span class="stat-tag" style="background: #6b7280;">无数据</span>'}
            </div>
        </div>

        <!-- 冲突统计分析 -->
        <div class="card">
            <h2>冲突统计分析</h2>
            <div class="chart-container">
                {summary_html}
            </div>
        </div>

        <!-- 冲突热力图 -->
        <div class="card">
            <h2>冲突热力图</h2>
            <p style="color: #6b7280; margin-bottom: 16px; font-size: 14px;">
                横轴为医保局条款，纵轴为卫健委条款，颜色越深表示冲突越严重
            </p>
            <div class="chart-container">
                {heatmap_html}
            </div>
        </div>

        <!-- 冲突关系网络图 -->
        <div class="card">
            <h2>冲突关系网络图</h2>
            <p style="color: #6b7280; margin-bottom: 16px; font-size: 14px;">
                蓝色节点代表卫健委条款，绿色节点代表医保局条款，线条颜色表示冲突严重程度
            </p>
            <div class="chart-container">
                {graph_html}
            </div>
        </div>

        <!-- 冲突详情 -->
        <div class="card" id="details">
            <h2>冲突详情列表</h2>
            <table class="conflict-table">
                <thead>
                    <tr>
                        <th>#</th>
                        <th>卫健委条款</th>
                        <th>医保局条款</th>
                        <th>严重程度</th>
                        <th>冲突类型</th>
                        <th>描述</th>
                        <th>建议</th>
                    </tr>
                </thead>
                <tbody>
                    {conflict_rows if conflict_rows else '<tr><td colspan="7" style="text-align: center; color: #6b7280;">无冲突数据</td></tr>'}
                </tbody>
            </table>
        </div>

        <!-- 战略建议 -->
        <div class="card" id="strategy">
            <h2>战略建议</h2>
            <p style="color: #6b7280; margin-bottom: 20px; font-size: 14px;">
                基于冲突检测结果生成的整改优先级建议
            </p>
            {strategic_advice_html}
        </div>

        <!-- 附录 -->
        <div class="card" id="appendix">
            <h2>附录</h2>
            <h3 style="color: #374151; margin-bottom: 12px;">数据来源</h3>
            <ul class="appendix-list">
                <li>卫健委综合监管标准：{self.tension_map.source_files[0] if self.tension_map.source_files else "未知"}</li>
                <li>医保局审核规则：{self.tension_map.source_files[1] if len(self.tension_map.source_files) > 1 else "未知"}</li>
            </ul>

            <h3 style="color: #374151; margin: 20px 0 12px;">冲突类型说明</h3>
            <ul class="appendix-list">
                <li><strong>直接矛盾：</strong>两标准对同一行为的要求完全相反</li>
                <li><strong>口径不一致：</strong>两标准对同一指标的计算方式或定义不同</li>
                <li><strong>阈值不匹配：</strong>两标准对同一指标设定的阈值存在冲突</li>
                <li><strong>条件冲突：</strong>两标准的适用条件存在交叉但不完全一致</li>
                <li><strong>语义重叠：</strong>两标准对相似概念有不同表述，可能导致理解歧义</li>
            </ul>

            <h3 style="color: #374151; margin: 20px 0 12px;">优先级说明</h3>
            <ul class="appendix-list">
                <li><strong>P0（立即整改）：</strong>已造成实际违规或高风险</li>
                <li><strong>P1（本周整改）：</strong>存在较大合规隐患，需尽快处理</li>
                <li><strong>P2（本月整改）：</strong>有一定合规风险，可纳入月度整改计划</li>
                <li><strong>P3（观察）：</strong>暂时无实际风险，建议持续关注</li>
            </ul>
        </div>
    </div>

    <!-- 页脚 -->
    <div class="footer">
        <p>由多监管张力映射器自动生成 | 离线版本</p>
        <p style="margin-top: 8px;">Regulatory Tension Mapper v1.0</p>
    </div>
</body>
</html>"""
        return html_content

    def _extract_chart_body(self, full_html: str) -> str:
        """
        从完整的plotly HTML中提取chart部分（去掉html/body标签）

        Args:
            full_html: 完整的plotly HTML输出

        Returns:
            str: 只包含chart内容的HTML片段
        """
        import re
        # 移除外层的html和body标签
        body_match = re.search(r'<body>(.*?)</body>', full_html, re.DOTALL)
        if body_match:
            content = body_match.group(1)
            # 移除任何script标签（plotly库已内嵌在visualizer.py生成的HTML中）
            return content.strip()
        return full_html
