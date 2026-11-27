# -*- coding: utf-8 -*-
"""投票计票命令行入口。"""

import argparse
import sys
from typing import Dict, List, Optional, Sequence

from votecount.core import (
    Result,
    _borda,
    _irv,
    _plurality,
    _runoff,
    make_questions,
    read_ballots,
    validate_ballots,
)
from votecount.render import render_demo, render_sheet

_METHOD_CN = {
    "plurality": "简单多数",
    "runoff": "两轮制",
    "irv": "即时决选",
    "borda": "波达计分",
}

_METHODS: Dict[str, object] = {
    "plurality": _plurality,
    "runoff": _runoff,
    "irv": _irv,
    "borda": _borda,
}


def _ensure_utf8_console() -> None:
    """尽量让 stdout/stderr 使用 UTF-8，失败则忽略。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (ValueError, OSError, AttributeError):
            pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="votecount",
        description="数学与公民：投票计票工具（plurality / runoff / irv / borda）",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plurality", "runoff", "irv", "borda", "compare"):
        p = sub.add_parser(name, help="%s 计票" % _METHOD_CN.get(name, name))
        p.add_argument("--ballots", required=True, metavar="CSV", help="选票 CSV 文件路径")
        p.add_argument(
            "--candidates",
            default=None,
            metavar="A,B,C",
            help="可选：登记候选人列表（逗号分隔），选票出现未登记候选人时报错",
        )
    p = sub.add_parser("sheet", help="生成 A4 练习纸")
    p.add_argument("--count", type=int, default=8, help="题目数量（1..20）")
    p.add_argument("--seed", type=int, default=1, help="随机种子（0..2147483647）")
    p.add_argument("-o", "--output", required=True, metavar="HTML", help="输出 HTML 文件路径")
    p.add_argument("--answers", action="store_true", help="附带参考答案页")
    p = sub.add_parser("demo", help="生成四种计票规则演示页")
    p.add_argument("-o", "--output", required=True, metavar="HTML", help="输出 HTML 文件路径")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    _ensure_utf8_console()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except (TypeError, ValueError) as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 2


def _run(args: argparse.Namespace) -> int:
    if args.command in ("plurality", "runoff", "irv", "borda"):
        return _run_method(args)
    if args.command == "compare":
        return _run_compare(args)
    if args.command == "sheet":
        return _run_sheet(args)
    if args.command == "demo":
        return _run_demo(args)
    return 0


def _parse_candidates(text: Optional[str]) -> Optional[List[str]]:
    if text is None:
        return None
    parts = [p.strip() for p in text.split(",")]
    if any(p == "" for p in parts):
        raise ValueError("--candidates 格式错误：候选人间应用逗号分隔")
    return parts


def _run_method(args: argparse.Namespace) -> int:
    ballots = read_ballots(args.ballots)
    candidates = _parse_candidates(args.candidates)
    func = _METHODS[args.command]
    result = func(ballots, candidates)  # type: Result
    print("投票计票：%s" % _METHOD_CN[args.command])
    for line in result.details:
        print(line)
    return 0


def _run_compare(args: argparse.Namespace) -> int:
    ballots = read_ballots(args.ballots)
    candidates = _parse_candidates(args.candidates)
    cands = validate_ballots(ballots, candidates)
    results: List[Result] = [
        _plurality(ballots, cands),
        _runoff(ballots, cands),
        _irv(ballots, cands),
        _borda(ballots, cands),
    ]
    print("投票计票：规则对比")
    print("候选人：%s（共 %d 张选票）" % ("、".join(cands), len(ballots)))
    for result in results:
        winner = result.winner if result.winner is not None else ("平票" if result.tie else "无胜者")
        print("%s：胜者 %s" % (result.method, winner))
    winners = [r.winner for r in results]
    if len(set(winners)) == 1 and winners[0] is not None:
        print("结论：四种计票规则胜者一致")
    else:
        print("结论：不同计票规则可能产生不同结果")
    return 0


def _run_sheet(args: argparse.Namespace) -> int:
    questions = make_questions(args.count, args.seed)
    html_text = render_sheet(questions, args.answers)
    _write_html(args.output, html_text)
    print("已生成练习纸：%s" % args.output)
    return 0


def _run_demo(args: argparse.Namespace) -> int:
    html_text = render_demo()
    _write_html(args.output, html_text)
    print("已生成演示页：%s" % args.output)
    return 0


def _write_html(path: str, html_text: str) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_text)
    except OSError as exc:
        raise ValueError("无法写入文件 %s：%s" % (path, exc))
