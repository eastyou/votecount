# -*- coding: utf-8 -*-
"""投票计票核心模块。

提供选票 CSV 读取、校验，以及简单多数（plurality）、两轮制（runoff）、
即时决选（IRV）、波达计分（borda）四种计票规则，供课堂讨论
「不同计票规则可能产生不同结果」这一公民教育主题。
"""

import csv
import random
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass
class Ballot:
    """一张选票：投票人与候选人偏好排序。"""

    voter: str
    ranking: List[str]


@dataclass
class Result:
    """一次计票的结果。

    scores 为各候选人的票数或得分；winner 为胜者（平票时为 None）；
    tie 表示是否平票；details 为过程明细行。
    """

    method: str
    scores: Dict[str, float]
    winner: Optional[str]
    tie: bool
    details: List[str] = field(default_factory=list)


@dataclass
class Question:
    """练习纸题目。"""

    index: int
    kind: str
    title: str
    candidates: List[str]
    ballot_lines: List[str]
    answer: str


def read_ballots(path: str) -> List[Ballot]:
    """从 CSV 文件读取选票。

    支持 UTF-8 与 BOM；空行跳过；表头可省略（若首行第二列含「>」则视为数据）。
    文件不存在或不可读时抛出中文 ValueError。
    """
    if not path:
        raise ValueError("选票文件路径不能为空")
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
    except OSError as exc:
        raise ValueError("无法读取文件 %s：%s" % (path, exc))
    ballots: List[Ballot] = []
    first_data = True
    for line_no, row in enumerate(rows, start=1):
        if not row:
            continue
        if all(cell.strip() == "" for cell in row):
            continue
        if first_data:
            first_data = False
            if len(row) >= 2 and ">" in row[1]:
                pass  # 表头省略，首行即数据
            else:
                continue  # 首行为表头，跳过
        if len(row) < 2:
            raise ValueError("第 %d 行格式错误：需要「选民,排序」两列" % line_no)
        voter = row[0].strip()
        ranking = _parse_ranking(row[1], line_no)
        ballots.append(Ballot(voter, ranking))
    return ballots


def _parse_ranking(text: str, line_no: int) -> List[str]:
    """把排序文本（如 A>B>C）解析为候选人列表，并做基本校验。"""
    if text.strip() == "":
        raise ValueError("第 %d 行排序为空" % line_no)
    parts = [p.strip() for p in text.split(">")]
    if any(p == "" for p in parts):
        raise ValueError("第 %d 行排序格式错误：候选人间应用 > 分隔" % line_no)
    return parts


def _derive_candidates(ballots: Sequence[Ballot]) -> List[str]:
    """按出现顺序收集全部候选人（去重）。"""
    known: List[str] = []
    seen: set = set()
    for ballot in ballots:
        for name in ballot.ranking:
            if name not in seen:
                seen.add(name)
                known.append(name)
    return known


def validate_ballots(
    ballots: Sequence[Ballot],
    candidates: Optional[Sequence[str]] = None,
) -> List[str]:
    """校验选票并返回候选人规范列表。

    空选票、空排序、同票内候选人重复、候选人少于 2 人、
    出现未登记候选人（传入 candidates 时）均抛出中文 ValueError。
    """
    if not ballots:
        raise ValueError("选票为空，没有有效选票")
    known = _derive_candidates(ballots)
    if candidates is not None:
        cand_list = list(candidates)
        if not cand_list:
            raise ValueError("候选人列表为空")
        if len(set(cand_list)) != len(cand_list):
            raise ValueError("候选人列表中存在重复")
        allowed: set = set(cand_list)
        for ballot in ballots:
            for name in ballot.ranking:
                if name not in allowed:
                    raise ValueError("选票中出现未登记候选人：%s" % name)
        known = cand_list
    for ballot in ballots:
        if not ballot.ranking:
            raise ValueError("存在空排序选票")
        if len(set(ballot.ranking)) != len(ballot.ranking):
            raise ValueError("同一张选票内候选人重复")
    if len(known) < 2:
        raise ValueError("候选人少于 2 人")
    return known


