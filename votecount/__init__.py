# -*- coding: utf-8 -*-
"""投票计票：数学与公民主题的四种投票计票规则教学工具。"""

from votecount.core import (
    Ballot,
    Question,
    Result,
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

__version__ = "0.1.0"

__all__ = [
    "Ballot",
    "Result",
    "Question",
    "read_ballots",
    "validate_ballots",
    "plurality",
    "runoff",
    "irv",
    "borda",
    "compare_methods",
    "make_questions",
    "render_sheet",
    "render_demo",
    "__version__",
]
