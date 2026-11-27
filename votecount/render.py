# -*- coding: utf-8 -*-
"""投票计票 HTML 渲染：练习纸与规则演示页。

HTML 一律使用字符串拼接 + html.escape，禁止 xml.etree。
"""

import html
from typing import List, Sequence

from votecount.core import Ballot, Question, Result, borda, irv, plurality, runoff

_METHOD_CN = {
    "plurality": "简单多数",
    "runoff": "两轮制",
    "irv": "即时决选",
    "borda": "波达计分",
}

_METHOD_RULE = {
    "plurality": "只统计每位候选人的第一选择票数，得票最多者胜出；这是最常用的简单规则。",
    "runoff": "第一轮若有人票数过半直接胜出；否则前两名进入第二轮，按每张选票中两人的相对顺序重新计票。",
    "irv": "每轮统计第一选择，淘汰票数最少者（并列按字典序），直到有人过半或只剩一人；支持选民把票顺延给下一选择。",
    "borda": "n 位候选人时，第 1 位得 n 分、第 2 位得 n-1 分，依次递减，未列入的候选人得 0 分，按总分排名。",
}

_DEMO_BALLOTS: List[Ballot] = [
    Ballot("选民1", ["A", "B", "C"]),
    Ballot("选民2", ["A", "B", "C"]),
    Ballot("选民3", ["B", "C", "A"]),
    Ballot("选民4", ["B", "C", "A"]),
    Ballot("选民5", ["C", "A", "B"]),
    Ballot("选民6", ["C", "A", "B"]),
    Ballot("选民7", ["C", "A", "B"]),
]


def _fmt_number(value: float) -> str:
    """数值显示：整数不带小数点，否则保留 1 位。"""
    if float(value).is_integer():
        return str(int(value))
    return "%.1f" % value


def render_sheet(questions: Sequence[Question], answers: bool) -> str:
    """渲染 A4 练习纸 HTML，answers 为 True 时附带参考答案页。"""
    body: List[str] = []
    body.append('<div class="page">')
    body.append('<h1>投票计票练习</h1>')
    body.append('<p class="meta">姓名：____________　班级：____________　日期：____________</p>')
    body.append(
        '<p class="rule">选票格式：每行一个选民与其偏好排序，候选人间用 &gt; 分隔，'
        '例如「选民1：A&gt;B&gt;C」表示该选民最喜欢 A，其次 B，最后 C。</p>'
    )
    for q in questions:
        body.append(_render_question(q))
    body.append('</div>')
    if answers:
        body.append('<div class="page answers">')
        body.append('<h2>参考答案</h2>')
        for q in questions:
            body.append(
                '<p class="answer"><strong>%d. %s</strong>　%s</p>'
                % (q.index, html.escape(q.title), html.escape(q.answer))
            )
        body.append('</div>')
    return _wrap_html(_SHEET_CSS, "".join(body))


def _render_question(q: Question) -> str:
    parts: List[str] = []
    parts.append('<div class="question">')
    parts.append('<p class="qtitle"><strong>%d.</strong> %s</p>' % (q.index, html.escape(q.title)))
    parts.append('<p class="qmeta">候选人：%s</p>' % html.escape("、".join(q.candidates)))
    parts.append('<table class="ballots">')
    parts.append('<tr><th>选民</th><th>排序</th></tr>')
    for line in q.ballot_lines:
        voter, ranking = line.split("：", 1)
        parts.append(
            '<tr><td>%s</td><td>%s</td></tr>' % (html.escape(voter), html.escape(ranking))
        )
    parts.append('</table>')
    parts.append('</div>')
    return "".join(parts)


def render_demo() -> str:
    """渲染四种计票规则对比演示页。"""
    results: List[Result] = [
        plurality(_DEMO_BALLOTS),
        runoff(_DEMO_BALLOTS),
        irv(_DEMO_BALLOTS),
        borda(_DEMO_BALLOTS),
    ]
    body: List[str] = []
    body.append('<div class="page">')
    body.append('<h1>投票计票：四种规则对比</h1>')
    body.append(
        '<p class="intro">同一组选票，使用不同计票规则可能得出不同结果。'
        '下面用 7 张排序选票演示简单多数、两轮制、即时决选与波达计分，'
        '这是「数学与公民」课堂讨论投票公平性的经典案例。</p>'
    )
    body.append('<h2>示例选票（共 %d 张）</h2>' % len(_DEMO_BALLOTS))
    body.append('<table class="ballots">')
    body.append('<tr><th>选民</th><th>排序</th></tr>')
    for ballot in _DEMO_BALLOTS:
        body.append(
            '<tr><td>%s</td><td>%s</td></tr>'
            % (html.escape(ballot.voter), html.escape(">".join(ballot.ranking)))
        )
    body.append('</table>')
    body.append('<h2>四种计票规则的结果</h2>')
    body.append('<div class="cards">')
    for result in results:
        body.append(_render_card(result))
    body.append('</div>')
    winners = [r.winner for r in results]
    if len(set(winners)) == 1 and winners[0] is not None:
        conclusion = "本例中四种计票规则的胜者一致，均为 %s。" % winners[0]
    else:
        conclusion = (
            "本例中不同计票规则产生了不同结果：简单多数、两轮制、波达计分都判 %s 胜出，"
            "而即时决选判 %s 胜出。可见计票规则的选择会改变最终结果，"
            "这正是课堂讨论「公平投票」的要点。"
        )
    body.append('<p class="conclusion">结论：%s</p>' % html.escape(conclusion))
    body.append('</div>')
    return _wrap_html(_DEMO_CSS, "".join(body))