def plurality(ballots: Sequence[Ballot]) -> Result:
    """简单多数：统计第一选择票数并排名。"""
    return _plurality(ballots, None)


def runoff(ballots: Sequence[Ballot]) -> Result:
    """两轮制：第一轮过半直接胜出，否则前两名按相对顺序再计一轮。"""
    return _runoff(ballots, None)


def irv(ballots: Sequence[Ballot]) -> Result:
    """即时决选：每轮淘汰票数最少的候选人，直到有人过半或只剩一人。"""
    return _irv(ballots, None)


def borda(ballots: Sequence[Ballot]) -> Result:
    """波达计分：n 位候选人时第 1 位得 n 分，依次递减，未列入得 0 分。"""
    return _borda(ballots, None)


def compare_methods(ballots: Sequence[Ballot]) -> List[Result]:
    """依次运行 plurality、runoff、irv、borda 并返回结果列表。"""
    candidates = _derive_candidates(ballots)
    return [
        _plurality(ballots, candidates),
        _runoff(ballots, candidates),
        _irv(ballots, candidates),
        _borda(ballots, candidates),
    ]


def _plurality(
    ballots: Sequence[Ballot],
    candidates: Optional[Sequence[str]],
) -> Result:
    cands = validate_ballots(ballots, candidates)
    total = len(ballots)
    scores: Dict[str, float] = {name: 0.0 for name in cands}
    for ballot in ballots:
        if ballot.ranking:
            scores[ballot.ranking[0]] += 1.0
    ranked = sorted(cands, key=lambda n: (-scores[n], n))
    pcts = _percentages(scores, total)
    details: List[str] = []
    details.append("候选人：%s（共 %d 张选票）" % ("、".join(cands), total))
    parts = ["%s %s 票（%s%%）" % (n, _fmt_votes(scores[n]), _fmt_pct(pcts[n])) for n in ranked]
    details.append("，".join(parts))
    top = scores[ranked[0]]
    top_names = sorted(n for n in cands if scores[n] == top)
    if len(top_names) > 1:
        details.append("平票：%s 各 %s 票" % ("、".join(top_names), _fmt_votes(top)))
        return Result("plurality", scores, None, True, details)
    details.append("胜者：%s" % ranked[0])
    return Result("plurality", scores, ranked[0], False, details)


def _runoff(
    ballots: Sequence[Ballot],
    candidates: Optional[Sequence[str]],
) -> Result:
    cands = validate_ballots(ballots, candidates)
    total = len(ballots)
    scores: Dict[str, float] = {name: 0.0 for name in cands}
    for ballot in ballots:
        if ballot.ranking:
            scores[ballot.ranking[0]] += 1.0
    ranked = sorted(cands, key=lambda n: (-scores[n], n))
    details: List[str] = []
    details.append("候选人：%s（共 %d 张选票）" % ("、".join(cands), total))
    first = "第一轮：%s" % "，".join("%s %s 票" % (n, _fmt_votes(scores[n])) for n in ranked)
    top = scores[ranked[0]]
    if top * 2 > total:
        first += "；%s 过半胜出" % ranked[0]
        details.append(first)
        details.append("胜者：%s" % ranked[0])
        return Result("runoff", scores, ranked[0], False, details)
    first += "；无人过半"
    details.append(first)
    a, b = ranked[0], ranked[1]
    va = 0.0
    vb = 0.0
    ignored = 0
    for ballot in ballots:
        positions: Dict[str, int] = {}
        for i, name in enumerate(ballot.ranking):
            positions[name] = i
        if a in positions and b in positions:
            if positions[a] < positions[b]:
                va += 1.0
            else:
                vb += 1.0
        else:
            ignored += 1
    details.append(
        "第二轮：%s 与 %s 相对排序：%s %s 票，%s %s 票（未计 %d 票）"
        % (a, b, a, _fmt_votes(va), b, _fmt_votes(vb), ignored)
    )
    if va == vb:
        details.append("第二轮平票：%s 与 %s 各 %s 票" % (a, b, _fmt_votes(va)))
        return Result("runoff", scores, None, True, details)
    winner = a if va > vb else b
    details.append("胜者：%s" % winner)
    return Result("runoff", scores, winner, False, details)


