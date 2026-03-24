# Multi-Regulator Tension Mapper

**Multi-Regulator Tension Mapper**

Detects conflicts between National Health Commission (NHC) and National Healthcare Security Administration (NHSA) regulatory standards, generating visual tension maps and strategic recommendations to help hospitals find optimal compliance paths under multi-headed regulatory pressure.

## Project Overview

In daily hospital operations, medical staff often face the dilemma of "meeting NHC standards while triggering NHSA audit rules." This tool automates the detection of standard conflicts between the two major regulatory systems, generating intuitive tension maps and actionable recommendations, transforming compliance work from "passive response" to "proactive planning."

## Core Features

- **Cross-Standard Conflict Detection**: Automatically compares NHC comprehensive supervision indicators with NHSA audit rules, identifying contradictions, conflicts, and metric inconsistencies
- **Structured Clause Parsing**: Extracts keywords, thresholds, and trigger conditions from standard texts into structured information
- **Intelligent Conflict Explanation**: Generates plain-language conflict descriptions and rectification suggestions based on LLM
- **Visual Tension Map**: Multi-dimensional visualization including heatmaps, relationship graphs, and categorical statistics
- **Strategic Priority Recommendations**: Intelligently ranks rectification priorities based on conflict severity and departmental impact

## Tech Stack

- **Python 3.10+**: Core logic
- **Anthropic Claude API**: LLM conflict explanation
- **Plotly**: Visualization charts
- **Rich**: Colored terminal output
- **PyYAML/JSON**: Standard file parsing

## Installation

```bash
# Clone the project
git clone <repository-url>
cd regulatory-tension-mapper

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure API Key
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

## Quick Start

### Prepare Standard Files

Place NHC and NHSA standard files in the `data/standards/` directory, supporting JSON/YAML/TXT formats.

### Run Analysis

```bash
# Run with sample data
python -m src.cli \
  --nhc-file data/standards/nhc_comprehensive_regulation.json \
  --nhsa-file data/standards/nhsa_audit_rules.json \
  --output-dir output

# View output report
open output/report.html
```

### Screenshots

> **Conflict Heatmap Example** (generated after running)
> ![Heatmap Preview Placeholder](docs/screenshots/heatmap_preview.png)

> **Conflict Relationship Network Example** (generated after running)
> ![Relationship Graph Preview Placeholder](docs/screenshots/conflict_graph_preview.png)

> **Terminal Colored Output Example** (generated after running)
> ![CLI Output Placeholder](docs/screenshots/cli_output_preview.png)

### CLI Parameter Reference

| Parameter | Description |
|-----------|-------------|
| `--nhc-file` | NHC standard file path |
| `--nhsa-file` | NHSA standard file path |
| `--standards-dir` | Standards directory (batch load) |
| `--output-dir` | Output directory (default ./output) |
| `--no-llm` | Disable LLM explanation, rule-based detection only |
| `--model` | Specify LLM model |
| `--api-url` | OpenAI-compatible API endpoint |
| `--incremental` | Incremental analysis mode |
| `--jsonl` | JSON Lines format output |

## Output Files

| File | Description |
|------|-------------|
| `conflicts.json` | Conflict list (structured JSON) |
| `report.html` | Visual HTML report |
| `summary.txt` | Text format summary |
| `tension_map.html` | Tension map visualization |

## Standard File Format

### JSON Format Example

```json
{
  "id": "nhc_001",
  "name": "NHC Comprehensive Supervision Indicators",
  "source": "nhc",
  "version": "2024",
  "clauses": [
    {
      "id": "nhc_c001",
      "code": "R01",
      "title": "Antibiotic Use Intensity",
      "content": "Medical institution antibiotic use intensity should be controlled below 40 DDDs per 100 patient-days",
      "keywords": ["antibiotic", "use intensity", "DDDs"],
      "thresholds": {"max": 40, "unit": "DDDs/100 patient-days"}
    }
  ]
}
```

### YAML Format Example

```yaml
id: nhc_001
name: NHC Comprehensive Supervision Indicators
source: nhc
version: "2024"
clauses:
  - id: nhc_c001
    code: R01
    title: Antibiotic Use Intensity
    content: Medical institution antibiotic use intensity should be controlled below 40 DDDs per 100 patient-days
    keywords:
      - antibiotic
      - use intensity
      - DDDs
    thresholds:
      max: 40
      unit: DDDs/100 patient-days
```

### TXT Format Example

Plain text format parses by line, each clause separated by `===`:

```
=== Clause Separator ===
ID: nhc_c001
Code: R01
Title: Antibiotic Use Intensity
Content: Medical institution antibiotic use intensity should be controlled below 40 DDDs per 100 patient-days
Keywords: antibiotic, use intensity, DDDs
Threshold: max=40, unit=DDDs/100 patient-days
```

## FAQ

### Q1: What is the principle behind conflict detection?
This tool uses **rule engine + LLM semantic understanding** dual detection:
- **Rule Engine**: Fast matching based on rules like keyword mutual exclusion, threshold direction conflicts, and conditional contradictions
- **LLM Semantic Understanding**: Deep analysis of semantic contradictions not covered by rules, generating plain-language explanations

### Q2: How to handle when LLM API is unavailable?
Add the `--no-llm` parameter to disable LLM explanation, using only the rule engine for detection. Conflict explanations in output will use built-in templates.

### Q3: What is incremental analysis for?
Using `--incremental --baseline <baseline.json>` detects only new or changed conflicts, avoiding duplicate processing. Useful for scenarios where standard files are regularly updated.

### Q4: Can output reports be viewed offline?
Yes, adding the `--offline` parameter generates a fully self-contained HTML report (with inline CSS/JS), requiring no network connection to view all charts.

### Q5: What standard file sources are supported?
Supports the two major systems of NHC (source: "nhc") and NHSA (source: "nhsa"), with file formats supporting JSON, YAML, and TXT.

## Project Structure

```
regulatory-tension-mapper/
├── README.md
├── requirements.txt
├── .gitignore
├── buymeacoffee.png
├── data/
│   └── standards/        # Standards directory
│       ├── nhc_*.json    # NHC standards
│       └── nhsa_*.json   # NHSA standards
└── src/
    ├── __init__.py
    ├── models.py         # Data models
    ├── loaders.py        # File loaders
    ├── parser.py         # Clause parser
    ├── conflict_detector.py  # Conflict detection engine
    ├── llm_explainer.py  # LLM conflict explainer
    ├── visualizer.py     # Visualization generator
    ├── strategy_advisor.py   # Strategic advice generator
    ├── cli.py            # CLI entry point
    └── main.py           # Modular entry point
```

## Use Cases

- **Medical Affairs/Quality Control Department**: Annual grade evaluation preparation, discovering standard conflicts
- **Medical Insurance Office**: Daily audit rule comparison, proactively identifying compliance risks
- **Information Technology Department**: System modification requirement梳理, clarifying priorities
- **Hospital Leadership**: Decision-making basis for multi-departmental coordination
