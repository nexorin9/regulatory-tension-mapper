# 多监管张力映射器

**Multi-Regulator Tension Mapper**

检测卫健委与医保局监管标准之间的冲突，生成可视化张力地图和战略建议，帮助医院在多头监管压力下找到最优合规路径。

## 项目简介

在医院日常运营中，医务工作者常常面临「满足卫健委标准却触发医保审核规则」的困境。本工具通过自动化检测两大监管体系间的标准冲突，生成直观的张力地图和可操作建议，让合规工作从"被动应对"转为"主动规划"。

## 核心功能

- **跨标准冲突检测**：自动对比卫健委综合监管指标与医保审核规则，识别矛盾、冲突和口径不一致
- **结构化条款解析**：从标准文本中提取关键词、阈值、触发条件等结构化信息
- **智能冲突解释**：基于 LLM 生成通俗易懂的冲突说明和整改建议
- **可视化张力地图**：热力图、关系图、分类统计等多维度可视化展示
- **战略优先级建议**：按冲突严重程度和科室影响范围智能排序整改优先级

## 技术栈

- **Python 3.10+**：核心逻辑
- **Anthropic Claude API**：LLM 冲突解释
- **Plotly**：可视化图表
- **Rich**：彩色终端输出
- **PyYAML/JSON**：标准文件解析

## 安装方式

```bash
# 克隆项目
git clone <repository-url>
cd regulatory-tension-mapper

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env 填入您的 ANTHROPIC_API_KEY
```

## 快速开始

### 准备标准文件

在 `data/standards/` 目录下放置卫健委和医保局标准文件，支持 JSON/YAML/TXT 格式。

### 运行分析

```bash
# 使用示例数据运行
python -m src.cli \
  --nhc-file data/standards/nhc_comprehensive_regulation.json \
  --nhsa-file data/standards/nhsa_audit_rules.json \
  --output-dir output

# 查看输出报告
open output/report.html
```

### 截图预览

> **冲突热力图示例**（运行后生成）
> ![热力图预览占位符](docs/screenshots/heatmap_preview.png)

> **冲突关系网络图示例**（运行后生成）
> ![关系图预览占位符](docs/screenshots/conflict_graph_preview.png)

> **终端彩色输出示例**（运行后生成）
> ![终端输出占位符](docs/screenshots/cli_output_preview.png)

### CLI 参数说明

| 参数 | 说明 |
|------|------|
| `--nhc-file` | 卫健委标准文件路径 |
| `--nhsa-file` | 医保局标准文件路径 |
| `--standards-dir` | 标准文件目录（批量加载） |
| `--output-dir` | 输出目录（默认 ./output） |
| `--no-llm` | 禁用 LLM 解释，仅用规则检测 |
| `--model` | 指定 LLM 模型 |
| `--api-url` | OpenAI 兼容 API 端点 |
| `--incremental` | 增量分析模式 |
| `--jsonl` | JSON Lines 格式输出 |

## 输出文件说明

| 文件 | 说明 |
|------|------|
| `conflicts.json` | 冲突列表（结构化 JSON） |
| `report.html` | 可视化 HTML 报告 |
| `summary.txt` | 文本格式摘要 |
| `tension_map.html` | 张力地图可视化 |

## 标准文件格式

### JSON 格式示例

```json
{
  "id": "nhc_001",
  "name": "卫健委综合监管指标",
  "source": "nhc",
  "version": "2024",
  "clauses": [
    {
      "id": "nhc_c001",
      "code": "R01",
      "title": "抗菌药物使用强度",
      "content": "医疗机构抗菌药物使用强度应控制在每百人天40DDDs以下",
      "keywords": ["抗菌药物", "使用强度", "DDDs"],
      "thresholds": {"max": 40, "unit": "DDDs/百人天"}
    }
  ]
}
```

### YAML 格式示例

```yaml
id: nhc_001
name: 卫健委综合监管指标
source: nhc
version: "2024"
clauses:
  - id: nhc_c001
    code: R01
    title: 抗菌药物使用强度
    content: 医疗机构抗菌药物使用强度应控制在每百人天40DDDs以下
    keywords:
      - 抗菌药物
      - 使用强度
      - DDDs
    thresholds:
      max: 40
      unit: DDDs/百人天
```

### TXT 格式示例

纯文本格式按行解析，每条条款以 `===` 分隔：

```
=== 条款分隔符 ===
ID: nhc_c001
编号: R01
标题: 抗菌药物使用强度
内容: 医疗机构抗菌药物使用强度应控制在每百人天40DDDs以下
关键词: 抗菌药物, 使用强度, DDDs
阈值: 最大值=40, 单位=DDDs/百人天
```

## 常见问题

### Q1: 冲突检测的原理是什么？
本工具通过**规则引擎 + LLM 语义理解**双重检测：
- **规则引擎**：基于关键词互斥、阈值方向冲突、条件矛盾等规则进行快速匹配
- **LLM 语义理解**：对规则无法覆盖的语义矛盾进行深度分析，生成通俗解释

### Q2: 如何处理 LLM API 不可用的情况？
添加 `--no-llm` 参数即可禁用 LLM 解释，仅使用规则引擎进行检测，输出结果中冲突解释将使用内置模板生成。

### Q3: 增量分析有什么用？
使用 `--incremental --baseline <baseline.json>` 可以只检测新增或变化的冲突，避免重复处理，适用于标准文件定期更新的场景。

### Q4: 输出报告可以离线查看吗？
是的，添加 `--offline` 参数可生成完全自包含的 HTML 报告（CSS/JS 内联），无需网络连接即可查看所有图表。

### Q5: 支持哪些标准文件的来源？
支持卫健委（source: "nhc"）和医保局（source: "nhsa"）两大体系，文件格式支持 JSON、YAML、TXT 三种。

## 项目结构

```
regulatory-tension-mapper/
├── README.md
├── requirements.txt
├── .gitignore
├── buymeacoffee.png
├── data/
│   └── standards/        # 标准文件目录
│       ├── nhc_*.json    # 卫健委标准
│       └── nhsa_*.json   # 医保局标准
└── src/
    ├── __init__.py
    ├── models.py         # 数据模型
    ├── loaders.py        # 文件加载器
    ├── parser.py         # 条款解析器
    ├── conflict_detector.py  # 冲突检测引擎
    ├── llm_explainer.py  # LLM 冲突解释
    ├── visualizer.py     # 可视化生成器
    ├── strategy_advisor.py   # 战略建议生成
    ├── cli.py            # 命令行入口
    └── main.py           # 模块化入口
```

## 适用场景

- **医务科/质控科**：年度等级评审准备，发现标准冲突
- **医保办**：日常审核规则对照，提前识别合规风险
- **信息科**：系统改造需求梳理，明确优先级
- **院领导**：多部门协调的决策依据

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
