"""
监管标准文件加载器
支持从 JSON、YAML、TXT 格式加载监管标准文件
"""
import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import yaml

from .models import Clause, Standard, StandardSource


class LoaderError(Exception):
    """加载器异常基类"""
    pass


class FileNotFoundError(LoaderError):
    """文件不存在"""
    pass


class FormatError(LoaderError):
    """格式错误"""
    pass


class BaseLoader(ABC):
    """加载器抽象基类"""

    @abstractmethod
    def load(self, file_path: str) -> Standard:
        """
        加载标准文件

        Args:
            file_path: 文件路径

        Returns:
            Standard: 解析后的标准对象

        Raises:
            FileNotFoundError: 文件不存在
            FormatError: 文件格式错误
        """
        pass

    def _validate_file_exists(self, file_path: str) -> None:
        """验证文件是否存在"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")

    def _read_file_content(self, file_path: str) -> str:
        """读取文件内容"""
        self._validate_file_exists(file_path)
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()


class JSONLoader(BaseLoader):
    """JSON格式标准文件加载器"""

    def load(self, file_path: str) -> Standard:
        """
        加载JSON格式标准文件

        Args:
            file_path: JSON文件路径

        Returns:
            Standard: 解析后的标准对象
        """
        content = self._read_file_content(file_path)

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise FormatError(f"JSON格式错误: {e}")

        return self._parse_standard(data, file_path)

    def _parse_standard(self, data: dict, source_file: str) -> Standard:
        """解析标准数据"""
        source_str = data.get('source', 'other').lower()
        try:
            source = StandardSource(source_str)
        except ValueError:
            source = StandardSource.OTHER

        clauses = []
        for clause_data in data.get('clauses', []):
            clause = Clause(
                id=clause_data.get('id', ''),
                standard_id=data.get('id', ''),
                code=clause_data.get('code', ''),
                title=clause_data.get('title', ''),
                content=clause_data.get('content', ''),
                keywords=clause_data.get('keywords', []),
                thresholds=clause_data.get('thresholds', {}),
                conflict_potential=clause_data.get('conflict_potential', False),
            )
            clauses.append(clause)

        return Standard(
            id=data.get('id', ''),
            name=data.get('name', ''),
            source=source,
            version=data.get('version', ''),
            clauses=clauses,
        )


class YAMLLoader(BaseLoader):
    """YAML格式标准文件加载器"""

    def load(self, file_path: str) -> Standard:
        """
        加载YAML格式标准文件

        Args:
            file_path: YAML文件路径

        Returns:
            Standard: 解析后的标准对象
        """
        content = self._read_file_content(file_path)

        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            raise FormatError(f"YAML格式错误: {e}")

        return self._parse_standard(data, file_path)

    def _parse_standard(self, data: dict, source_file: str) -> Standard:
        """解析标准数据（与JSONLoader共享相同逻辑）"""
        source_str = str(data.get('source', 'other')).lower()
        try:
            source = StandardSource(source_str)
        except ValueError:
            source = StandardSource.OTHER

        clauses = []
        for clause_data in data.get('clauses', []):
            clause = Clause(
                id=clause_data.get('id', ''),
                standard_id=data.get('id', ''),
                code=clause_data.get('code', ''),
                title=clause_data.get('title', ''),
                content=clause_data.get('content', ''),
                keywords=clause_data.get('keywords', []),
                thresholds=clause_data.get('thresholds', {}),
                conflict_potential=clause_data.get('conflict_potential', False),
            )
            clauses.append(clause)

        return Standard(
            id=data.get('id', ''),
            name=data.get('name', ''),
            source=source,
            version=data.get('version', ''),
            clauses=clauses,
        )


class TXTLoader(BaseLoader):
    """纯文本格式标准文件加载器"""

    # 文本格式支持两种模式：
    # 1. 条款之间用空行分隔，每条条款格式为：代码|标题|内容
    # 2. 每行一条条款：代码|标题|内容|关键词1,关键词2

    def load(self, file_path: str) -> Standard:
        """
        加载TXT格式标准文件

        Args:
            file_path: TXT文件路径

        Returns:
            Standard: 解析后的标准对象
        """
        content = self._read_file_content(file_path)
        lines = content.strip().split('\n')

        # 尝试解析为结构化格式
        standard = self._parse_structured_txt(lines, file_path)
        if standard and standard.clauses:
            return standard

        # 回退到简单逐行解析
        return self._parse_simple_txt(lines, file_path)

    def _parse_structured_txt(self, lines: list[str], source_file: str) -> Optional[Standard]:
        """解析结构化TXT格式"""
        # 检查第一行是否是标准头信息
        if not lines:
            return None

        first_line = lines[0].strip()
        if not first_line.startswith('#'):
            return None

        # 解析头信息
        header = {}
        clauses_data = []
        current_clause = None

        # 解析 lines[0] 作为第一个头信息行（因为它已通过格式验证）
        if ':' in first_line:
            key, value = first_line[1:].split(':', 1)
            header[key.strip()] = value.strip()

        # 从 lines[1] 开始解析剩余头信息和条款
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue

            if line.startswith('#'):
                # 头信息行
                if ':' in line:
                    key, value = line[1:].split(':', 1)
                    header[key.strip()] = value.strip()
            elif line.startswith('-'):
                # 新条款开始
                if current_clause:
                    clauses_data.append(current_clause)
                current_clause = {'content': line[1:].strip()}
            elif current_clause is not None:
                # 条款内容追加
                current_clause['content'] += ' ' + line

        if current_clause:
            clauses_data.append(current_clause)

        if not header:
            return None

        # 转换为Standard对象
        source_str = header.get('source', 'other').lower()
        try:
            source = StandardSource(source_str)
        except ValueError:
            source = StandardSource.OTHER

        clauses = []
        for i, clause_data in enumerate(clauses_data):
            content = clause_data.get('content', '')
            # 尝试解析 content 中包含的 | 分隔字段
            parts = content.split('|')
            if len(parts) >= 3:
                code, title, content_text = parts[0].strip(), parts[1].strip(), parts[2].strip()
                keywords = parts[3].split(',') if len(parts) > 3 else []
            else:
                code = f"T{i+1:03d}"
                title = content[:20] + '...' if len(content) > 20 else content
                content_text = content
                keywords = []

            clause = Clause(
                id=f"txt_c{i+1:03d}",
                standard_id=header.get('id', ''),
                code=code,
                title=title,
                content=content_text,
                keywords=keywords,
                thresholds={},
                conflict_potential=False,
            )
            clauses.append(clause)

        return Standard(
            id=header.get('id', os.path.basename(source_file)),
            name=header.get('name', 'TXT标准'),
            source=source,
            version=header.get('version', '1.0'),
            clauses=clauses,
        )

    def _parse_simple_txt(self, lines: list[str], source_file: str) -> Standard:
        """解析简单TXT格式（每行一个条款，pipe分隔）"""
        clauses = []
        standard_id = os.path.basename(source_file).replace('.txt', '')

        for i, line in enumerate(lines):
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            parts = line.split('|')
            if len(parts) >= 3:
                code, title, content = parts[0].strip(), parts[1].strip(), parts[2].strip()
                keywords = [k.strip() for k in parts[3].split(',')] if len(parts) > 3 else []
            else:
                continue  # 跳过无效行

            clause = Clause(
                id=f"txt_c{i+1:03d}",
                standard_id=standard_id,
                code=code,
                title=title,
                content=content,
                keywords=keywords,
                thresholds={},
                conflict_potential=False,
            )
            clauses.append(clause)

        return Standard(
            id=standard_id,
            name='TXT标准',
            source=StandardSource.OTHER,
            version='1.0',
            clauses=clauses,
        )


class LoaderFactory:
    """加载器工厂"""

    _loaders = {
        '.json': JSONLoader,
        '.yaml': YAMLLoader,
        '.yml': YAMLLoader,
        '.txt': TXTLoader,
    }

    @classmethod
    def get_loader(cls, file_path: str) -> BaseLoader:
        """
        根据文件扩展名获取对应加载器

        Args:
            file_path: 文件路径

        Returns:
            BaseLoader: 对应类型的加载器

        Raises:
            FormatError: 不支持的文件格式
        """
        ext = Path(file_path).suffix.lower()
        loader_class = cls._loaders.get(ext)
        if loader_class is None:
            raise FormatError(f"不支持的文件格式: {ext}，支持的格式: {list(cls._loaders.keys())}")
        return loader_class()

    @classmethod
    def load(cls, file_path: str) -> Standard:
        """
        加载标准文件（自动识别格式）

        Args:
            file_path: 文件路径

        Returns:
            Standard: 解析后的标准对象
        """
        loader = cls.get_loader(file_path)
        return loader.load(file_path)


class DirectoryLoader:
    """目录批量加载器"""

    def __init__(self, extensions: Optional[list[str]] = None):
        """
        初始化目录加载器

        Args:
            extensions: 要加载的文件扩展名列表，None表示全部支持
        """
        self.extensions = extensions or ['.json', '.yaml', '.yml', '.txt']

    def load_directory(self, dir_path: str, recursive: bool = False) -> list[Standard]:
        """
        加载目录下所有标准文件

        Args:
            dir_path: 目录路径
            recursive: 是否递归子目录

        Returns:
            list[Standard]: 加载的标准列表
        """
        if not os.path.exists(dir_path):
            raise FileNotFoundError(f"目录不存在: {dir_path}")

        if not os.path.isdir(dir_path):
            raise FormatError(f"路径不是目录: {dir_path}")

        standards = []
        pattern = '**/*' if recursive else '*'

        for file_path in Path(dir_path).glob(pattern):
            if not file_path.is_file():
                continue

            ext = file_path.suffix.lower()
            if ext not in self.extensions:
                continue

            try:
                standard = LoaderFactory.load(str(file_path))
                standards.append(standard)
            except (FileNotFoundError, FormatError) as e:
                # 跳过无效文件，记录日志
                print(f"警告: 跳过文件 {file_path}: {e}")
                continue

        return standards

    def load_by_source(self, dir_path: str, source: StandardSource) -> list[Standard]:
        """
        按来源加载目录下的标准文件

        Args:
            dir_path: 目录路径
            source: 标准来源

        Returns:
            list[Standard]: 符合指定来源的标准列表
        """
        all_standards = self.load_directory(dir_path)
        return [s for s in all_standards if s.source == source]