def _render_card(result: Result) -> str:
    parts: List[str] = []
    parts.append('<div class="card">')
    parts.append('<h3>%s（%s）</h3>' % (html.escape(_METHOD_CN[result.method]), html.escape(result.method)))
    parts.append('<p class="rule">%s</p>' % html.escape(_METHOD_RULE[result.method]))
    rows = sorted(result.scores.items(), key=lambda kv: (-kv[1], kv[0]))
    parts.append('<table class="scores">')
    parts.append('<tr><th>候选人</th><th>票数/得分</th></tr>')
    for name, score in rows:
        parts.append(
            '<tr><td>%s</td><td>%s</td></tr>' % (html.escape(name), _fmt_number(score))
        )
    parts.append('</table>')
    if result.winner is not None:
        winner_text = "胜者：%s" % result.winner
    elif result.tie:
        winner_text = "平票"
    else:
        winner_text = "无胜者"
    parts.append('<p class="winner">%s</p>' % html.escape(winner_text))
    parts.append('</div>')
    return "".join(parts)


def _wrap_html(css: str, body: str) -> str:
    return (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>投票计票</title>\n'
        '<style>\n%s\n</style>\n</head>\n<body>\n%s\n</body>\n</html>\n'
        % (css, body)
    )


_SHEET_CSS = """
body { font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif; background: #eef0f2; margin: 0; padding: 20px 0; }
.page { width: 794px; min-height: 1122px; margin: 0 auto 24px; background: #fff; padding: 46px 56px; box-sizing: border-box; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
h1 { text-align: center; font-size: 26px; margin: 0 0 6px; }
h2 { font-size: 20px; border-bottom: 2px solid #4a6fa5; padding-bottom: 4px; }
.meta { text-align: center; color: #555; font-size: 14px; }
.rule { font-size: 12px; color: #666; background: #f5f7fa; border: 1px solid #d8dee6; padding: 8px 10px; border-radius: 4px; }
.question { margin: 18px 0; page-break-inside: avoid; }
.qtitle { font-size: 15px; margin: 6px 0; }
.qmeta { font-size: 13px; color: #444; margin: 2px 0; }
table.ballots { border-collapse: collapse; font-size: 13px; margin: 6px 0; }
table.ballots th, table.ballots td { border: 1px solid #9aa7b4; padding: 3px 12px; text-align: left; }
table.ballots th { background: #e7edf5; }
.answers .answer { font-size: 13px; margin: 8px 0; }
@media print { body { background: #fff; padding: 0; } .page { box-shadow: none; margin: 0 auto; } }
"""

_DEMO_CSS = """
body { font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif; background: #eef0f2; margin: 0; padding: 20px 0; }
.page { width: 820px; margin: 0 auto; background: #fff; padding: 40px 48px; box-sizing: border-box; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
h1 { text-align: center; font-size: 26px; margin: 0 0 8px; }
h2 { font-size: 19px; border-bottom: 2px solid #4a6fa5; padding-bottom: 4px; }
.intro { font-size: 14px; color: #444; }
table.ballots { border-collapse: collapse; font-size: 13px; margin: 8px 0; }
table.ballots th, table.ballots td { border: 1px solid #9aa7b4; padding: 3px 12px; text-align: left; }
table.ballots th { background: #e7edf5; }
.cards { display: flex; flex-wrap: wrap; gap: 16px; margin: 12px 0; }
.card { border: 1px solid #c9d4e0; border-radius: 8px; padding: 12px 14px; width: 360px; box-sizing: border-box; background: #fafcff; }
.card h3 { margin: 0 0 6px; font-size: 16px; color: #2c4a75; }
.card .rule { font-size: 12px; color: #555; margin: 0 0 8px; }
table.scores { border-collapse: collapse; font-size: 13px; }
table.scores th, table.scores td { border: 1px solid #b7c3cf; padding: 2px 10px; text-align: left; }
table.scores th { background: #eef2f7; }
.winner { font-size: 14px; font-weight: bold; color: #1d5f1d; margin: 8px 0 0; }
.conclusion { font-size: 14px; background: #fff7e6; border: 1px solid #f0d9a8; padding: 10px 12px; border-radius: 4px; }
@media print { body { background: #fff; padding: 0; } .page { box-shadow: none; } }
"""
