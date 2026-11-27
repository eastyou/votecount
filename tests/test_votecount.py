# -*- coding: utf-8 -*-
"""votecount 单元测试。

仅使用 unittest 与标准库；测试产物写入 tempfile，不留在仓库。
"""

import contextlib
import io
import os
import tempfile
import unittest
from html.parser import HTMLParser
from typing import List

from votecount import __version__
from votecount.core import (
    Ballot,
    Result,
    _borda,
    _irv,
    _plurality,
    _runoff,
    borda,
    compare_methods,
    irv,
    make_questions,
    plurality,
    read_ballots,
    runoff,
    validate_ballots,
)
from votecount.render import render_demo, render_sheet
from votecount.cli import main

DEMO_BALLOTS = [
    Ballot("选民1", ["A", "B", "C"]),
    Ballot("选民2", ["A", "B", "C"]),
    Ballot("选民3", ["B", "C", "A"]),
    Ballot("选民4", ["B", "C", "A"]),
    Ballot("选民5", ["C", "A", "B"]),
    Ballot("选民6", ["C", "A", "B"]),
    Ballot("选民7", ["C", "A", "B"]),
]

ABC_BALLOTS = [
    Ballot("v1", ["A", "B", "C"]),
    Ballot("v2", ["A", "C", "B"]),
    Ballot("v3", ["B", "A", "C"]),
    Ballot("v4", ["C", "B", "A"]),
    Ballot("v5", ["A", "B"]),
]

TIE_BALLOTS = [
    Ballot("v1", ["A", "B"]),
    Ballot("v2", ["B", "A"]),
]

IRV_TIE = [
    Ballot("v1", ["A", "B"]),
    Ballot("v2", ["B", "A"]),
    Ballot("v3", ["C", "A"]),
]

IRV_LIMIT = [
    Ballot("v1", ["A", "B"]),
    Ballot("v2", ["B", "C"]),
    Ballot("v3", ["C", "D"]),
    Ballot("v4", ["D", "A"]),
    Ballot("v5", ["A", "B"]),
    Ballot("v6", ["B", "C"]),
]

BORDA_PARTIAL = [
    Ballot("v1", ["A"]),
    Ballot("v2", ["A", "B"]),
    Ballot("v3", ["B", "C"]),
]


class _BaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_csv(self, content: str, name: str = "b.csv") -> str:
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path


