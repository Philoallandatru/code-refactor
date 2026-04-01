# Python 自动化资产审查器

离线分析 Python 系统测试资产的 CLI 工具，聚焦三类对象：

- requirement
- testcase
- automation lib

输出：

- `requirement_case_matrix.json`
- `case_review.json`
- `lib_review.json`
- `summary.html`

## 安装

```bash
python -m pip install -e .
```

## 用法

```bash
code-refactor analyze ^
  --repo-path path/to/automation-repo ^
  --requirements path/to/requirements.csv ^
  --output-dir out
```

可选：

```bash
  --bugs path/to/bugs.csv ^
  --changes path/to/changes.csv
```

## Requirements 文件格式

CSV 或 JSON 至少包含：

- `requirement_id`
- `requirement_title`
- `requirement_text`
- `case_id`
- `feature`
- `module`

## `case_id` 抽取约定

第一版支持：

- `@pytest.mark.case_id("C123")`
- 注释或文档字符串中的 `case_id: C123`
- 测试函数名中的 `test_xxx_C123`
