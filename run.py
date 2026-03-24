#!/usr/bin/env python3
"""
便捷启动脚本
直接运行 python run.py 即可启动分析
"""
import sys
from pathlib import Path

# 确保可以导入 src 模块
sys.path.insert(0, str(Path(__file__).parent))

from src.cli import main

if __name__ == "__main__":
    sys.exit(main())