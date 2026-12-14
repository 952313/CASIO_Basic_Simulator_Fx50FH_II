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

from typing import Any, Literal, Set

DebugMode = Literal["OFF", "NORMAL", "ALL", "EXTRA"]

# 全局配置开关
DEBUG: DebugMode = "OFF"  # "OFF" | "NORMAL" | "ALL" | "EXTRA"
FRIENDLY_MODE: bool = True  # 友好模式：默认开启；关闭后用于评测机输出格式，debug 默认 OFF，strict 默认 ON
SHOW_WARNINGS: bool = True  # 警告开关：控制非原版严格指令/嵌套警告输出
REAL_CALC_SIM: bool = True  # 真实计算器模拟：十进制 15 位有效数字内部计算，常规显示最多 10 位有效数字
STRICT_REAL_CALC: bool = False  # 真实模式-严格：嵌套 If/While/For 与 Int() 直接报错；普通模拟模式在允许警告时仅警告 1 次
MAX_EXEC_STEPS: int = 100_000
DEBUG_LOG_FILE: str = "debug.txt"

# 计算器合法变量白名单（仅 A, B, C, D, X, Y, M）
ALLOWED_VARS: Set[str] = {"A", "B", "C", "D", "X", "Y", "M"}

KEYWORDS = {
    "if": "IF",
    "then": "THEN",
    "else": "ELSE",
    "ifend": "IFEND",
    "for": "FOR",
    "to": "TO",
    "step": "STEP",
    "next": "NEXT",
    "while": "WHILE",
    "whileend": "WHILEEND",
    "lbl": "LBL",
    "goto": "GOTO",
    "and": "AND",
    "or": "OR",
    "not": "NOT",
}

MODE_COMMANDS = {
    "fix": "FIX",
    "sci": "SCI",
    "norm": "NORM",
    "deg": "DEG",
    "rad": "RAD",
    "gra": "GRA",
}

BUILTIN_FUNCS = {
    "log": "log",
    "ln": "ln",
    "sqrt": "sqrt",
    "rnd": "Rnd",
    "int": "Int",
    "sin": "sin",
    "cos": "cos",
    "tan": "tan",
    "sin-1": "sin⁻¹",
    "cos-1": "cos⁻¹",
    "tan-1": "tan⁻¹",
    "abs": "Abs",
    "pol": "Pol",
    "rec": "Rec",
    "clrmemory": "ClrMemory",
    "clrmem": "ClrMemoryAlias",
    "clearmemory": "ClrMemoryAlias",
    "clearmem": "ClrMemoryAlias",
}

CONSTANTS = {
    "ans": "Ans",
    "ran#": "Ran#",
    "π": "π",
    "pi": "π",
    "e": "e",
}

MULTI_CHAR_OPS = [
    ("→", "ARROW"),
    ("->", "ARROW"),
    ("➡", "ARROW"),
    ("=>", "FAT_ARROW"),
    ("<=", "LE"),
    ("≤", "LE"),
    (">=", "GE"),
    ("≥", "GE"),
    ("<>", "NE"),
    ("≠", "NE"),
    ("m+", "M_PLUS"),
    ("m-", "M_MINUS"),
]

DISP_CHAR = "◢"
FRAC_CHAR = "⌟"
FRAC_CHARS: Set[str] = {FRAC_CHAR, "┘"}
FRACTION_SLASHES: Set[str] = {"⁄", "／"}

PAREN_AUTO_CLOSE_KINDS: Set[str] = {
    "RPAREN",
    "EOF",
    "SEP",
    "DISP",
    "ARROW",
    "FAT_ARROW",
    "M_PLUS",
    "M_MINUS",
    "ELSE",
    "IFEND",
    "NEXT",
    "WHILEEND",
}


def stdout(*args: Any, **kwargs: Any) -> None:
    print(*args, **kwargs)


def debugout(*args: Any, **kwargs: Any) -> None:
    print(*args, **kwargs)