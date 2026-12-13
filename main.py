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
from typing import List, Optional, Tuple

from config import (
    DEBUG_LOG_FILE,
    FRIENDLY_MODE,
    REAL_CALC_SIM,
    SHOW_WARNINGS,
    STRICT_REAL_CALC,
    DebugMode,
    stdout,
)
from interpreter import FX50Interpreter
from parser import parse_fx50_to_ast
from repl import run_repl

VALID_DEBUG_MODES = {"OFF", "NORMAL", "ALL", "EXTRA"}
OFF_TOKENS = {"off", "--no-friendly", "no-friendly", "--off"}


def _parse_bool_flag(val: str) -> Optional[bool]:
    v = val.strip().lower()
    if v in {"1", "on", "true", "yes"}:
        return True
    if v in {"0", "off", "false", "no"}:
        return False
    return None


def parse_cli_options(
    argv: List[str],
) -> Tuple[bool, Optional[DebugMode], Optional[bool], Optional[bool], List[str]]:
    """
    解析命令行参数：
    - 凡是 '-' 或 '--' 开头的参数一律视为选项/参数，不拼入代码
    - 返回 (friendly, debug_override, strict_override, warnings_override, remaining_code_args)
    """
    friendly = FRIENDLY_MODE
    debug_override: Optional[DebugMode] = None
    strict_override: Optional[bool] = None
    warnings_override: Optional[bool] = None
    rest: List[str] = []

    i = 0
    n = len(argv)
    while i < n:
        arg = argv[i]
        low = arg.lower()

        # 友好模式开关
        if low in OFF_TOKENS:
            friendly = False
            i += 1
            continue
        if low in {"on", "--friendly", "friendly"}:
            friendly = True
            i += 1
            continue
        if low == "--friendly" and i + 1 < n:
            parsed = _parse_bool_flag(argv[i + 1])
            if parsed is not None:
                friendly = parsed
                i += 2
                continue
            i += 1
            continue
        if low.startswith("--friendly="):
            parsed = _parse_bool_flag(arg.split("=", 1)[1])
            if parsed is not None:
                friendly = parsed
            i += 1
            continue

        # 严格模式开关（未显式指定时保持 None，交由解释器按 friendly 决定：friendly=False 默认 True）
        if low in {"--strict", "--strict-on"}:
            strict_override = True
            i += 1
            continue
        if low in {"--no-strict", "--strict-off"}:
            strict_override = False
            i += 1
            continue
        if low == "--strict" and i + 1 < n:
            parsed = _parse_bool_flag(argv[i + 1])
            if parsed is not None:
                strict_override = parsed
                i += 2
                continue
            strict_override = True
            i += 1
            continue
        if low.startswith("--strict="):
            parsed = _parse_bool_flag(arg.split("=", 1)[1])
            if parsed is not None:
                strict_override = parsed
            i += 1
            continue

        # 警告输出开关（未显式指定时保持 None，交由解释器按 friendly 决定：friendly=False 默认 False）
        if low in {"--warnings", "--warn", "--warn-on"}:
            warnings_override = True
            i += 1
            continue
        if low in {"--no-warnings", "--no-warn", "--warn-off"}:
            warnings_override = False
            i += 1
            continue
        if low in {"--warnings", "--warn"} and i + 1 < n:
            parsed = _parse_bool_flag(argv[i + 1])
            if parsed is not None:
                warnings_override = parsed
                i += 2
                continue
            warnings_override = True
            i += 1
            continue
        if low.startswith("--warnings=") or low.startswith("--warn="):
            parsed = _parse_bool_flag(arg.split("=", 1)[1])
            if parsed is not None:
                warnings_override = parsed
            i += 1
            continue

        # debug 模式开关
        if low == "--debug" and i + 1 < n:
            val_u = argv[i + 1].upper()
            if val_u in VALID_DEBUG_MODES:
                debug_override = val_u  # type: ignore[assignment]
            i += 2
            continue
        if low.startswith("--debug="):
            val_u = arg.split("=", 1)[1].upper()
            if val_u in VALID_DEBUG_MODES:
                debug_override = val_u  # type: ignore[assignment]
            i += 1
            continue

        # 只要是 '-' 或 '--' 开头的参数，一律作为参数消费，不识别成代码
        if arg.startswith("-"):
            i += 1
            continue

        rest.append(arg)
        i += 1
    return friendly, debug_override, strict_override, warnings_override, rest


