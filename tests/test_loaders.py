"""
测试监管标准文件加载器
"""
import json
import os
import tempfile
from pathlib import Path

import pytest
import yaml

from src.loaders import (
    DirectoryLoader,
    FileNotFoundError,
    FormatError,
    JSONLoader,
    LoaderFactory,
    TXTLoader,
    YAMLLoader,
)
from src.models import Clause, Standard, StandardSource


class TestJSONLoader:
    """JSON加载器测试"""

    def test_load_valid_json(self):
        """测试加载有效的JSON文件"""
        loader = JSONLoader()
        standard = loader.load(
            "data/standards/nhc_comprehensive_regulation.json"
        )

        assert isinstance(standard, Standard)
        assert standard.id == "nhc_reg_comprehensive_2024"
        assert standard.name == "卫健委综合监管指标标准"
        assert standard.source == StandardSource.NHC
        assert standard.version == "2024-v1"
        assert len(standard.clauses) == 12

    def test_load_nhsa_json(self):
        """测试加载医保局JSON文件"""
        loader = JSONLoader()
        standard = loader.load("data/standards/nhsa_audit_rules.json")

        assert standard.source == StandardSource.NHSA
        assert len(standard.clauses) == 13
        # 验证条款结构
        for clause in standard.clauses:
            assert isinstance(clause, Clause)
            assert clause.id
            assert clause.code
            assert clause.title
            assert clause.content

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        loader = JSONLoader()
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent.json")

    def test_load_invalid_json(self):
        """测试加载无效JSON文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            f.write("{ invalid json content }")
            temp_path = f.name

        try:
            loader = JSONLoader()
            with pytest.raises(FormatError):
                loader.load(temp_path)
        finally:
            os.unlink(temp_path)


class TestYAMLLoader:
    """YAML加载器测试"""

    def test_load_valid_yaml(self):
        """测试加载有效的YAML文件"""
        loader = YAMLLoader()
        standard = loader.load(
            "data/standards/nhc_comprehensive_regulation.yaml"
        )

        assert isinstance(standard, Standard)
        assert standard.id == "nhc_reg_comprehensive_2024_yaml"
        assert standard.source == StandardSource.NHC
        assert len(standard.clauses) == 5

    def test_load_nonexistent_yaml(self):
        """测试加载不存在的YAML文件"""
        loader = YAMLLoader()
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent.yaml")


class TestTXTLoader:
    """TXT加载器测试"""

    def test_load_structured_txt(self):
        """测试加载结构化TXT文件"""
        content = """#id:txt_001
#name:TXT测试标准
#source:nhc
#version:1.0
- T001|抗菌药物使用|抗菌药物使用应控制在40DDDs以内|抗菌药物,DDDs
- T002|处方规范|处方须使用通用名|处方,通用名"""

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            f.write(content)
            temp_path = f.name

        try:
            loader = TXTLoader()
            standard = loader.load(temp_path)
            assert standard.id == "txt_001"
            assert standard.source == StandardSource.NHC
            assert len(standard.clauses) == 2
        finally:
            os.unlink(temp_path)

    def test_load_simple_txt(self):
        """测试加载简单TXT文件（pipe分隔）"""
        content = """T001|抗菌药物使用|抗菌药物使用应控制在40DDDs以内|抗菌药物,DDDs
T002|处方规范|处方须使用通用名|处方,通用名"""

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            f.write(content)
            temp_path = f.name

        try:
            loader = TXTLoader()
            standard = loader.load(temp_path)
            assert len(standard.clauses) == 2
            assert standard.clauses[0].code == "T001"
        finally:
            os.unlink(temp_path)

    def test_load_nonexistent_txt(self):
        """测试加载不存在的TXT文件"""
        loader = TXTLoader()
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent.txt")


class TestLoaderFactory:
    """加载器工厂测试"""

    def test_get_json_loader(self):
        """测试获取JSON加载器"""
        loader = LoaderFactory.get_loader("test.json")
        assert isinstance(loader, JSONLoader)

    def test_get_yaml_loader(self):
        """测试获取YAML加载器"""
        loader = LoaderFactory.get_loader("test.yaml")
        assert isinstance(loader, YAMLLoader)

    def test_get_yml_loader(self):
        """测试获取YML加载器"""
        loader = LoaderFactory.get_loader("test.yml")
        assert isinstance(loader, YAMLLoader)

    def test_get_txt_loader(self):
        """测试获取TXT加载器"""
        loader = LoaderFactory.get_loader("test.txt")
        assert isinstance(loader, TXTLoader)

    def test_get_unsupported_loader(self):
        """测试获取不支持的格式"""
        with pytest.raises(FormatError):
            LoaderFactory.get_loader("test.pdf")

    def test_load_auto_detect_json(self):
        """测试自动识别加载JSON"""
        standard = LoaderFactory.load(
            "data/standards/nhc_comprehensive_regulation.json"
        )
        assert isinstance(standard, Standard)

    def test_load_auto_detect_yaml(self):
        """测试自动识别加载YAML"""
        standard = LoaderFactory.load(
            "data/standards/nhc_comprehensive_regulation.yaml"
        )
        assert isinstance(standard, Standard)


class TestDirectoryLoader:
    """目录加载器测试"""

    def test_load_directory(self):
        """测试加载目录"""
        loader = DirectoryLoader()
        standards = loader.load_directory("data/standards")
        assert len(standards) >= 3  # 至少3个标准文件
        # 验证返回的都是Standard对象
        for s in standards:
            assert isinstance(s, Standard)

    def test_load_by_source(self):
        """测试按来源加载"""
        loader = DirectoryLoader()
        nhc_standards = loader.load_by_source(
            "data/standards", StandardSource.NHC
        )
        assert len(nhc_standards) >= 2  # 至少2个卫健委标准

        nhsa_standards = loader.load_by_source(
            "data/standards", StandardSource.NHSA
        )
        assert len(nhsa_standards) >= 1  # 至少1个医保局标准

    def test_load_nonexistent_directory(self):
        """测试加载不存在的目录"""
        loader = DirectoryLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_directory("nonexistent_dir")


class TestLoaderIntegration:
    """加载器集成测试"""

    def test_all_nhc_clauses_parsed(self):
        """验证所有NHC条款都被正确解析"""
        standard = LoaderFactory.load(
            "data/standards/nhc_comprehensive_regulation.json"
        )
        assert len(standard.clauses) == 12
        # 验证每个条款都有必要字段
        for clause in standard.clauses:
            assert clause.id
            assert clause.code
            assert clause.title
            assert clause.content

    def test_all_nhsa_clauses_parsed(self):
        """验证所有NHSA条款都被正确解析"""
        standard = LoaderFactory.load("data/standards/nhsa_audit_rules.json")
        assert len(standard.clauses) == 13

    def test_conflict_potential_flag(self):
        """验证冲突潜在标记被正确解析"""
        standard = LoaderFactory.load(
            "data/standards/nhc_comprehensive_regulation.json"
        )
        # R01 (抗菌药物) 标记为潜在冲突
        r01 = next((c for c in standard.clauses if c.code == "R01"), None)
        assert r01 is not None
        assert r01.conflict_potential is True

    def test_threshold_parsing(self):
        """验证阈值解析"""
        standard = LoaderFactory.load(
            "data/standards/nhc_comprehensive_regulation.json"
        )
        r01 = next((c for c in standard.clauses if c.code == "R01"), None)
        assert r01 is not None
        assert "general_max" in r01.thresholds
        assert r01.thresholds["general_max"] == 40