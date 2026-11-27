# -*- coding: utf-8 -*-
"""使 `python -m votecount` 可直接运行。"""

import sys

from votecount.cli import main

if __name__ == "__main__":
    sys.exit(main())
