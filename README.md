# votecount

[![CI](https://github.com/eastyou/votecount/actions/workflows/ci.yml/badge.svg)](https://github.com/eastyou/votecount/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-brightgreen.svg)](pyproject.toml)

votecount 是「数学与公民」主题的投票计票教学工具，内置简单多数（plurality）、两轮制（runoff）、即时决选（IRV）与波达计分（borda）四种常见计票规则。它从排序选票 CSV 出发，输出各候选人的票数、得票率与胜者，并支持生成练习纸与规则演示页。

同一组选票使用不同计票规则，可能得出不同的胜者——这正是课堂讨论投票公平性的切入点。例如本仓库演示数据中，简单多数、两轮制、波达计分都判 C 胜出，而即时决选判 B 胜出。

## 特性

- 四种计票规则一次到位：plurality、runoff、irv、borda，全部来自 Python 标准库实现
- 选票 CSV 宽容解析：支持 UTF-8 与 BOM、表头可省略、空行自动跳过
- 边界校验完整：空表、排序为空、同票内候选人重复、候选人少于 2、未登记候选人都会给出中文错误提示
- 得票率自动补足：保留 1 位小数，最后一位用差额补齐，保证总和为 100%
- 即时决选有轮数上限（不超过候选人数），并列最少票时按字典序淘汰并注明，不会死循环
- compare 命令汇总四种规则的胜者，直观展示「不同规则可能产生不同结果」
- 一键生成 A4 练习纸（含参考答案页）与四种规则对比演示页
- 提供完整 Python API，可直接作为库使用

## 安装

本项目零第三方依赖，仅需 Python 3.9 及以上。

```bash
git clone https://github.com/eastyou/votecount.git
cd votecount
pip install -e .
```

也可以不安装，直接在项目目录内运行：

```bash
python3 -m votecount --help
```

## 使用

先准备选票 CSV（首行表头 `voter,ranking`，候选人间用 `>` 分隔，表头可省略）：

```
voter,ranking
v1,A>B>C
v2,A>B>C
v3,B>C>A
v4,B>C>A
v5,C>A>B
v6,C>A>B
v7,C>A>B
```

简单多数：

```
$ python3 -m votecount plurality --ballots b.csv
投票计票：简单多数
候选人：A、B、C（共 7 张选票）
C 3 票（42.8%），A 2 票（28.6%），B 2 票（28.6%）
胜者：C
```

两轮制：

```
$ python3 -m votecount runoff --ballots b.csv
投票计票：两轮制
候选人：A、B、C（共 7 张选票）
第一轮：C 3 票，A 2 票，B 2 票；无人过半
第二轮：C 与 A 相对排序：C 5 票，A 2 票（未计 0 票）
胜者：C
```

即时决选：

```
$ python3 -m votecount irv --ballots b.csv
投票计票：即时决选
候选人：A、B、C（共 7 张选票）
第1轮：A 2 票，B 2 票，C 3 票
淘汰：A（与 B 并列最少，按字典序淘汰）
第2轮：B 4 票，C 3 票
胜者：B
```

波达计分：

```
$ python3 -m votecount borda --ballots b.csv
投票计票：波达计分
候选人：A、B、C（n=3，第 1 位得 3 分）
总分：C 15 分，A 14 分，B 13 分
胜者：C
```

规则对比：

```
$ python3 -m votecount compare --ballots b.csv
投票计票：规则对比
候选人：A、B、C（共 7 张选票）
plurality：胜者 C
runoff：胜者 C
irv：胜者 B
borda：胜者 C
结论：不同计票规则可能产生不同结果
```

生成练习纸与演示页：

```
$ python3 -m votecount sheet --count 8 --seed 1 -o sheet.html --answers
已生成练习纸：sheet.html

$ python3 -m votecount demo -o demo.html
已生成演示页：demo.html
```

### 参数

| 子命令 | 参数 | 说明 |
| --- | --- | --- |
| plurality / runoff / irv / borda / compare | `--ballots CSV` | 选票 CSV 文件路径（必填） |
| 同上 | `--candidates A,B,C` | 可选，登记候选人列表；选票出现未登记候选人时报错 |
| sheet | `--count N` | 题目数量，1..20，默认 8 |
| sheet | `--seed N` | 随机种子，0..2147483647，默认 1，同种子结果一致 |
| sheet | `-o HTML` | 输出练习纸 HTML 路径（必填） |
| sheet | `--answers` | 附带参考答案页 |
| demo | `-o HTML` | 输出演示页 HTML 路径（必填） |

### 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 执行成功 |
| 2 | 输入非法、文件不可读或写入失败，错误信息输出到 stderr |
| 2 | argparse 参数错误（如缺少必填参数、未知子命令），由解析器直接退出 |

## 作为库使用

```python
from votecount import Ballot, plurality, irv, read_ballots, render_sheet, make_questions

# 直接构造选票
ballots = [
    Ballot("选民1", ["A", "B", "C"]),
    Ballot("选民2", ["A", "B", "C"]),
    Ballot("选民3", ["B", "C", "A"]),
]

result = plurality(ballots)
print(result.winner)     # A
print(result.scores)     # {'A': 2.0, 'B': 1.0, 'C': 0.0}

# 从 CSV 读取并做多种规则对比
from votecount import compare_methods, read_ballots
results = compare_methods(read_ballots("b.csv"))
for r in results:
    print(r.method, r.winner)

# 生成练习纸
questions = make_questions(count=8, seed=1)
html_text = render_sheet(questions, answers=True)
```

主要 API：`Ballot`、`Result`、`Question`、`read_ballots(path)`、`validate_ballots(ballots, candidates=None)`、`plurality(ballots)`、`runoff(ballots)`、`irv(ballots)`、`borda(ballots)`、`compare_methods(ballots)`、`make_questions(count, seed)`、`render_sheet(questions, answers)`、`render_demo()`。

## 开发与测试

项目使用标准库 `unittest`，零第三方依赖：

```bash
cd votecount
python3 -m unittest discover -s tests -v
```

共 94 个测试用例，覆盖 CSV 解析（BOM、表头省略、空行、格式错误）、选票校验（空表、重复候选人、未登记候选人）、四种计票规则（含平票、并列淘汰、轮数上限、百分比补足）、题目生成（seed 可复现、count 边界）、HTML 渲染（可用 html.parser 解析、文本转义）与全部 CLI 子命令（退出码 0 与 2）。测试产物全部写入临时目录，不会残留在仓库。

## License

[MIT](LICENSE) © 2026 eastyou