def _irv(
    ballots: Sequence[Ballot],
    candidates: Optional[Sequence[str]],
) -> Result:
    cands = validate_ballots(ballots, candidates)
    total = len(ballots)
    alive = list(cands)
    details: List[str] = []
    details.append("候选人：%s（共 %d 张选票）" % ("、".join(cands), total))
    scores: Dict[str, float] = {name: 0.0 for name in cands}
    max_rounds = len(alive)
    round_no = 1
    while len(alive) > 1 and round_no <= max_rounds:
        counts = {name: 0.0 for name in alive}
        for ballot in ballots:
            first = _first_alive(ballot.ranking, alive)
            if first is not None:
                counts[first] += 1.0
        for name in alive:
            scores[name] = counts[name]
        details.append(
            "第%d轮：%s" % (round_no, "，".join("%s %s 票" % (n, _fmt_votes(counts[n])) for n in alive))
        )
        for name in alive:
            if counts[name] * 2 > total:
                details.append("胜者：%s" % name)
                return Result("irv", scores, name, False, details)
        min_votes = min(counts.values())
        min_names = sorted(n for n in alive if counts[n] == min_votes)
        eliminated = min_names[0]
        if len(min_names) > 1:
            details.append(
                "淘汰：%s（与 %s 并列最少，按字典序淘汰）" % (eliminated, "、".join(min_names[1:]))
            )
        else:
            details.append("淘汰：%s（得票最少）" % eliminated)
        alive.remove(eliminated)
        round_no += 1
    if len(alive) == 1:
        details.append("胜者：%s" % alive[0])
        return Result("irv", scores, alive[0], False, details)
    # 达到轮数上限仍无人过半：取票数最多者，并列则平票
    top = max(counts.values())
    top_names = sorted(n for n in counts if counts[n] == top)
    if len(top_names) > 1:
        details.append("达到轮数上限后平票：%s 各 %s 票" % ("、".join(top_names), _fmt_votes(top)))
        return Result("irv", scores, None, True, details)
    details.append("胜者：%s" % top_names[0])
    return Result("irv", scores, top_names[0], False, details)


def _first_alive(ranking: Sequence[str], alive: List[str]) -> Optional[str]:
    """返回排序中第一个仍存活的候选人；全部淘汰则返回 None（该票不计）。"""
    alive_set = set(alive)
    for name in ranking:
        if name in alive_set:
            return name
    return None


def _borda(
    ballots: Sequence[Ballot],
    candidates: Optional[Sequence[str]],
) -> Result:
    cands = validate_ballots(ballots, candidates)
    n = len(cands)
    scores: Dict[str, float] = {name: 0.0 for name in cands}
    for ballot in ballots:
        for i, name in enumerate(ballot.ranking):
            scores[name] += n - i
    ranked = sorted(cands, key=lambda name: (-scores[name], name))
    details: List[str] = []
    details.append("候选人：%s（n=%d，第 1 位得 %d 分）" % ("、".join(cands), n, n))
    details.append("总分：%s" % "，".join("%s %s 分" % (name, _fmt_votes(scores[name])) for name in ranked))
    top = scores[ranked[0]]
    top_names = sorted(name for name in cands if scores[name] == top)
    if len(top_names) > 1:
        details.append("平票：%s 各 %s 分" % ("、".join(top_names), _fmt_votes(top)))
        return Result("borda", scores, None, True, details)
    details.append("胜者：%s" % ranked[0])
    return Result("borda", scores, ranked[0], False, details)


