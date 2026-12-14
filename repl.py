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

from typing import Optional

from config import (
    DEBUG,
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

HELP_TEXT = """CASIO FX-50 / BASIC 交互解释器帮助:
- 赋值与变量: 0->A（返回设置的值；合法变量仅 A, B, C, D, X, Y, M）
- 比较运算: A=1、A=0 等返回 1（真）或 0（假），无 True/False
- 分数显示: ⌟ 或 ┘ 创建分数，默认显示真分数、带分数或整数；/ 的结果保持小数
- 指数与根号: ²、³、⁻¹（倒数）、³√（立方根）；也支持 sqrt(x)
- 清除寄存器: 直接输入 ClrMemory 重置所有变量与 Ans；非严格模式另支持 ClrMem/ClearMemory/ClearMem
- 简写与函数: 支持 .1 写法、3AB（隐式乘法，数字在变量前）、sin(30->A 省略末尾右括号、log(base, x)、Pol(x, y)、Rec(r, θ)、π、e、Ran#、Ans
- 严格模式: STRICT ON / STRICT OFF（真实模式-严格：嵌套 If/While/For 与 Int() 直接报错；普通模拟模式在允许警告时仅警告 1 次）
- 警告开关: WARN ON / WARN OFF（控制非原版严格指令/嵌套警告输出）
- 输入默认值: ?->变量 提示 "请输入 变量名 [默认值]: "，直接回车保留原值
- 模式切换: Fix 0 / Sci 9 / Norm 2（开机默认 Norm 2）/ Deg / Rad / Gra（无多余回复，直接继续）
- 调试开关: DEBUG NORMAL / ALL / EXTRA / OFF（输出 Debug set to XX.；EXTRA 会将 ALL+EXTRA 写入 debug.txt）
- 退出命令: EXIT / QUIT（或 Ctrl+C / Ctrl+Z）"""

CHARS_TEXT = """CASIO BASIC 常用特殊字符与符号速查（可直接复制）:
- 赋值与流转: ->  ➡  =>  ?
- 显示与分隔: ◢（暂停显示）  :（语句分隔）
- 算术与乘方: +  -  −  *  /  ^  ²  ³  ⁻¹  √ / ³√ / sqrt（开方）  ⌟ / ┘（分数符）  ⁄  ／
- 组合与科学计数: nCr  nPr  Exp
- 常数与随机数: π  e  Ran#  Ans
- 比较与逻辑: =  <>  ≠  <=  ≤  >=  ≥  And  Or  Not
- 函数与坐标: sin  cos  tan  sin-1  cos-1  tan-1  log  ln  Rnd  Int  Abs  Pol  Rec  ClrMemory
- 简写示例: .1（等同 0.1）、sin(30->A（行末/箭头前可省略末尾 ')'）"""

VALID_DEBUG_LEVELS = {"NORMAL", "ALL", "EXTRA", "OFF"}


def run_repl(
    initial_debug: Optional[DebugMode] = None,
    friendly: bool = FRIENDLY_MODE,
    warnings: bool = SHOW_WARNINGS,
    real_calc_sim: bool = REAL_CALC_SIM,
    strict_real_calc: Optional[bool] = None,
    debug_file: str = DEBUG_LOG_FILE,
) -> None:
    effective_debug: DebugMode
    if initial_debug is None:
        effective_debug = DEBUG if friendly else "OFF"
    else:
        effective_debug = initial_debug

    effective_strict: bool
    if strict_real_calc is None:
        effective_strict = STRICT_REAL_CALC if friendly else True
    else:
        effective_strict = strict_real_calc

    interp = FX50Interpreter(
        input_provider=None,
        stdout_sink=stdout,
        debug=effective_debug,
        friendly=friendly,
        warnings=warnings,
        real_calc_sim=real_calc_sim,
        strict_real_calc=effective_strict,
        debug_file=debug_file,
    )

    while True:
        try:
            prompt = ">>> " if interp.friendly else ""
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            stdout("")
            break

        stripped = line.strip()
        if not stripped:
            continue

        upper = stripped.upper()
        if upper in {"EXIT", "QUIT"}:
            break

        if upper == "HELP":
            stdout(HELP_TEXT)
            continue

        if upper == "CHARS":
            stdout(CHARS_TEXT)
            continue

        if upper.startswith("STRICT"):
            parts = stripped.split()
            if len(parts) == 2 and parts[1].upper() in {"ON", "OFF"}:
                flag = parts[1].upper() == "ON"
                interp.strict_real_calc = flag
                stdout(f"Strict mode set to {parts[1].upper()}.")
            else:
                stdout("用法: STRICT ON/OFF")
            continue

        if upper.startswith("WARN"):
            parts = stripped.split()
            if len(parts) == 2 and parts[1].upper() in {"ON", "OFF"}:
                flag = parts[1].upper() == "ON"
                interp.warnings = flag
                stdout(f"Warnings set to {parts[1].upper()}.")
            else:
                stdout("用法: WARN ON/OFF")
            continue

        if upper.startswith("DEBUG"):
            parts = stripped.split()
            if len(parts) == 2 and parts[1].upper() in VALID_DEBUG_LEVELS:
                target_dbg: DebugMode = parts[1].upper()  # type: ignore[assignment]
                interp.debug = target_dbg
                stdout(f"Debug set to {target_dbg}.")
            else:
                stdout("用法: DEBUG NORMAL/ALL/EXTRA/OFF")
            continue

        try:
            ast_obj = parse_fx50_to_ast(
                stripped, strict_real_calc=interp.strict_real_calc
            )
            body = ast_obj.get("body", [])
            if not body:
                continue

            has_explicit_output = any(
                s.get("type") in {"ExprStmt", "DispStmt", "ModeStmt"} for s in body
            )

            interp.steps = 0
            interp._global_labels.clear()
            interp._collect_global_labels(body)
            try:
                interp._exec_block(body)
            finally:
                interp._close_debug_file()

            if not has_explicit_output:
                stdout(interp._format_display(interp.ans))
        except Exception as exc:
            stdout(f"错误: {exc}")