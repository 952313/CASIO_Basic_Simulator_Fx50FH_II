#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#    CASIO BASIC For fx-50FH II
#    Copyright (C) 2026 Yang Jincheng

#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.

#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.

#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.

from __future__ import annotations

import sys
from pathlib import Path

from config import DEBUG_LOG_FILE, REAL_CALC_SIM, stdout
from main import parse_cli_options, run_direct_script


def main() -> None:
    raw_args = sys.argv[1:]
    friendly, dbg_override, strict_override, warn_override, rest = parse_cli_options(raw_args)
    if not rest:
        raise SystemExit("用法: python3 run_file.py <源码文件路径> [参数...]")

    code_path = Path(rest[0])
    script_text = code_path.read_text(encoding="utf-8")

    # 评测机默认关闭友好模式（除非显式传了 on / --friendly）
    effective_friendly = friendly if any(a.lower() in {"on", "--friendly", "friendly"} for a in raw_args) else False

    run_direct_script(
        script_text,
        real_calc_sim=REAL_CALC_SIM,
        friendly=effective_friendly,
        warnings=warn_override,
        debug=dbg_override,
        strict_real_calc=strict_override,
    )


if __name__ == "__main__":
    main()