def _percentages(scores: Dict[str, float], total: int) -> Dict[str, float]:
    """得票率保留 1 位小数，最后一位用差额补足，保证总和为 100%。"""
    order = list(scores.keys())
    result: Dict[str, float] = {}
    for name in order[:-1]:
        result[name] = _round1(scores[name] * 100.0 / total)
    used = sum(Decimal(str(result[name])) for name in order[:-1])
    result[order[-1]] = float((Decimal("100") - used).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return result


def _round1(value: float) -> float:
    """按四舍五入保留 1 位小数。"""
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _fmt_votes(value: float) -> str:
    """票数或得分显示：整数不带小数点，否则保留 1 位。"""
    if float(value).is_integer():
        return str(int(value))
    return "%.1f" % value


def _fmt_pct(value: float) -> str:
    """得票率显示：保留 1 位小数。"""
    return "%.1f" % value


def make_questions(count: int, seed: int) -> List[Question]:
    """生成练习纸题目，count 1..20，seed 为 0..2147483647 的整数。"""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("count 必须是整数")
    if count < 1 or count > 20:
        raise ValueError("count 必须在 1..20 之间")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed 必须是整数")
    if seed < 0 or seed > 2147483647:
        raise ValueError("seed 必须在 0..2147483647 之间")
    rng = random.Random(seed)
    questions: List[Question] = []
    kinds = ["first", "borda", "irv", "compare"]
    for i in range(count):
        candidates, ballots = _random_election(rng)
        questions.append(_build_question(kinds[i % 4], candidates, ballots, i + 1))
    return questions


def _random_election(
    rng: random.Random,
) -> Tuple[List[str], List[Ballot]]:
    """随机生成一组小规模选票（3-4 位候选人、6-12 张排序选票）。"""
    pool = list("ABCD")
    rng.shuffle(pool)
    n = rng.randint(3, 4)
    candidates = pool[:n]
    m = rng.randint(6, 12)
    ballots: List[Ballot] = []
    for j in range(m):
        perm = list(candidates)
        rng.shuffle(perm)
        k = rng.randint(2, n)
        ballots.append(Ballot("选民%d" % (j + 1), perm[:k]))
    # 确保每位候选人都至少出现在一张选票中，避免题目候选人缺失
    present: set = set()
    for ballot in ballots:
        present.update(ballot.ranking)
    for name in candidates:
        if name not in present:
            for ballot in ballots:
                if len(ballot.ranking) < n:
                    ballot.ranking.append(name)
                    break
    return candidates, ballots


def _build_question(
    kind: str,
    candidates: List[str],
    ballots: Sequence[Ballot],
    index: int,
) -> Question:
    """根据题型构造题目与参考答案。"""
    cands = _derive_candidates(ballots)
    lines = ["%s：%s" % (b.voter, ">".join(b.ranking)) for b in ballots]
    if kind == "first":
        title = "数第一选择票：请统计每位候选人获得的第一选择票数。"
        r = _plurality(ballots, cands)
        answer = "第一选择票数：" + "，".join(
            "%s %s 票" % (n, _fmt_votes(r.scores[n])) for n in cands
        )
    elif kind == "borda":
        title = "波达计分：按规则给每张选票打分并求和（n 位候选人第 1 位得 n 分，未列入得 0 分），写出各候选人总分与胜者。"
        r = _borda(ballots, cands)
        answer = "波达总分：" + "，".join(
            "%s %s 分" % (n, _fmt_votes(r.scores[n])) for n in cands
        )
    elif kind == "irv":
        title = "即时决选：逐轮淘汰得票最少的候选人（并列按字典序淘汰），写出淘汰顺序与最终胜者。"
        r = _irv(ballots, cands)
        elim = []
        for line in r.details:
            if line.startswith("淘汰："):
                elim.append(line.split("：", 1)[1].split("（", 1)[0].strip())
        answer = "IRV 淘汰顺序：" + (" → ".join(elim) if elim else "无淘汰")
        answer += "；胜者：" + (r.winner if r.winner is not None else "平票")
    else:
        title = "比较规则：分别用简单多数、两轮制、即时决选、波达计分判断胜者，它们是否一致？"
        results = [_plurality(ballots, cands), _runoff(ballots, cands), _irv(ballots, cands), _borda(ballots, cands)]
        names = ["plurality", "runoff", "irv", "borda"]
        parts = []
        for m, r in zip(names, results):
            w = r.winner if r.winner is not None else ("平票" if r.tie else "无")
            parts.append("%s：%s" % (m, w))
        winners = [r.winner for r in results]
        if len(set(winners)) == 1 and winners[0] is not None:
            answer = "；".join(parts) + "；四方法胜者一致"
        else:
            answer = "；".join(parts) + "；四方法胜者不完全一致"
    return Question(index, kind, title, cands, lines, answer)