class TestReadBallots(_BaseTestCase):
    def test_read_normal(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>C\nv2,B>A\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 2)
        self.assertEqual(ballots[0].voter, "v1")
        self.assertEqual(ballots[0].ranking, ["A", "B", "C"])

    def test_read_with_header(self) -> None:
        path = self.write_csv("voter,ranking\n张三,A>B\n李四,B>A\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 2)
        self.assertEqual(ballots[1].voter, "李四")

    def test_read_without_header(self) -> None:
        path = self.write_csv("v1,A>B>C\nv2,B>A\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 2)
        self.assertEqual(ballots[0].ranking, ["A", "B", "C"])

    def test_read_bom(self) -> None:
        path = os.path.join(self.dir, "bom.csv")
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write("voter,ranking\nv1,A>B\nv2,B>A\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 2)
        self.assertEqual(ballots[0].ranking, ["A", "B"])

    def test_read_skip_empty_lines(self) -> None:
        path = self.write_csv("voter,ranking\n\nv1,A>B\n\n\nv2,B>A\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 2)

    def test_read_missing_file(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            read_ballots(os.path.join(self.dir, "no_such.csv"))
        self.assertIn("无法读取", str(ctx.exception))

    def test_read_unreadable_directory(self) -> None:
        sub = os.path.join(self.dir, "adir")
        os.mkdir(sub)
        with self.assertRaises(ValueError) as ctx:
            read_ballots(sub)
        self.assertIn("无法读取", str(ctx.exception))

    def test_read_short_row(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B\nv2\n")
        with self.assertRaises(ValueError) as ctx:
            read_ballots(path)
        self.assertIn("格式错误", str(ctx.exception))

    def test_read_empty_ranking(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B\nv2,\n")
        with self.assertRaises(ValueError) as ctx:
            read_ballots(path)
        self.assertIn("排序为空", str(ctx.exception))

    def test_read_bad_ranking_separator(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>\n")
        with self.assertRaises(ValueError) as ctx:
            read_ballots(path)
        self.assertIn("排序格式错误", str(ctx.exception))

    def test_read_blank_voter(self) -> None:
        path = self.write_csv("voter,ranking\n,A>B\n")
        ballots = read_ballots(path)
        self.assertEqual(len(ballots), 1)
        self.assertEqual(ballots[0].voter, "")

    def test_read_names_with_spaces(self) -> None:
        path = self.write_csv("voter,ranking\nv1, A B > C\n")
        ballots = read_ballots(path)
        self.assertEqual(ballots[0].ranking, ["A B", "C"])


class TestValidateBallots(_BaseTestCase):
    def test_validate_empty(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([])
        self.assertIn("选票为空", str(ctx.exception))

    def test_validate_dup_in_ballot(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A", "A", "B"])])
        self.assertIn("重复", str(ctx.exception))

    def test_validate_empty_ranking(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A"]), Ballot("v2", [])])
        self.assertIn("空排序", str(ctx.exception))

    def test_validate_few_candidates(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A"])])
        self.assertIn("少于 2", str(ctx.exception))

    def test_validate_with_candidates_ok(self) -> None:
        result = validate_ballots([Ballot("v1", ["A"])], ["A", "B"])
        self.assertEqual(result, ["A", "B"])

    def test_validate_unregistered_candidate(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A", "C"])], ["A", "B"])
        self.assertIn("未登记", str(ctx.exception))

    def test_validate_candidates_empty(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A", "B"])], [])
        self.assertIn("候选人列表为空", str(ctx.exception))

    def test_validate_candidates_dup(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            validate_ballots([Ballot("v1", ["A", "B"])], ["A", "A", "B"])
        self.assertIn("重复", str(ctx.exception))

    def test_validate_returns_candidate_list(self) -> None:
        result = validate_ballots(ABC_BALLOTS)
        self.assertEqual(result, ["A", "B", "C"])


class TestPlurality(_BaseTestCase):
    def test_plurality_basic(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertEqual(result.method, "plurality")
        self.assertEqual(result.winner, "A")
        self.assertFalse(result.tie)

    def test_plurality_scores(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertEqual(result.scores["A"], 3.0)
        self.assertEqual(result.scores["B"], 1.0)

    def test_plurality_tie(self) -> None:
        result = plurality(TIE_BALLOTS)
        self.assertIsNone(result.winner)
        self.assertTrue(result.tie)

    def test_plurality_tie_details(self) -> None:
        result = plurality(TIE_BALLOTS)
        self.assertTrue(any("平票" in line for line in result.details))

    def test_plurality_percent_total(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertIn("60.0%", result.details[1])
        self.assertIn("20.0%", result.details[1])

    def test_plurality_percent_rounding(self) -> None:
        ballots = (
            [Ballot("v%d" % i, ["A", "B", "C"]) for i in range(4)]
            + [Ballot("v%d" % i, ["B", "C", "A"]) for i in range(4, 7)]
            + [Ballot("v7", ["C", "A", "B"])]
        )
        result = plurality(ballots)
        self.assertIn("A 4 票（50.0%）", result.details[1])
        self.assertIn("B 3 票（37.5%）", result.details[1])
        self.assertIn("C 1 票（12.5%）", result.details[1])

    def test_plurality_winner_details(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertEqual(result.details[-1], "胜者：A")

    def test_plurality_candidates_param(self) -> None:
        result = _plurality([Ballot("v1", ["A"])], ["A", "B"])
        self.assertEqual(result.scores["B"], 0.0)
        self.assertEqual(result.winner, "A")


class TestRunoff(_BaseTestCase):
    def test_runoff_majority_first_round(self) -> None:
        result = runoff([Ballot("v1", ["A", "B"]), Ballot("v2", ["A", "B"]),
                         Ballot("v3", ["A", "B"]), Ballot("v4", ["B", "A"]),
                         Ballot("v5", ["B", "A"])])
        self.assertEqual(result.winner, "A")
        self.assertTrue(any("过半" in line for line in result.details))

    def test_runoff_second_round(self) -> None:
        result = runoff(DEMO_BALLOTS)
        self.assertEqual(result.winner, "C")
        self.assertTrue(any(line.startswith("第二轮") for line in result.details))

    def test_runoff_relative_order(self) -> None:
        result = runoff(DEMO_BALLOTS)
        second = [line for line in result.details if line.startswith("第二轮")][0]
        self.assertIn("C 5 票", second)
        self.assertIn("A 2 票", second)

    def test_runoff_unranked_ignored(self) -> None:
        ballots = [
            Ballot("v1", ["A", "B", "C"]),
            Ballot("v2", ["B", "A", "C"]),
            Ballot("v3", ["A", "C", "B"]),
            Ballot("v4", ["C", "D"]),
        ]
        result = runoff(ballots)
        second = [line for line in result.details if line.startswith("第二轮")][0]
        self.assertIn("未计 1 票", second)

    def test_runoff_second_round_tie(self) -> None:
        ballots = [
            Ballot("v1", ["A", "B"]),
            Ballot("v2", ["B", "A"]),
            Ballot("v3", ["C", "B"]),
        ]
        result = runoff(ballots)
        self.assertIsNone(result.winner)
        self.assertTrue(result.tie)

    def test_runoff_first_round_counts(self) -> None:
        result = runoff(DEMO_BALLOTS)
        self.assertEqual(result.scores["C"], 3.0)
        self.assertEqual(result.scores["A"], 2.0)

    def test_runoff_candidates_param(self) -> None:
        result = _runoff([Ballot("v1", ["A", "B"]), Ballot("v2", ["B", "A"])], ["A", "B", "C"])
        self.assertEqual(result.scores["C"], 0.0)


class TestIrv(_BaseTestCase):
    def test_irv_majority_round1(self) -> None:
        result = irv([Ballot("v1", ["A", "B"]), Ballot("v2", ["A", "B"]),
                      Ballot("v3", ["A", "B"]), Ballot("v4", ["B", "A"]),
                      Ballot("v5", ["B", "A"])])
        self.assertEqual(result.winner, "A")
        self.assertTrue(any(line.startswith("第1轮") for line in result.details))

    def test_irv_elimination(self) -> None:
        result = irv(DEMO_BALLOTS)
        self.assertEqual(result.winner, "B")
        self.assertTrue(any("淘汰" in line for line in result.details))

    def test_irv_elimination_order(self) -> None:
        result = irv(DEMO_BALLOTS)
        eliminated = [line for line in result.details if line.startswith("淘汰：")][0]
        self.assertIn("淘汰：A", eliminated)

    def test_irv_tie_elimination_dict_order(self) -> None:
        result = irv(IRV_TIE)
        eliminated = [line for line in result.details if line.startswith("淘汰：")][0]
        self.assertIn("淘汰：A", eliminated)

    def test_irv_notes_tie(self) -> None:
        result = irv(IRV_TIE)
        eliminated = [line for line in result.details if line.startswith("淘汰：")][0]
        self.assertIn("并列最少", eliminated)

    def test_irv_round_limit(self) -> None:
        result = irv(IRV_LIMIT)
        rounds = [line for line in result.details if line.startswith("第")]
        self.assertLessEqual(len(rounds), 4)

    def test_irv_last_remaining(self) -> None:
        result = irv(TIE_BALLOTS)
        self.assertEqual(result.winner, "B")
        self.assertTrue(any(line.startswith("胜者") for line in result.details))

    def test_irv_details_nonempty(self) -> None:
        result = irv(DEMO_BALLOTS)
        self.assertTrue(result.details)

    def test_irv_candidates_param(self) -> None:
        result = _irv([Ballot("v1", ["A", "B"]), Ballot("v2", ["B", "A"])], ["A", "B", "C"])
        self.assertEqual(result.scores["C"], 0.0)


class TestBorda(_BaseTestCase):
    def test_borda_full_ranking(self) -> None:
        result = borda(DEMO_BALLOTS)
        self.assertEqual(result.winner, "C")
        self.assertEqual(result.scores["C"], 15.0)

    def test_borda_scores(self) -> None:
        result = borda(DEMO_BALLOTS)
        self.assertEqual(result.scores["A"], 14.0)
        self.assertEqual(result.scores["B"], 13.0)

    def test_borda_partial_ranking(self) -> None:
        result = borda(BORDA_PARTIAL)
        self.assertEqual(result.winner, "A")
        self.assertEqual(result.scores["C"], 2.0)

    def test_borda_ranking_order(self) -> None:
        result = borda(DEMO_BALLOTS)
        self.assertIn("总分：C 15 分，A 14 分，B 13 分", result.details[1])

    def test_borda_tie(self) -> None:
        result = borda(TIE_BALLOTS)
        self.assertIsNone(result.winner)
        self.assertTrue(result.tie)

    def test_borda_unlisted_zero(self) -> None:
        result = _borda([Ballot("v1", ["A", "B"]), Ballot("v2", ["B", "A"])], ["A", "B", "C", "D"])
        self.assertEqual(result.scores["C"], 0.0)
        self.assertEqual(result.scores["D"], 0.0)

    def test_borda_candidates_param(self) -> None:
        result = _borda([Ballot("v1", ["A", "B"])], ["A", "B", "C"])
        self.assertIn("n=3", result.details[0])


class TestCompare(_BaseTestCase):
    def test_compare_four_results(self) -> None:
        results = compare_methods(DEMO_BALLOTS)
        self.assertEqual(len(results), 4)

    def test_compare_methods_order(self) -> None:
        results = compare_methods(DEMO_BALLOTS)
        self.assertEqual([r.method for r in results], ["plurality", "runoff", "irv", "borda"])

    def test_compare_different_winners(self) -> None:
        results = compare_methods(DEMO_BALLOTS)
        winners = [r.winner for r in results]
        self.assertEqual(winners, ["C", "C", "B", "C"])
        self.assertEqual(len(set(winners)), 2)


class TestQuestions(_BaseTestCase):
    def test_make_questions_count(self) -> None:
        questions = make_questions(8, 1)
        self.assertEqual(len(questions), 8)

    def test_make_questions_seed_reproducible(self) -> None:
        q1 = make_questions(8, 7)
        q2 = make_questions(8, 7)
        for a, b in zip(q1, q2):
            self.assertEqual(a.kind, b.kind)
            self.assertEqual(a.title, b.title)
            self.assertEqual(a.ballot_lines, b.ballot_lines)
            self.assertEqual(a.answer, b.answer)

    def test_make_questions_count_zero(self) -> None:
        with self.assertRaises(ValueError):
            make_questions(0, 1)

    def test_make_questions_count_too_many(self) -> None:
        with self.assertRaises(ValueError):
            make_questions(21, 1)

    def test_make_questions_count_not_int(self) -> None:
        with self.assertRaises(ValueError):
            make_questions("8", 1)

    def test_make_questions_seed_negative(self) -> None:
        with self.assertRaises(ValueError):
            make_questions(8, -1)

    def test_make_questions_seed_too_large(self) -> None:
        with self.assertRaises(ValueError):
            make_questions(8, 2147483648)

    def test_question_kinds_all_present(self) -> None:
        questions = make_questions(8, 1)
        kinds = {q.kind for q in questions}
        self.assertEqual(kinds, {"first", "borda", "irv", "compare"})

    def test_question_fields_valid(self) -> None:
        questions = make_questions(8, 1)
        for q in questions:
            self.assertTrue(q.answer)
            self.assertGreaterEqual(len(q.candidates), 2)
            self.assertGreaterEqual(len(q.ballot_lines), 6)


class TestRender(_BaseTestCase):
    def assert_parseable(self, text: str) -> None:
        parser = HTMLParser()
        parser.feed(text)
        parser.close()

    def test_render_sheet_parseable(self) -> None:
        questions = make_questions(4, 1)
        self.assert_parseable(render_sheet(questions, False))

    def test_render_sheet_contains_titles(self) -> None:
        questions = make_questions(4, 1)
        html_text = render_sheet(questions, False)
        for q in questions:
            self.assertIn(q.title, html_text)

    def test_render_sheet_no_answers_by_default(self) -> None:
        questions = make_questions(4, 1)
        self.assertNotIn("参考答案", render_sheet(questions, False))

    def test_render_sheet_with_answers(self) -> None:
        questions = make_questions(4, 1)
        self.assertIn("参考答案", render_sheet(questions, True))

    def test_render_sheet_escaped(self) -> None:
        questions = make_questions(4, 1)
        self.assertIn("&gt;", render_sheet(questions, False))

    def test_render_demo_parseable(self) -> None:
        self.assert_parseable(render_demo())

    def test_render_demo_contains_methods(self) -> None:
        html_text = render_demo()
        for name in ("简单多数", "两轮制", "即时决选", "波达计分"):
            self.assertIn(name, html_text)

    def test_render_demo_contains_conclusion(self) -> None:
        self.assertIn("结论", render_demo())


class TestCli(_BaseTestCase):
    def run_main(self, argv: List[str]) -> int:
        return main(argv)

    def test_main_plurality(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B\nv2,A>B\nv3,B>A\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["plurality", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("胜者：A", out.getvalue())

    def test_main_runoff(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>C\nv2,A>B>C\nv3,B>C>A\nv4,B>C>A\nv5,C>A>B\nv6,C>A>B\nv7,C>A>B\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["runoff", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("胜者：C", out.getvalue())

    def test_main_irv(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>C\nv2,A>B>C\nv3,B>C>A\nv4,B>C>A\nv5,C>A>B\nv6,C>A>B\nv7,C>A>B\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["irv", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("胜者：B", out.getvalue())

    def test_main_borda(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>C\nv2,A>B>C\nv3,B>C>A\nv4,B>C>A\nv5,C>A>B\nv6,C>A>B\nv7,C>A>B\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["borda", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("胜者：C", out.getvalue())

    def test_main_compare(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B>C\nv2,A>B>C\nv3,B>C>A\nv4,B>C>A\nv5,C>A>B\nv6,C>A>B\nv7,C>A>B\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["compare", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("结论", out.getvalue())

    def test_main_sheet(self) -> None:
        out_path = os.path.join(self.dir, "sheet.html")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["sheet", "--count", "2", "--seed", "1", "-o", out_path])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(out_path))

    def test_main_sheet_answers(self) -> None:
        out_path = os.path.join(self.dir, "sheet.html")
        code = self.run_main(["sheet", "--count", "2", "--seed", "1", "-o", out_path, "--answers"])
        self.assertEqual(code, 0)
        with open(out_path, "r", encoding="utf-8") as f:
            self.assertIn("参考答案", f.read())

    def test_main_demo(self) -> None:
        out_path = os.path.join(self.dir, "demo.html")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["demo", "-o", out_path])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(out_path))

    def test_main_missing_ballots_argument(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            self.run_main(["plurality"])
        self.assertEqual(ctx.exception.code, 2)

    def test_main_unknown_command(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            self.run_main(["bogus"])
        self.assertEqual(ctx.exception.code, 2)

    def test_main_help(self) -> None:
        with self.assertRaises(SystemExit) as ctx:
            self.run_main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_main_missing_file(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = self.run_main(["plurality", "--ballots", os.path.join(self.dir, "nope.csv")])
        self.assertEqual(code, 2)
        self.assertIn("错误：", err.getvalue())

    def test_main_unregistered_candidate(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = self.run_main(["plurality", "--ballots", path, "--candidates", "A,C"])
        self.assertEqual(code, 2)
        self.assertIn("未登记", err.getvalue())

    def test_main_invalid_count_zero(self) -> None:
        out_path = os.path.join(self.dir, "sheet.html")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = self.run_main(["sheet", "--count", "0", "-o", out_path])
        self.assertEqual(code, 2)
        self.assertIn("错误：", err.getvalue())

    def test_main_invalid_count_too_many(self) -> None:
        out_path = os.path.join(self.dir, "sheet.html")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = self.run_main(["sheet", "--count", "21", "-o", out_path])
        self.assertEqual(code, 2)
        self.assertIn("错误：", err.getvalue())

    def test_main_compare_tie(self) -> None:
        path = self.write_csv("voter,ranking\nv1,A>B\nv2,B>A\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.run_main(["compare", "--ballots", path])
        self.assertEqual(code, 0)
        self.assertIn("平票", out.getvalue())


class TestEdgeCases(_BaseTestCase):
    def test_percent_sum_is_100(self) -> None:
        for ballots in (ABC_BALLOTS, DEMO_BALLOTS, TIE_BALLOTS):
            result = plurality(ballots)
            detail = result.details[1]
            values = []
            for chunk in detail.split("，"):
                if "%" in chunk:
                    values.append(float(chunk.split("%")[0].split("（")[-1]))
            self.assertAlmostEqual(sum(values), 100.0)

    def test_scores_type(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertIsInstance(result.scores, dict)

    def test_result_is_dataclass(self) -> None:
        result = plurality(ABC_BALLOTS)
        self.assertIsInstance(result, Result)

    def test_ballot_ordering_preserved(self) -> None:
        result = borda([Ballot("v1", ["C", "B", "A"])])
        self.assertEqual(result.scores["C"], 3.0)

    def test_version(self) -> None:
        self.assertEqual(__version__, "0.1.0")

    def test_empty_csv_is_empty_ballots(self) -> None:
        path = self.write_csv("voter,ranking\n")
        self.assertEqual(read_ballots(path), [])


if __name__ == "__main__":
    unittest.main()