def run_direct_script(
    script: str,
    real_calc_sim: bool = REAL_CALC_SIM,
    friendly: bool = FRIENDLY_MODE,
    warnings: Optional[bool] = None,
    debug: Optional[DebugMode] = None,
    strict_real_calc: Optional[bool] = None,
) -> None:
    effective_strict = (
        (STRICT_REAL_CALC if friendly else True)
        if strict_real_calc is None
        else strict_real_calc
    )
    effective_warnings = (
        (SHOW_WARNINGS if friendly else False)
        if warnings is None
        else warnings
    )
    ast_obj = parse_fx50_to_ast(script.strip(), strict_real_calc=effective_strict)
    interp = FX50Interpreter(
        input_provider=None,
        stdout_sink=stdout,
        debug=debug,
        friendly=friendly,
        warnings=effective_warnings,
        real_calc_sim=real_calc_sim,
        strict_real_calc=effective_strict,
        debug_file=DEBUG_LOG_FILE,
    )
    final_ans = interp.run(ast_obj)
    if friendly:
        stdout("\n=== 最终寄存器状态 ===")
        stdout("Ans =", interp._fmt_raw_val(final_ans))
        for k in sorted(interp.vars.keys()):
            stdout(f"{k} = {interp._fmt_raw_val(interp.vars[k])}")


if __name__ == "__main__":
    preset_script = """Lbl 0:If M=0:Then 1E3→M:IfEnd:Goto 6:Lbl 6:X×(1+.1×(X>0))→X:M◢:?→Y:?→D:(M>1E5)×(D<1E4)=>Goto 6:Y=1=>Goto 1:Y=2=>Goto 2:Y=3=>Goto 3:Y=4=>Goto 4:Lbl 1:Int(Ran#×10+1)→A:Int(Ran#×10+1)+A→A:A◢:?→C:While C=1:Int(Ran#×10+1)+A→A:A◢:A>21=>Goto 7:?→C:WhileEnd:Int(Ran#×10+1)→B:Int(Ran#×10+1)+B→B:While B<17:Int(Ran#×10+1)+B→B:WhileEnd:A◢:B◢:A>B=>Goto 8:Goto 7:Lbl 2:Int(Ran#×10+1)→A:Int(Ran#×10+1)→B:Int(Ran#×10+1)→C:A◢:B◢:C◢:A=B=>Goto 8:A=C=>Goto 8:B=C=>Goto 8:Goto 7:Lbl 3:?→C:Int(Ran#×10+1)→A:A◢:C=A=>Goto 8:Goto 7:Lbl 4:Int(Ran#×10+1)→A:Int(Ran#×10+1)→B:Int(Ran#×10+1)→C:Int(Ran#×10+1)→Y:A◢:B◢:C◢:Y◢:(A=B)+(A=C)+(A=Y)+(B=C)+(B=Y)+(C=Y)→A:4→Y:A=0=>Goto 7:Goto 8"""

    extra_args = sys.argv[1:]
    if not extra_args:
        run_repl(
            initial_debug=None,
            friendly=True,
            warnings=SHOW_WARNINGS,
            real_calc_sim=REAL_CALC_SIM,
            strict_real_calc=None,
            debug_file=DEBUG_LOG_FILE,
        )
    else:
        friendly_flag, dbg_mode, strict_override, warn_override, remaining = parse_cli_options(
            extra_args
        )
        script_to_run = " ".join(remaining).strip() or preset_script
        run_direct_script(
            script_to_run,
            real_calc_sim=False,
            friendly=friendly_flag,
            warnings=warn_override,
            debug=dbg_mode,
            strict_real_calc=strict_override,
        )