from __future__ import annotations

from typing import Any, Literal, Set

DebugMode = Literal["OFF", "NORMAL", "ALL", "EXTRA"]

# 全局配置开关
DEBUG: DebugMode = "OFF"  # "OFF" | "NORMAL" | "ALL" | "EXTRA"
REAL_CALC_SIM: bool = True  # 真实计算器模拟：十进制 15 位有效数字内部计算，常规显示最多 10 位有效数字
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
    "cls": "CLS",
}

BUILTIN_FUNCS = {
    "log": "log",
    "ln": "ln",
    "rnd": "Rnd",
    "sin": "sin",
    "cos": "cos",
    "tan": "tan",
    "sin-1": "sin⁻¹",
    "cos-1": "cos⁻¹",
    "tan-1": "tan⁻¹",
    "abs": "Abs",
    "pol": "Pol",
    "rec": "Rec",
}

CONSTANTS = {
    "ans": "Ans",
    "ran#": "Ran#",
    "π": "π",
    "pi": "π",
    "e": "e",
}

MULTI_CHAR_OPS = [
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