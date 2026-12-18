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

import json
import marshal
import math
import random
import re
import sys
from collections import deque
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP, localcontext
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Literal, Optional, Set, Tuple, Union

DebugMode = Literal["OFF", "NORMAL", "ALL", "EXTRA"]

# 全局配置开关（默认：不友好、严格、无警告模式）
DEBUG: DebugMode = "OFF"  # "OFF" | "NORMAL" | "ALL" | "EXTRA"
FRIENDLY_MODE: bool = False  # 友好模式：默认关闭（不友好模式）
SHOW_WARNINGS: bool = False  # 警告开关：默认关闭（无警告模式）
REAL_CALC_SIM: bool = True  # 真实计算器模拟：十进制 15 位有效数字内部计算，常规显示最多 10 位有效数字
STRICT_REAL_CALC: bool = True  # 真实模式-严格：默认开启（严格模式）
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


# ==================== Lexer ====================


@dataclass
class Token:
    kind: str
    value: Any
    line: int
    col: int


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(source)
    line = 1
    col = 1

    def advance(step: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(step):
            if i < n and source[i] == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    while i < n:
        ch = source[i]

        if ch == "\r":
            if i + 1 < n and source[i + 1] == "\n":
                tokens.append(Token("SEP", "\n", line, col))
                advance(2)
            else:
                tokens.append(Token("SEP", "\n", line, col))
                advance(1)
            continue

        if ch == "\n":
            tokens.append(Token("SEP", "\n", line, col))
            advance(1)
            continue

        if ch in (" ", "\t"):
            advance(1)
            continue

        if ch == ":":
            tokens.append(Token("SEP", ":", line, col))
            advance(1)
            continue

        if ch == DISP_CHAR:
            tokens.append(Token("DISP", DISP_CHAR, line, col))
            advance(1)
            continue

        if ch in FRAC_CHARS:
            tokens.append(Token("FRAC_OP", FRAC_CHAR, line, col))
            advance(1)
            continue

        if ch == "?":
            tokens.append(Token("QUESTION", "?", line, col))
            advance(1)
            continue

        if ch == "√":
            tokens.append(Token("SQRT", "√", line, col))
            advance(1)
            continue

        if ch == "²":
            tokens.append(Token("SQUARED", "²", line, col))
            advance(1)
            continue

        if ch == "³":
            tokens.append(Token("CUBED", "³", line, col))
            advance(1)
            continue

        if source.startswith("⁻¹", i):
            tokens.append(Token("INVERSE", "⁻¹", line, col))
            advance(2)
            continue

        if ch == "π":
            tokens.append(Token("CONST", "π", line, col))
            advance(1)
            continue

        lower_rest = source[i:].lower()
        matched_multi = False
        for sym, kind in MULTI_CHAR_OPS:
            if lower_rest.startswith(sym):
                if kind in {"M_PLUS", "M_MINUS"}:
                    after_op = i + len(sym)
                    while after_op < n and source[after_op] in " \t":
                        after_op += 1
                    if (
                        after_op < n
                        and source[after_op] not in ":\r\n"
                        and source[after_op] != DISP_CHAR
                    ):
                        continue
                raw_sym = source[i : i + len(sym)]
                tokens.append(Token(kind, raw_sym, line, col))
                advance(len(sym))
                matched_multi = True
                break
        if matched_multi:
            continue

        if lower_rest.startswith("ran#"):
            tokens.append(Token("CONST", "Ran#", line, col))
            advance(4)
            continue

        num_match = re.match(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", source[i:])
        if num_match:
            raw_num = num_match.group(0)
            tokens.append(Token("NUMBER", raw_num, line, col))
            advance(len(raw_num))
            continue

        exponent_match = re.match(r"E([+-]?\d+)", source[i:])
        if exponent_match:
            raw_exponent = exponent_match.group(0)
            tokens.append(Token("NUMBER", f"1{raw_exponent}", line, col))
            advance(len(raw_exponent))
            continue

        if lower_rest.startswith("ncr"):
            tokens.append(Token("NCR", source[i : i + 3], line, col))
            advance(3)
            continue

        if lower_rest.startswith("npr"):
            tokens.append(Token("NPR", source[i : i + 3], line, col))
            advance(3)
            continue

        if lower_rest.startswith("exp"):
            tokens.append(Token("EXP_OP", source[i : i + 3], line, col))
            advance(3)
            continue

        word_match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", source[i:])
        if word_match:
            word = word_match.group(0)
            lower = word.lower()
            consumed = len(word)

            if (
                lower in {"sin", "cos", "tan"}
                and source[i + consumed : i + consumed + 2] == "-1"
            ):
                inv_key = f"{lower}-1"
                tokens.append(Token("FUNC", BUILTIN_FUNCS[inv_key], line, col))
                advance(consumed + 2)
                continue

            if lower in KEYWORDS:
                tokens.append(Token(KEYWORDS[lower], word, line, col))
            elif lower in MODE_COMMANDS:
                tokens.append(Token("MODE_CMD", MODE_COMMANDS[lower], line, col))
            elif lower in BUILTIN_FUNCS:
                tokens.append(Token("FUNC", BUILTIN_FUNCS[lower], line, col))
            elif lower in CONSTANTS:
                tokens.append(Token("CONST", CONSTANTS[lower], line, col))
            elif word.isalpha() and all(ch.upper() in ALLOWED_VARS for ch in word):
                for offset, ch in enumerate(word):
                    tokens.append(Token("VAR", ch.upper(), line, col + offset))
            else:
                raise SyntaxError(
                    f"第 {line} 行第 {col} 列出现不支持的标识符或变量: {word!r}（合法变量仅为 A, B, C, D, X, Y, M）"
                )
            advance(consumed)
            continue

        if ch in FRACTION_SLASHES:
            tokens.append(Token("SLASH", "/", line, col))
            advance(1)
            continue

        single_map = {
            "+": "PLUS",
            "-": "MINUS",
            "−": "MINUS",
            "*": "STAR",
            "×": "STAR",
            "/": "SLASH",
            "÷": "SLASH",
            "⁄": "SLASH",
            "／": "SLASH",
            "^": "CARET",
            "=": "EQ",
            "<": "LT",
            ">": "GT",
            "(": "LPAREN",
            ")": "RPAREN",
            ",": "COMMA",
        }

        if ch in single_map:
            tokens.append(Token(single_map[ch], ch, line, col))
            advance(1)
            continue

        raise SyntaxError(f"第 {line} 行第 {col} 列出现无法识别的字符: {ch!r}")

    tokens.append(Token("EOF", None, line, col))
    return tokens


# ==================== Parser ====================


class Parser:
    def __init__(
        self,
        tokens: List[Token],
        strict_real_calc: bool = STRICT_REAL_CALC,
    ) -> None:
        self.tokens = tokens
        self.pos = 0
        self.strict_real_calc = strict_real_calc
        self._if_depth = 0
        self._while_depth = 0
        self._for_depth = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def match(self, *kinds: str) -> bool:
        return self.current.kind in kinds

    def eat(self, kind: Optional[str] = None) -> Token:
        tok = self.current
        if kind is not None and tok.kind != kind:
            raise SyntaxError(
                f"第 {tok.line} 行第 {tok.col} 列期望 {kind}，实际得到 {tok.kind} ({tok.value!r})"
            )
        self.pos += 1
        return tok

    def skip_seps(self) -> None:
        while self.match("SEP"):
            self.eat("SEP")

    def _validate_after_disp(self, disp_tok: Token) -> None:
        if self.match("SEP") and self.current.value == ":":
            nxt = self.current
            raise SyntaxError(
                f"第 {nxt.line} 行第 {nxt.col} 列 '◢'（第 {disp_tok.line} 行）后不能直接跟 ':'，允许换行"
            )

    def _consume_optional_rparen(self) -> None:
        if self.match("RPAREN"):
            self.eat("RPAREN")
            return
        if self.current.kind in PAREN_AUTO_CLOSE_KINDS:
            return
        tok = self.current
        raise SyntaxError(
            f"第 {tok.line} 行第 {tok.col} 列期望 ')'，实际得到 {tok.kind} ({tok.value!r})"
        )

    def _parse_label_token(self) -> Token:
        if self.match("NUMBER", "VAR"):
            return self.eat()
        tok = self.current
        raise SyntaxError(
            f"第 {tok.line} 行第 {tok.col} 列期望标签名，实际得到 {tok.kind} ({tok.value!r})"
        )

    def _parse_assign_target(self) -> Dict[str, Any]:
        tok = self.current
        if self.match("VAR"):
            self.eat("VAR")
            return {
                "type": "VarRef",
                "name": tok.value,
                "line": tok.line,
                "col": tok.col,
            }
        raise SyntaxError(
            f"第 {tok.line} 行第 {tok.col} 列期望合法变量（A, B, C, D, X, Y, M），实际得到 {tok.kind} ({tok.value!r})"
        )

    def _ends_with_disp(self, stmt: Dict[str, Any]) -> bool:
        if stmt.get("type") == "DispStmt":
            return True
        if stmt.get("type") == "ArrowStmt":
            action = stmt.get("action")
            return isinstance(action, dict) and self._ends_with_disp(action)
        return False

    def parse_program(self) -> Dict[str, Any]:
        start = self.current
        body = self.parse_block(stop_kinds={"EOF"})
        if body and self._ends_with_disp(body[-1]):
            stmt = body[-1]
            raise SyntaxError(
                f"第 {stmt['line']} 行第 {stmt['col']} 列末尾的 '◢' 多余；程序末尾的返回值会自动显示"
            )
        return {
            "type": "Program",
            "line": start.line,
            "col": start.col,
            "body": body,
        }

    def parse_block(self, stop_kinds: set[str]) -> List[Dict[str, Any]]:
        stmts: List[Dict[str, Any]] = []
        previous_stmt_type: Optional[str] = None
        while True:
            had_separator = self.match("SEP")
            self.skip_seps()
            if self.current.kind in stop_kinds or self.match("EOF"):
                break
            stmt = self.parse_statement()
            if stmt is not None:
                if (
                    stmt.get("type") == "DispStmt"
                    and (
                        previous_stmt_type == "DispStmt"
                        and not had_separator
                    )
                ):
                    raise SyntaxError(
                        f"第 {stmt['line']} 行第 {stmt['col']} 列末尾的 '◢' 多余；表达式结果会自动显示"
                    )
                stmts.append(stmt)
                previous_stmt_type = stmt.get("type")
        return stmts

    def parse_statement(self) -> Optional[Dict[str, Any]]:
        tok = self.current

        if self.match("IF"):
            return self.parse_if()

        if self.match("FOR"):
            return self.parse_for()

        if self.match("WHILE"):
            return self.parse_while()

        if self.match("M_PLUS", "M_MINUS"):
            m_tok = self.eat()
            return {
                "type": "MemAccumStmt",
                "op": "M+" if m_tok.kind == "M_PLUS" else "M-",
                "value": {
                    "type": "ConstLit",
                    "name": "Ans",
                    "line": m_tok.line,
                    "col": m_tok.col,
                },
                "line": m_tok.line,
                "col": m_tok.col,
            }

        if self.match("MODE_CMD"):
            cmd_tok = self.eat("MODE_CMD")
            param: Optional[Dict[str, Any]] = None
            if self.match("NUMBER", "VAR", "LPAREN"):
                param = self.parse_primary()
            return {
                "type": "ModeStmt",
                "mode": cmd_tok.value,
                "param": param,
                "line": cmd_tok.line,
                "col": cmd_tok.col,
            }

        if self.match("LBL"):
            lbl_tok = self.eat("LBL")
            target_tok = self._parse_label_token()
            return {
                "type": "LabelStmt",
                "line": lbl_tok.line,
                "col": lbl_tok.col,
                "label": target_tok.value,
            }

        if self.match("GOTO"):
            goto_tok = self.eat("GOTO")
            target_tok = self._parse_label_token()
            return {
                "type": "GotoStmt",
                "line": goto_tok.line,
                "col": goto_tok.col,
                "target": target_tok.value,
            }

        if self.match("DISP"):
            disp_tok = self.eat("DISP")
            self._validate_after_disp(disp_tok)
            return {
                "type": "DispStmt",
                "line": disp_tok.line,
                "col": disp_tok.col,
                "expr": None,
            }

        if self.match("QUESTION"):
            q_tok = self.eat("QUESTION")
            if not self.match("ARROW"):
                raise SyntaxError(
                    f"第 {q_tok.line} 行第 {q_tok.col} 列 '?' 只能作为 '?->变量' 输入语句使用"
                )
            self.eat("ARROW")
            target_node = self._parse_assign_target()
            return {
                "type": "InputStmt",
                "line": q_tok.line,
                "col": q_tok.col,
                "target": target_node,
            }

        expr = self.parse_expr()

        if self.match("M_PLUS", "M_MINUS"):
            m_tok = self.eat()
            return {
                "type": "MemAccumStmt",
                "op": "M+" if m_tok.kind == "M_PLUS" else "M-",
                "value": expr,
                "line": m_tok.line,
                "col": m_tok.col,
            }

        if self.match("ARROW"):
            targets: List[Dict[str, Any]] = []
            first_arrow = self.current
            while self.match("ARROW"):
                self.eat("ARROW")
                targets.append(self._parse_assign_target())
            return {
                "type": "AssignStmt",
                "line": first_arrow.line,
                "col": first_arrow.col,
                "value": expr,
                "targets": targets,
            }

        if self.match("FAT_ARROW"):
            fat_tok = self.eat("FAT_ARROW")
            self.skip_seps()
            action = self.parse_statement()
            return {
                "type": "ArrowStmt",
                "line": fat_tok.line,
                "col": fat_tok.col,
                "cond": expr,
                "action": action,
            }

        if self.match("DISP"):
            disp_tok = self.eat("DISP")
            self._validate_after_disp(disp_tok)
            return {
                "type": "DispStmt",
                "line": disp_tok.line,
                "col": disp_tok.col,
                "expr": expr,
            }

        return {
            "type": "ExprStmt",
            "line": tok.line,
            "col": tok.col,
            "expr": expr,
        }

    def parse_if(self) -> Dict[str, Any]:
        if_tok = self.eat("IF")
        if self.strict_real_calc and self._if_depth > 0:
            raise RuntimeError(
                f"第 {if_tok.line} 行 [真实模式-严格] 禁止在 If 内部嵌套 If（建议改用 => 或 Lbl/Goto）"
            )
        self._if_depth += 1
        try:
            cond = self.parse_expr()

            self.skip_seps()
            if self.match("THEN"):
                self.eat("THEN")

            then_body = self.parse_block(
                stop_kinds={"ELSE", "IFEND", "NEXT", "WHILEEND", "EOF"}
            )

            else_body: List[Dict[str, Any]] = []
            if self.match("ELSE"):
                self.eat("ELSE")
                else_body = self.parse_block(
                    stop_kinds={"IFEND", "NEXT", "WHILEEND", "EOF"}
                )

            if self.match("IFEND"):
                self.eat("IFEND")
            else:
                cur = self.current
                raise SyntaxError(f"第 {cur.line} 行第 {cur.col} 列缺少 IfEnd")
        finally:
            self._if_depth -= 1

        return {
            "type": "IfStmt",
            "line": if_tok.line,
            "col": if_tok.col,
            "cond": cond,
            "then": then_body,
            "else": else_body,
        }

    def parse_for(self) -> Dict[str, Any]:
        for_tok = self.eat("FOR")
        if self.strict_real_calc and self._for_depth > 0:
            raise RuntimeError(
                f"第 {for_tok.line} 行 [真实模式-严格] 禁止在 For 内部嵌套 For"
            )
        self._for_depth += 1
        try:
            init_expr = self.parse_expr()

            if self.match("ARROW"):
                self.eat("ARROW")
            elif self.match("EQ"):
                self.eat("EQ")
            else:
                cur = self.current
                raise SyntaxError(
                    f"第 {cur.line} 行第 {cur.col} 列 For 语句期望 '->'，实际得到 {cur.kind}"
                )

            var_tok = self.eat("VAR")
            self.eat("TO")
            end_expr = self.parse_expr()

            step_expr: Optional[Dict[str, Any]] = None
            if self.match("STEP"):
                self.eat("STEP")
                step_expr = self.parse_expr()

            self.skip_seps()
            body = self.parse_block(stop_kinds={"NEXT", "IFEND", "ELSE", "WHILEEND", "EOF"})

            if self.match("NEXT"):
                self.eat("NEXT")
            else:
                cur = self.current
                raise SyntaxError(f"第 {cur.line} 行第 {cur.col} 列缺少 Next")
        finally:
            self._for_depth -= 1

        return {
            "type": "ForStmt",
            "line": for_tok.line,
            "col": for_tok.col,
            "init": init_expr,
            "var": {
                "type": "VarRef",
                "name": var_tok.value,
                "line": var_tok.line,
                "col": var_tok.col,
            },
            "end": end_expr,
            "step": step_expr,
            "body": body,
        }

    def parse_while(self) -> Dict[str, Any]:
        while_tok = self.eat("WHILE")
        if self.strict_real_calc and self._while_depth > 0:
            raise RuntimeError(
                f"第 {while_tok.line} 行 [真实模式-严格] 禁止在 While 内部嵌套 While"
            )
        self._while_depth += 1
        try:
            cond = self.parse_expr()

            self.skip_seps()
            body = self.parse_block(stop_kinds={"WHILEEND", "IFEND", "ELSE", "NEXT", "EOF"})

            if self.match("WHILEEND"):
                self.eat("WHILEEND")
            else:
                cur = self.current
                raise SyntaxError(f"第 {cur.line} 行第 {cur.col} 列缺少 WhileEnd")
        finally:
            self._while_depth -= 1

        return {
            "type": "WhileStmt",
            "line": while_tok.line,
            "col": while_tok.col,
            "cond": cond,
            "body": body,
        }

    def can_start_implicit_mul(self) -> bool:
        return self.match("NUMBER", "VAR", "CONST", "FUNC", "SQRT", "LPAREN")

    def parse_expr(self) -> Dict[str, Any]:
        return self.parse_or()

    def parse_or(self) -> Dict[str, Any]:
        node = self.parse_and()
        while self.match("OR"):
            op_tok = self.eat("OR")
            right = self.parse_and()
            node = {
                "type": "BinaryOp",
                "op": "Or",
                "line": op_tok.line,
                "col": op_tok.col,
                "left": node,
                "right": right,
            }
        return node

    def parse_and(self) -> Dict[str, Any]:
        node = self.parse_not()
        while self.match("AND"):
            op_tok = self.eat("AND")
            right = self.parse_not()
            node = {
                "type": "BinaryOp",
                "op": "And",
                "line": op_tok.line,
                "col": op_tok.col,
                "left": node,
                "right": right,
            }
        return node

    def parse_not(self) -> Dict[str, Any]:
        if self.match("NOT"):
            op_tok = self.eat("NOT")
            operand = self.parse_not()
            return {
                "type": "UnaryOp",
                "op": "Not",
                "line": op_tok.line,
                "col": op_tok.col,
                "operand": operand,
            }
        return self.parse_comparison()

    def parse_comparison(self) -> Dict[str, Any]:
        node = self.parse_additive()
        comp_map = {
            "EQ": "=",
            "NE": "!=",
            "LT": "<",
            "LE": "<=",
            "GT": ">",
            "GE": ">=",
        }
        while self.current.kind in comp_map:
            op_tok = self.eat()
            right = self.parse_additive()
            node = {
                "type": "BinaryOp",
                "op": comp_map[op_tok.kind],
                "line": op_tok.line,
                "col": op_tok.col,
                "left": node,
                "right": right,
            }
        return node

    def parse_additive(self) -> Dict[str, Any]:
        node = self.parse_combinatorics()
        while self.match("PLUS", "MINUS"):
            op_tok = self.eat()
            op_sym = "+" if op_tok.kind == "PLUS" else "-"
            right = self.parse_combinatorics()
            node = {
                "type": "BinaryOp",
                "op": op_sym,
                "line": op_tok.line,
                "col": op_tok.col,
                "left": node,
                "right": right,
            }
        return node

    def parse_combinatorics(self) -> Dict[str, Any]:
        node = self.parse_multiplicative()
        while self.match("NCR", "NPR"):
            op_tok = self.eat()
            right = self.parse_multiplicative()
            node = {
                "type": "BinaryOp",
                "op": op_tok.value,
                "line": op_tok.line,
                "col": op_tok.col,
                "left": node,
                "right": right,
            }
        return node

    def parse_multiplicative(self) -> Dict[str, Any]:
        node = self.parse_nth_root_or_power()
        while True:
            if self.match("STAR", "SLASH", "FRAC_OP", "EXP_OP"):
                op_tok = self.eat()
                right = self.parse_nth_root_or_power()

                if op_tok.kind == "FRAC_OP" and self.match("FRAC_OP"):
                    fraction_tok = self.eat("FRAC_OP")
                    denominator = self.parse_nth_root_or_power()
                    fractional_part = {
                        "type": "BinaryOp",
                        "op": "⌟",
                        "line": fraction_tok.line,
                        "col": fraction_tok.col,
                        "left": right,
                        "right": denominator,
                    }
                    if node.get("type") == "UnaryOp" and node.get("op") == "-":
                        mixed_value = {
                            "type": "BinaryOp",
                            "op": "+",
                            "line": op_tok.line,
                            "col": op_tok.col,
                            "left": node["operand"],
                            "right": fractional_part,
                        }
                        node = {
                            "type": "UnaryOp",
                            "op": "-",
                            "line": node["line"],
                            "col": node["col"],
                            "operand": mixed_value,
                        }
                    else:
                        node = {
                            "type": "BinaryOp",
                            "op": "+",
                            "line": op_tok.line,
                            "col": op_tok.col,
                            "left": node,
                            "right": fractional_part,
                        }
                    continue

                if op_tok.kind == "STAR":
                    op_sym = "*"
                elif op_tok.kind == "SLASH":
                    op_sym = "/"
                elif op_tok.kind == "FRAC_OP":
                    op_sym = "⌟"
                else:
                    op_sym = "Exp"

                node = {
                    "type": "BinaryOp",
                    "op": op_sym,
                    "line": op_tok.line,
                    "col": op_tok.col,
                    "left": node,
                    "right": right,
                }
            elif self.can_start_implicit_mul():
                right = self.parse_nth_root_or_power()
                node = {
                    "type": "BinaryOp",
                    "op": "implicit_*",
                    "line": right["line"],
                    "col": right["col"],
                    "left": node,
                    "right": right,
                }
            else:
                break
        return node

    def parse_nth_root_or_power(self) -> Dict[str, Any]:
        if self.match("CUBED") and self.peek().kind == "SQRT":
            cu_tok = self.eat("CUBED")
            sqrt_tok = self.eat("SQRT")
            operand = self.parse_unary()
            return {
                "type": "NthRootExpr",
                "line": sqrt_tok.line,
                "col": sqrt_tok.col,
                "index": {
                    "type": "NumberLit",
                    "value": "3",
                    "line": cu_tok.line,
                    "col": cu_tok.col,
                },
                "operand": operand,
            }

        if self.match("NUMBER", "VAR", "LPAREN") and self.peek().kind == "SQRT":
            index_node = self.parse_primary()
            sqrt_tok = self.eat("SQRT")
            operand = self.parse_unary()
            return {
                "type": "NthRootExpr",
                "line": sqrt_tok.line,
                "col": sqrt_tok.col,
                "index": index_node,
                "operand": operand,
            }

        return self.parse_power()

    def parse_power(self) -> Dict[str, Any]:
        node = self.parse_unary()
        while True:
            if self.match("CARET"):
                op_tok = self.eat("CARET")
                right = self.parse_power()
                node = {
                    "type": "BinaryOp",
                    "op": "^",
                    "line": op_tok.line,
                    "col": op_tok.col,
                    "left": node,
                    "right": right,
                }
                break
            if self.match("SQUARED"):
                sq_tok = self.eat("SQUARED")
                node = {
                    "type": "BinaryOp",
                    "op": "^",
                    "notation": "squared",
                    "line": sq_tok.line,
                    "col": sq_tok.col,
                    "left": node,
                    "right": {
                        "type": "NumberLit",
                        "value": "2",
                        "line": sq_tok.line,
                        "col": sq_tok.col,
                    },
                }
            elif self.match("CUBED"):
                cu_tok = self.eat("CUBED")
                node = {
                    "type": "BinaryOp",
                    "op": "^",
                    "notation": "cubed",
                    "line": cu_tok.line,
                    "col": cu_tok.col,
                    "left": node,
                    "right": {
                        "type": "NumberLit",
                        "value": "3",
                        "line": cu_tok.line,
                        "col": cu_tok.col,
                    },
                }
            elif self.match("INVERSE"):
                inverse_tok = self.eat("INVERSE")
                node = {
                    "type": "BinaryOp",
                    "op": "^",
                    "line": inverse_tok.line,
                    "col": inverse_tok.col,
                    "left": node,
                    "right": {
                        "type": "UnaryOp",
                        "op": "-",
                        "line": inverse_tok.line,
                        "col": inverse_tok.col,
                        "operand": {
                            "type": "NumberLit",
                            "value": "1",
                            "line": inverse_tok.line,
                            "col": inverse_tok.col,
                        },
                    },
                }
            else:
                break
        return node

    def parse_unary(self) -> Dict[str, Any]:
        if self.match("PLUS", "MINUS"):
            op_tok = self.eat()
            op_sym = "+" if op_tok.kind == "PLUS" else "-"
            operand = self.parse_unary()
            return {
                "type": "UnaryOp",
                "op": op_sym,
                "line": op_tok.line,
                "col": op_tok.col,
                "operand": operand,
            }

        if self.match("SQRT"):
            sqrt_tok = self.eat("SQRT")
            operand = self.parse_unary()
            return {
                "type": "SqrtExpr",
                "line": sqrt_tok.line,
                "col": sqrt_tok.col,
                "operand": operand,
            }

        if self.match("FUNC"):
            func_tok = self.eat("FUNC")
            args: List[Dict[str, Any]] = []
            if self.match("LPAREN"):
                self.eat("LPAREN")
                if not self.match("RPAREN") and self.current.kind not in PAREN_AUTO_CLOSE_KINDS:
                    args.append(self.parse_expr())
                    while self.match("COMMA"):
                        self.eat("COMMA")
                        args.append(self.parse_expr())
                self._consume_optional_rparen()
            elif func_tok.value not in {"ClrMemory", "ClrMemoryAlias"}:
                args.append(self.parse_unary())

            if func_tok.value == "sqrt":
                if len(args) != 1:
                    raise SyntaxError(
                        f"第 {func_tok.line} 行第 {func_tok.col} 列 sqrt 需要 1 个参数"
                    )
                return {
                    "type": "SqrtExpr",
                    "line": func_tok.line,
                    "col": func_tok.col,
                    "operand": args[0],
                }

            return {
                "type": "CallExpr",
                "func": func_tok.value,
                "args": args,
                "line": func_tok.line,
                "col": func_tok.col,
            }

        return self.parse_primary()

    def parse_primary(self) -> Dict[str, Any]:
        tok = self.current

        if self.match("NUMBER"):
            self.eat("NUMBER")
            return {
                "type": "NumberLit",
                "value": tok.value,
                "line": tok.line,
                "col": tok.col,
            }

        if self.match("CONST"):
            self.eat("CONST")
            return {
                "type": "ConstLit",
                "name": tok.value,
                "line": tok.line,
                "col": tok.col,
            }

        if self.match("VAR"):
            self.eat("VAR")
            return {
                "type": "VarRef",
                "name": tok.value,
                "line": tok.line,
                "col": tok.col,
            }

        if self.match("LPAREN"):
            self.eat("LPAREN")
            inner = self.parse_expr()
            self._consume_optional_rparen()
            return inner

        raise SyntaxError(
            f"第 {tok.line} 行第 {tok.col} 列出现意外的 Token: {tok.kind} ({tok.value!r})"
        )


def parse_fx50_to_ast(
    code: str,
    strict_real_calc: bool = STRICT_REAL_CALC,
) -> Dict[str, Any]:
    tokens = tokenize(code)
    parser = Parser(tokens, strict_real_calc=strict_real_calc)
    return parser.parse_program()


# ==================== Interpreter ====================


@dataclass(frozen=True)
class FractionValue:
    value: Fraction

    def __float__(self) -> float:
        return float(self.value)

    def __int__(self) -> int:
        return int(self.value)


class NonFractionDecimal(Decimal):
    def __new__(cls, value: Any) -> NonFractionDecimal:
        return super().__new__(cls, value)


class NonFractionFloat(float):
    def __new__(cls, value: Any) -> NonFractionFloat:
        return super().__new__(cls, value)


NumVal = Union[Decimal, float, FractionValue]
InputProvider = Callable[..., Union[Decimal, float, int, str, None]]

PI_DEC_15 = Decimal("3.14159265358979")
E_DEC_15 = Decimal("2.71828182845905")


def _dec_sig_figs(val: Decimal, sig_figs: int) -> Decimal:
    if not val.is_finite():
        raise RuntimeError("计算结果超出数值范围（溢出或未定义）")
    if val.is_zero():
        return Decimal("0")
    with localcontext() as ctx:
        ctx.prec = sig_figs
        ctx.rounding = ROUND_HALF_UP
        res = +val
    return Decimal("0") if res.is_zero() else res


def _format_decimal_clean(val: Decimal) -> str:
    if val.is_zero():
        return "0"
    norm = val.normalize()
    _, _, exp = norm.as_tuple()
    return format(norm, "f") if -15 <= exp <= 15 else format(norm, "E")


def _fraction_from_num(val: NumVal) -> Optional[Fraction]:
    if isinstance(val, FractionValue):
        return val.value
    if isinstance(val, (NonFractionDecimal, NonFractionFloat)):
        return None
    if isinstance(val, float):
        if not math.isfinite(val):
            return None
        val = Decimal(str(val))
    if not val.is_finite():
        return None
    parts = val.as_tuple()
    exponent = parts.exponent
    if not isinstance(exponent, int) or abs(exponent) > 15 or len(parts.digits) > 15:
        return None
    result = Fraction(val)
    if len(str(abs(result.numerator))) > 15 or len(str(result.denominator)) > 15:
        return None
    return result


def _supports_fraction_arithmetic(val: NumVal) -> bool:
    if isinstance(val, FractionValue):
        return True
    if isinstance(val, (NonFractionDecimal, NonFractionFloat)):
        return False
    if isinstance(val, Decimal):
        return val == val.to_integral_value()
    if isinstance(val, float):
        return val.is_integer()
    return False


def _fraction_display(value: Fraction) -> str:
    numerator = value.numerator
    denominator = value.denominator
    if denominator == 1:
        return str(numerator)

    sign = "-" if numerator < 0 else ""
    numerator = abs(numerator)
    if numerator > denominator:
        whole, remainder = divmod(numerator, denominator)
        return f"{sign}{whole}{FRAC_CHAR}{remainder}{FRAC_CHAR}{denominator}"
    return f"{sign}{numerator}{FRAC_CHAR}{denominator}"


def _expr_to_text(node: Dict[str, Any]) -> str:
    ntype = node.get("type")
    if ntype == "NumberLit":
        return str(node["value"])
    if ntype == "ConstLit":
        return str(node["name"])
    if ntype == "VarRef":
        return str(node["name"])
    if ntype == "UnaryOp":
        op = node["op"]
        inner = _expr_to_text(node["operand"])
        if op == "Not":
            return f"Not({inner})"
        return f"{op}{inner}"
    if ntype == "SqrtExpr":
        return f"√({_expr_to_text(node['operand'])})"
    if ntype == "NthRootExpr":
        return f"{_expr_to_text(node['index'])}√({_expr_to_text(node['operand'])})"
    if ntype == "CallExpr":
        args_str = ", ".join(_expr_to_text(a) for a in node.get("args", []))
        return f"{node['func']}({args_str})"
    if ntype == "BinaryOp":
        op = node["op"]
        l_str = _expr_to_text(node["left"])
        r_str = _expr_to_text(node["right"])
        if op == "implicit_*":
            return f"{l_str}·{r_str}"
        if op == "Exp":
            return f"{l_str}Exp{r_str}"
        if node.get("notation") == "squared":
            return f"({l_str})²"
        if node.get("notation") == "cubed":
            return f"({l_str})³"
        return f"({l_str} {op} {r_str})"
    return str(ntype)


def _to_nonneg_int(val: NumVal, name: str) -> int:
    if isinstance(val, FractionValue):
        if val.value.denominator != 1:
            raise RuntimeError(f"{name} 需要整数，实际得到 {val.value}")
        iv = val.value.numerator
    elif isinstance(val, Decimal):
        if val != val.to_integral_value():
            raise RuntimeError(f"{name} 需要整数，实际得到 {val}")
        iv = int(val)
    elif isinstance(val, (int, float)) and not isinstance(val, bool):
        if isinstance(val, float) and not val.is_integer():
            raise RuntimeError(f"{name} 需要整数，实际得到 {val!r}")
        iv = int(val)
    else:
        raise RuntimeError(f"{name} 需要数字，实际得到 {val!r}")

    if iv < 0:
        raise RuntimeError(f"{name} 不能为负数，实际得到 {iv}")
    return iv


class GotoSignal(Exception):
    def __init__(self, target: Any, source_line: Any = "?") -> None:
        super().__init__(f"Goto {target}")
        self.target = target
        self.source_line = source_line


class FX50Interpreter:
    def __init__(
        self,
        input_provider: Optional[InputProvider] = None,
        output_sink: Optional[Callable[[str], None]] = None,
        stdout_sink: Optional[Callable[[str], None]] = None,
        debug_sink: Optional[Callable[[str], None]] = None,
        debug: Optional[DebugMode] = None,
        friendly: bool = FRIENDLY_MODE,
        warnings: Optional[bool] = None,
        real_calc_sim: bool = REAL_CALC_SIM,
        strict_real_calc: Optional[bool] = None,
        debug_file: str = DEBUG_LOG_FILE,
    ) -> None:
        self.friendly: bool = friendly
        if warnings is None:
            self.warnings: bool = SHOW_WARNINGS if friendly else False
        else:
            self.warnings: bool = warnings
        if debug is None:
            self.debug: DebugMode = DEBUG if friendly else "OFF"
        else:
            self.debug: DebugMode = debug
        if strict_real_calc is None:
            self.strict_real_calc: bool = STRICT_REAL_CALC if friendly else True
        else:
            self.strict_real_calc: bool = strict_real_calc
        self.real_calc_sim: bool = real_calc_sim
        self.debug_file: str = debug_file
        self.vars: Dict[str, NumVal] = {ch: self._make_num("0") for ch in sorted(ALLOWED_VARS)}
        self.ans: NumVal = self._make_num("0")
        self.angle_mode: str = "DEG"
        # 开机默认 Norm 2
        self.display_mode: str = "NORM2"
        self.display_digits: Optional[int] = None
        self.steps: int = 0
        self._global_labels: Dict[Any, Tuple[List[Dict[str, Any]], int]] = {}
        self._input_provider: InputProvider = input_provider or self._default_input
        self._input_queue: Deque[str] = deque()
        self._stdout: Callable[[str], None] = stdout_sink or output_sink or stdout
        self._debugout: Callable[[str], None] = debug_sink or debugout
        self._debug_fp: Optional[Any] = None
        self._warned_keys: Set[str] = set()
        self._active_if: int = 0
        self._active_while: int = 0
        self._active_for: int = 0

    def _warn_once(self, key: str, message: str) -> None:
        if not self.warnings:
            return
        if key in self._warned_keys:
            return
        self._warned_keys.add(key)
        self._stdout(f"[Warning] {message}")

    def _open_debug_file_if_needed(self) -> None:
        if self.debug == "EXTRA" and self._debug_fp is None:
            self._debug_fp = open(self.debug_file, "w", encoding="utf-8")

    def _close_debug_file(self) -> None:
        if self._debug_fp is not None:
            self._debug_fp.close()
            self._debug_fp = None

    def _write_extra_file(self, line: str) -> None:
        if self.debug == "EXTRA":
            self._open_debug_file_if_needed()
            if self._debug_fp is not None:
                self._debug_fp.write(line + "\n")
                self._debug_fp.flush()

    def _emit_debug(self, msg: str) -> None:
        if self.debug == "OFF":
            return
        self._debugout(msg)
        self._write_extra_file(msg)

    def _make_num(
        self, raw: Union[Decimal, float, int, str, FractionValue]
    ) -> NumVal:
        if isinstance(raw, FractionValue):
            return raw
        non_fraction = isinstance(raw, (NonFractionDecimal, NonFractionFloat))
        if self.real_calc_sim:
            if isinstance(raw, Decimal):
                d = raw
            elif isinstance(raw, float):
                if not math.isfinite(raw):
                    raise RuntimeError("计算结果超出数值范围（溢出或未定义）")
                d = Decimal(f"{raw:.15g}")
            else:
                try:
                    d = Decimal(str(raw).strip())
                except InvalidOperation as exc:
                    raise RuntimeError(f"无效数字: {raw!r}") from exc
            result = _dec_sig_figs(d, 15)
            return NonFractionDecimal(result) if non_fraction else result
        else:
            if isinstance(raw, Decimal):
                result = float(raw)
            else:
                result = float(raw)
            return NonFractionFloat(result) if non_fraction else result

    def _set_ans(
        self, val: Union[Decimal, float, int, str, FractionValue]
    ) -> NumVal:
        num = self._make_num(val)
        self.ans = num
        return num

    def _non_fraction_num(self, val: Union[Decimal, float]) -> NumVal:
        return self._make_num(
            NonFractionDecimal(val) if isinstance(val, Decimal) else NonFractionFloat(val)
        )

    def _fraction_to_num(self, value: Fraction) -> NumVal:
        if self.real_calc_sim:
            with localcontext() as ctx:
                ctx.prec = 15
                ctx.rounding = ROUND_HALF_UP
                result = Decimal(value.numerator) / Decimal(value.denominator)
        else:
            result = value.numerator / value.denominator
        return self._non_fraction_num(result)

    def _fraction_result(self, value: Fraction) -> NumVal:
        if (
            value.numerator.bit_length() <= 50
            and value.denominator.bit_length() <= 50
            and len(str(abs(value.numerator))) <= 15
            and len(str(value.denominator)) <= 15
        ):
            return FractionValue(value)
        return self._fraction_to_num(value)

    def _numeric_value(self, val: NumVal) -> Union[Decimal, float]:
        if isinstance(val, FractionValue):
            return self._fraction_to_num(val.value)
        return val

    def _is_zero(self, val: NumVal) -> bool:
        if isinstance(val, FractionValue):
            return val.value.numerator == 0
        if isinstance(val, Decimal):
            return val.is_zero()
        return val == 0.0

    def _values_equal(self, a: NumVal, b: NumVal) -> bool:
        if isinstance(a, FractionValue) or isinstance(b, FractionValue):
            fa = _fraction_from_num(a)
            fb = _fraction_from_num(b)
            if fa is not None and fb is not None:
                return fa == fb
            return float(a) == float(b)
        if isinstance(a, Decimal) and isinstance(b, Decimal):
            return a.compare(b) == Decimal("0")
        return float(a) == float(b)

    def _compare_values(self, a: NumVal, b: NumVal) -> int:
        if isinstance(a, FractionValue) or isinstance(b, FractionValue):
            fa = _fraction_from_num(a)
            fb = _fraction_from_num(b)
            if fa is not None and fb is not None:
                return (fa > fb) - (fa < fb)
        a_num = self._numeric_value(a)
        b_num = self._numeric_value(b)
        return (a_num > b_num) - (a_num < b_num)

    def _next_input_token(self, prompt: str) -> str:
        operators = {
            "+",
            "-",
            "*",
            "×",
            "/",
            "÷",
            "⁄",
            "／",
            "^",
            "⌟",
            "=",
            "<",
            ">",
            "<=",
            ">=",
            "<>",
            "≠",
            "≤",
            "≥",
            ",",
            "and",
            "or",
            "not",
            "ncr",
            "npr",
            "exp",
            "√",
        }
        while not self._input_queue:
            line = input(prompt)  # 遇到 EOF 时直接抛出 EOFError
            parts = line.split()
            if parts:
                current = parts[0]
                for part in parts[1:]:
                    joins_expression = (
                        current.rstrip().endswith(("+", "-", "*", "/", "^", "⌟", "(", ",", "√"))
                        or part.lower() in operators
                        or part.startswith(")")
                        or current.lower() in BUILTIN_FUNCS
                    )
                    if joins_expression:
                        current += " " + part
                    else:
                        self._input_queue.append(current)
                        current = part
                self._input_queue.append(current)
        return self._input_queue.popleft()

    def _default_input(
        self, prompt: str, current_val: Optional[NumVal] = None
    ) -> Union[Decimal, float, int, str, None]:
        return self._next_input_token(prompt)

    def _parse_input_expression(self, source: str) -> NumVal:
        parser = Parser(
            tokenize(source),
            strict_real_calc=self.strict_real_calc,
        )
        expression = parser.parse_expr()
        if not parser.match("EOF"):
            token = parser.current
            raise SyntaxError(
                f"输入只能包含数值表达式；第 {token.line} 行第 {token.col} 列存在多余内容"
            )
        return self._make_num(self.eval_expr(expression, update_ans=False))

    def _fmt_raw_val(self, val: NumVal) -> str:
        if isinstance(val, FractionValue):
            return _fraction_display(val.value)
        if isinstance(val, Decimal):
            return _format_decimal_clean(val)
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return f"{val:.10g}"

    def _format_display(self, val: NumVal) -> str:
        if isinstance(val, FractionValue):
            if self.display_mode not in {"FIX", "SCI"}:
                return _fraction_display(val.value)
            val = self._fraction_to_num(val.value)
        if self.real_calc_sim:
            d = val if isinstance(val, Decimal) else self._make_num(val)
            if not d.is_finite():
                raise RuntimeError("显示结果超出范围")

            if self.display_mode == "FIX" and self.display_digits is not None:
                n = max(0, min(9, self.display_digits))
                q = Decimal("1") if n == 0 else Decimal("0." + "0" * (n - 1) + "1")
                rounded = d.quantize(q, rounding=ROUND_HALF_UP)
                if rounded.is_zero():
                    rounded = Decimal("0").quantize(q)
                return format(rounded, f".{n}f")

            if self.display_mode == "SCI" and self.display_digits is not None:
                sig = 10 if self.display_digits == 0 else max(1, min(10, self.display_digits))
                if d.is_zero():
                    return f"0.{'0' * (sig - 1)}×10^0" if sig > 1 else "0×10^0"
                d_sig = _dec_sig_figs(d, sig)
                exp10 = d_sig.adjusted()
                mantissa = d_sig.scaleb(-exp10)
                m_str = format(mantissa, f".{max(0, sig - 1)}f")
                return f"{m_str}×10^{exp10}"

            disp = _dec_sig_figs(d, 10)
            if disp.is_zero():
                return "0"
            exp10 = disp.adjusted()
            low_exp = -2 if self.display_mode == "NORM1" else -9
            if exp10 < low_exp or exp10 >= 10:
                mantissa = disp.scaleb(-exp10)
                m_text = _format_decimal_clean(mantissa)
                return f"{m_text}×10^{exp10}"
            return _format_decimal_clean(disp)

        fv = float(val)
        if not math.isfinite(fv):
            raise RuntimeError("显示结果超出范围")
        if self.display_mode == "FIX" and self.display_digits is not None:
            n = max(0, min(9, self.display_digits))
            return f"{round(fv, n):.{n}f}"
        return self._fmt_raw_val(fv)

    def _apply_rnd(self, val: NumVal) -> NumVal:
        non_fraction = isinstance(
            val, (FractionValue, NonFractionDecimal, NonFractionFloat)
        )
        val = self._numeric_value(val)
        if self.real_calc_sim:
            d = val if isinstance(val, Decimal) else self._make_num(val)
            if self.display_mode == "FIX" and self.display_digits is not None:
                n = max(0, min(9, self.display_digits))
                q = Decimal("1") if n == 0 else Decimal("0." + "0" * (n - 1) + "1")
                result = _dec_sig_figs(d.quantize(q, rounding=ROUND_HALF_UP), 15)
            elif self.display_mode == "SCI" and self.display_digits is not None:
                sig = 10 if self.display_digits == 0 else max(1, min(10, self.display_digits))
                result = _dec_sig_figs(d, sig)
            else:
                result = _dec_sig_figs(d, 10)
        else:
            result = round(float(val), 10)
        return self._non_fraction_num(result) if non_fraction else result

    def _snapshot(self) -> Dict[str, NumVal]:
        snap = dict(self.vars)
        snap["Ans"] = self.ans
        return snap

    def _format_all_snapshot(self, snap: Dict[str, NumVal]) -> str:
        parts = [f"Ans={self._fmt_raw_val(snap['Ans'])}"]
        for k in sorted(self.vars.keys()):
            parts.append(f"{k}={self._fmt_raw_val(snap[k])}")
        return "; ".join(parts)

    def _log_stmt_debug(
        self,
        before: Dict[str, NumVal],
        stmt: Dict[str, Any],
        touched_vars: Optional[Set[str]] = None,
        ans_touched: bool = False,
        extra_note: Optional[str] = None,
    ) -> None:
        if self.debug == "OFF":
            return

        touched = touched_vars or set()
        after = self._snapshot()
        prefix = f"[DEBUG:{self.debug} L{stmt.get('line', '?')} {stmt.get('type')}]"

        if self.debug == "ALL":
            note_suffix = f" ({extra_note})" if extra_note else ""
            self._emit_debug(f"{prefix}{note_suffix} {self._format_all_snapshot(after)}")
            return

        if self.debug == "EXTRA":
            note_suffix = f" ({extra_note})" if extra_note else ""
            all_line = f"[DEBUG:ALL L{stmt.get('line', '?')} {stmt.get('type')}]{note_suffix} {self._format_all_snapshot(after)}"
            extra_line = f"{prefix}{note_suffix} {self._format_all_snapshot(after)}"
            self._debugout(extra_line)
            self._write_extra_file(all_line)
            self._write_extra_file(extra_line)
            return

        items: List[str] = []
        if ans_touched or not self._values_equal(before["Ans"], after["Ans"]):
            items.append(f"Ans={self._fmt_raw_val(after['Ans'])}")

        for k in sorted(self.vars.keys()):
            if k in touched or not self._values_equal(before[k], after[k]):
                items.append(f"{k}={self._fmt_raw_val(after[k])}")

        if items or extra_note:
            msg_parts: List[str] = []
            if extra_note:
                msg_parts.append(f"[{extra_note}]")
            if items:
                msg_parts.append("; ".join(items))
            self._emit_debug(f"{prefix} " + " ".join(msg_parts))

    def _tick(self, node: Dict[str, Any]) -> None:
        self.steps += 1
        if self.steps > MAX_EXEC_STEPS:
            raise RuntimeError(
                f"第 {node.get('line', '?')} 行超出最大执行步数限制（可能存在死循环）"
            )

    def _to_radians(self, angle: NumVal) -> float:
        ang = float(angle)
        if self.angle_mode == "DEG":
            return math.radians(ang)
        if self.angle_mode == "RAD":
            return ang
        if self.angle_mode == "GRA":
            return ang * (math.pi / 200.0)
        return math.radians(ang)

    def _from_radians(self, rad: float) -> float:
        if self.angle_mode == "DEG":
            return math.degrees(rad)
        if self.angle_mode == "RAD":
            return rad
        if self.angle_mode == "GRA":
            return rad * (200.0 / math.pi)
        return math.degrees(rad)

    def _collect_global_labels(self, stmts: List[Dict[str, Any]]) -> None:
        for idx, st in enumerate(stmts):
            stype = st.get("type")
            if stype == "LabelStmt":
                self._global_labels[st["label"]] = (stmts, idx)
            elif stype == "IfStmt":
                self._collect_global_labels(st.get("then", []))
                self._collect_global_labels(st.get("else", []))
            elif stype in ("WhileStmt", "ForStmt"):
                self._collect_global_labels(st.get("body", []))
            elif stype == "ArrowStmt" and isinstance(st.get("action"), dict):
                self._collect_global_labels([st["action"]])

    def run(self, ast_node: Dict[str, Any]) -> NumVal:
        self.steps = 0
        self._global_labels.clear()
        if ast_node.get("type") != "Program":
            raise RuntimeError("根节点必须是 Program")
        body = ast_node.get("body", [])
        self._collect_global_labels(body)
        try:
            self._exec_block(body)
        except GotoSignal as sig:
            raise RuntimeError(
                f"第 {sig.source_line} 行跳转失败：找不到标签 Lbl {sig.target}"
            ) from sig
        finally:
            self._close_debug_file()
        if body and body[-1].get("type") not in {"DispStmt", "ModeStmt"}:
            self._stdout(self._format_display(self.ans))
        return self.ans

    def _exec_block(self, stmts: List[Dict[str, Any]], start_idx: int = 0) -> None:
        idx = start_idx
        n = len(stmts)
        while idx < n:
            stmt = stmts[idx]
            self._tick(stmt)
            try:
                self._exec_statement(stmt)
            except GotoSignal as sig:
                found = self._global_labels.get(sig.target)
                if found is None:
                    raise
                target_block, target_idx = found
                if target_block is stmts:
                    idx = target_idx
                    continue
                raise
            idx += 1

    def _dec_binary(self, op: str, left: NumVal, right: NumVal) -> NumVal:
        fraction_left = _fraction_from_num(left)
        fraction_right = _fraction_from_num(right)
        has_fraction_operand = isinstance(left, FractionValue) or isinstance(
            right, FractionValue
        )

        if op == "⌟" and fraction_left is not None and fraction_right is not None:
            if fraction_right == 0:
                raise RuntimeError("除数不能为 0")
            return self._fraction_result(fraction_left / fraction_right)

        if (
            op == "/"
            and has_fraction_operand
            and _supports_fraction_arithmetic(left)
            and _supports_fraction_arithmetic(right)
            and fraction_left is not None
            and fraction_right is not None
        ):
            if fraction_right == 0:
                raise RuntimeError("除数不能为 0")
            return self._fraction_result(fraction_left / fraction_right)

        if (
            op in {"+", "-", "*", "implicit_*", "Exp", "^"}
            and has_fraction_operand
            and _supports_fraction_arithmetic(left)
            and _supports_fraction_arithmetic(right)
            and fraction_left is not None
            and fraction_right is not None
        ):
            if op == "+":
                result = fraction_left + fraction_right
            elif op == "-":
                result = fraction_left - fraction_right
            elif op in {"*", "implicit_*"}:
                result = fraction_left * fraction_right
            elif op == "Exp" and fraction_right.denominator == 1:
                result = fraction_left * (10 ** fraction_right.numerator)
            elif op == "^" and fraction_right.denominator == 1:
                exponent = fraction_right.numerator
                result = (
                    fraction_left ** exponent if abs(exponent) <= 10000 else None
                )
            else:
                result = None
            if result is not None:
                return self._fraction_result(result)

        left = self._numeric_value(left)
        right = self._numeric_value(right)
        non_fraction_result = (
            isinstance(left, (NonFractionDecimal, NonFractionFloat))
            or isinstance(right, (NonFractionDecimal, NonFractionFloat))
            or op in {"/", "⌟"}
        )

        if self.real_calc_sim:
            a = left if isinstance(left, Decimal) else self._make_num(left)
            b = right if isinstance(right, Decimal) else self._make_num(right)
            with localcontext() as ctx:
                ctx.prec = 15
                ctx.rounding = ROUND_HALF_UP
                if op == "+":
                    res = a + b
                elif op == "-":
                    res = a - b
                elif op in ("*", "implicit_*"):
                    res = a * b
                elif op in ("/", "⌟"):
                    if b.is_zero():
                        raise RuntimeError("除数不能为 0")
                    res = a / b
                elif op == "Exp":
                    exp_int = int(b)
                    if b != Decimal(exp_int):
                        raise RuntimeError("Exp 指数必须为整数")
                    res = a * (Decimal(10) ** exp_int)
                elif op == "^":
                    if b == b.to_integral_value() and abs(int(b)) <= 10000:
                        res = a ** int(b)
                    else:
                        fv = math.pow(float(a), float(b))
                        return self._non_fraction_num(fv)
                else:
                    raise RuntimeError(f"未知十进制运算符: {op}")
            result = _dec_sig_figs(res, 15)
            return self._non_fraction_num(result) if non_fraction_result else result

        fa, fb = float(left), float(right)
        if op == "+":
            result = fa + fb
        elif op == "-":
            result = fa - fb
        elif op in ("*", "implicit_*"):
            result = fa * fb
        elif op in ("/", "⌟"):
            if fb == 0.0:
                raise RuntimeError("除数不能为 0")
            result = fa / fb
        elif op == "Exp":
            result = fa * math.pow(10.0, fb)
        elif op == "^":
            result = math.pow(fa, fb)
        else:
            raise RuntimeError(f"未知运算符: {op}")
        return self._non_fraction_num(result) if non_fraction_result else result

    def _exec_statement(self, stmt: Dict[str, Any]) -> None:
        stype = stmt.get("type")
        before = self._snapshot() if self.debug != "OFF" else {}
        touched: Set[str] = set()
        ans_touched = False
        extra_note: Optional[str] = None

        if stype == "ModeStmt":
            mode = stmt["mode"]
            param_node = stmt.get("param")
            param_val = int(self.eval_expr(param_node, update_ans=False)) if param_node is not None else None

            if mode in ("DEG", "RAD", "GRA"):
                self.angle_mode = mode
            elif mode == "FIX":
                self.display_mode = "FIX"
                self.display_digits = 0 if param_val is None else param_val
            elif mode == "SCI":
                self.display_mode = "SCI"
                self.display_digits = 0 if param_val is None else param_val
            elif mode == "NORM":
                self.display_mode = "NORM2" if param_val == 2 else "NORM1"
                self.display_digits = None
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "LabelStmt":
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "GotoStmt":
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            raise GotoSignal(stmt["target"], source_line=stmt.get("line", "?"))

        if stype == "InputStmt":
            target_name = stmt["target"]["name"]
            orig_val = self.vars[target_name]
            default_str = self._fmt_raw_val(orig_val)
            prompt = f"请输入 {target_name} [{default_str}]: " if self.friendly else ""

            try:
                provided = self._input_provider(prompt, orig_val)
            except TypeError:
                provided = self._input_provider(prompt)

            if provided is None or (isinstance(provided, str) and provided.strip() == ""):
                val = orig_val
            elif isinstance(provided, str):
                val = self._parse_input_expression(provided.strip())
            else:
                val = self._make_num(provided)

            self.vars[target_name] = val
            self._set_ans(val)
            touched.add(target_name)
            ans_touched = True
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "PauseInputStmt":
            prompt = "[PAUSE - 按回车继续]" if self.friendly else ""
            self._input_provider(prompt)
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "AssignStmt":
            val = self._make_num(self.eval_expr(stmt["value"], update_ans=False))
            for t in stmt["targets"]:
                t_name = t["name"]
                self.vars[t_name] = val
                touched.add(t_name)
            self._set_ans(val)
            ans_touched = True
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "MemAccumStmt":
            delta = self._make_num(self.eval_expr(stmt["value"], update_ans=False))
            if stmt["op"] == "M+":
                self.vars["M"] = self._dec_binary("+", self.vars["M"], delta)
            else:
                self.vars["M"] = self._dec_binary("-", self.vars["M"], delta)
            self._set_ans(self.vars["M"])
            touched.add("M")
            ans_touched = True
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "ArrowStmt":
            cond_val = self.eval_expr(stmt["cond"], update_ans=False)
            if not self._is_zero(cond_val):
                self._log_stmt_debug(before, stmt, touched, ans_touched, "条件成立->执行动作")
                self._exec_statement(stmt["action"])
            else:
                self._log_stmt_debug(before, stmt, touched, ans_touched, "条件不成立->跳过动作")
            return

        if stype == "DispStmt":
            expr_node = stmt.get("expr")
            if expr_node is not None:
                val = self._set_ans(self.eval_expr(expr_node, update_ans=False))
                ans_touched = True
                disp_str = self._format_display(val)
                if self.friendly:
                    if expr_node.get("type") == "VarRef":
                        label = expr_node["name"]
                    else:
                        label = _expr_to_text(expr_node)
                    self._stdout(f"[{label}] {disp_str} ◢")
                else:
                    self._stdout(f"[DISP]{disp_str}")
            else:
                disp_str = self._format_display(self.ans)
                if self.friendly:
                    self._stdout(f"[Ans] {disp_str} ◢")
                else:
                    self._stdout(f"[DISP]{disp_str}")
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "ExprStmt":
            self._set_ans(self.eval_expr(stmt["expr"], update_ans=False))
            ans_touched = True
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "IfStmt":
            if self._active_if > 0:
                if self.strict_real_calc:
                    raise RuntimeError(
                        f"第 {stmt.get('line', '?')} 行 [真实模式-严格] 禁止在 If 内部嵌套 If"
                    )
                self._warn_once(
                    "nested_if",
                    "普通模拟模式下使用了嵌套 If（仅提示一次）",
                )
            self._active_if += 1
            try:
                cond_val = self.eval_expr(stmt["cond"], update_ans=False)
                branch_taken = not self._is_zero(cond_val)
                extra_note = "分支: Then" if branch_taken else "分支: Else"
                if self.debug in ("NORMAL", "EXTRA"):
                    self._emit_debug(f"[DEBUG:{self.debug} L{stmt.get('line', '?')} IfStmt] {extra_note}")
                if branch_taken:
                    self._exec_block(stmt.get("then", []))
                else:
                    self._exec_block(stmt.get("else", []))
                if self.debug == "ALL":
                    self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            finally:
                self._active_if -= 1
            return

        if stype == "WhileStmt":
            if self._active_while > 0:
                if self.strict_real_calc:
                    raise RuntimeError(
                        f"第 {stmt.get('line', '?')} 行 [真实模式-严格] 禁止在 While 内部嵌套 While"
                    )
                self._warn_once(
                    "nested_while",
                    "普通模拟模式下使用了嵌套 While（仅提示一次）",
                )
            self._active_while += 1
            try:
                while not self._is_zero(self.eval_expr(stmt["cond"], update_ans=False)):
                    self._tick(stmt)
                    self._exec_block(stmt.get("body", []))
                if self.debug == "ALL":
                    self._log_stmt_debug(before, stmt, touched, ans_touched, "While 结束")
            finally:
                self._active_while -= 1
            return

        if stype == "ForStmt":
            if self._active_for > 0:
                if self.strict_real_calc:
                    raise RuntimeError(
                        f"第 {stmt.get('line', '?')} 行 [真实模式-严格] 禁止在 For 内部嵌套 For"
                    )
                self._warn_once(
                    "nested_for",
                    "普通模拟模式下使用了嵌套 For（仅提示一次）",
                )
            self._active_for += 1
            try:
                var_name = stmt["var"]["name"]
                cur = self._make_num(self.eval_expr(stmt["init"], update_ans=False))
                end = self._make_num(self.eval_expr(stmt["end"], update_ans=False))
                step = (
                    self._make_num(self.eval_expr(stmt["step"], update_ans=False))
                    if stmt.get("step") is not None
                    else self._make_num("1")
                )

                if self._is_zero(step):
                    raise RuntimeError(f"第 {stmt.get('line', '?')} 行 For 循环步长不能为 0")

                self.vars[var_name] = cur
                self._set_ans(cur)

                while (
                    self._compare_values(cur, end) <= 0
                    if self._compare_values(step, self._make_num("0")) > 0
                    else self._compare_values(cur, end) >= 0
                ):
                    self._tick(stmt)
                    self.vars[var_name] = cur
                    self._exec_block(stmt.get("body", []))
                    cur = self._dec_binary("+", cur, step)
                if self.debug == "ALL":
                    self._log_stmt_debug(before, stmt, touched, ans_touched, "For 结束")
            finally:
                self._active_for -= 1
            return

        raise RuntimeError(f"不支持的语句节点: {stype}")

    def eval_expr(self, node: Dict[str, Any], update_ans: bool = True) -> NumVal:
        self._tick(node)
        ntype = node.get("type")
        result: NumVal

        if ntype == "NumberLit":
            result = self._make_num(node["value"])

        elif ntype == "ConstLit":
            cname = node["name"]
            if cname == "Ans":
                result = self._make_num(self.ans)
            elif cname == "Ran#":
                rand_thousandths = random.randint(0, 999)
                result = self._make_num(Decimal(rand_thousandths) / Decimal(1000))
            elif cname == "π":
                result = self._non_fraction_num(
                    PI_DEC_15 if self.real_calc_sim else math.pi
                )
            elif cname == "e":
                result = self._non_fraction_num(
                    E_DEC_15 if self.real_calc_sim else math.e
                )
            else:
                raise RuntimeError(f"未知常量: {cname}")

        elif ntype == "VarRef":
            result = self._make_num(self.vars.get(node["name"], self._make_num("0")))

        elif ntype == "UnaryOp":
            op = node["op"]
            operand = self.eval_expr(node["operand"], update_ans=False)
            if op == "+":
                result = operand
            elif op == "-":
                if isinstance(operand, FractionValue):
                    result = self._fraction_result(-operand.value)
                elif isinstance(operand, (NonFractionDecimal, NonFractionFloat)):
                    result = self._non_fraction_num(-operand)
                else:
                    result = self._make_num(-operand)
            elif op == "Not":
                result = self._make_num("1" if self._is_zero(operand) else "0")
            else:
                raise RuntimeError(f"不支持的一元运算符: {op}")

        elif ntype == "SqrtExpr":
            val = self.eval_expr(node["operand"], update_ans=False)
            if self._compare_values(val, self._make_num("0")) < 0:
                raise RuntimeError("根号内不能为负数")
            rational_value = _fraction_from_num(val)
            if rational_value is not None:
                numerator_root = math.isqrt(rational_value.numerator)
                denominator_root = math.isqrt(rational_value.denominator)
                if (
                    numerator_root * numerator_root == rational_value.numerator
                    and denominator_root * denominator_root == rational_value.denominator
                ):
                    root = Fraction(numerator_root, denominator_root)
                    result = (
                        self._fraction_result(root)
                        if isinstance(val, FractionValue)
                        else self._make_num(
                            Decimal(root.numerator) / Decimal(root.denominator)
                        )
                    )
                else:
                    result = None
            else:
                result = None
            if result is None and self.real_calc_sim and isinstance(val, Decimal):
                with localcontext() as ctx:
                    ctx.prec = 15
                    ctx.rounding = ROUND_HALF_UP
                    result = self._non_fraction_num(_dec_sig_figs(val.sqrt(), 15))
            elif result is None:
                result = self._non_fraction_num(math.sqrt(float(val)))

        elif ntype == "NthRootExpr":
            idx_val = self.eval_expr(node["index"], update_ans=False)
            op_val = self.eval_expr(node["operand"], update_ans=False)
            if self._is_zero(idx_val):
                raise RuntimeError("根指数不能为 0")
            f_idx = float(idx_val)
            f_op = float(op_val)
            if f_op < 0:
                if not f_idx.is_integer() or int(f_idx) % 2 == 0:
                    raise RuntimeError("负数不能开偶次或非整数次方根")
                result = self._non_fraction_num(-((-f_op) ** (1.0 / f_idx)))
            else:
                result = self._non_fraction_num(f_op ** (1.0 / f_idx))

        elif ntype == "CallExpr":
            fname = node["func"]
            args = [self.eval_expr(a, update_ans=False) for a in node.get("args", [])]
            result = self._make_num(self._eval_func(fname, args, node.get("line", "?")))
            if fname in {
                "log",
                "ln",
                "sin",
                "cos",
                "tan",
                "sin⁻¹",
                "cos⁻¹",
                "tan⁻¹",
                "Pol",
                "Rec",
            }:
                result = self._non_fraction_num(self._numeric_value(result))

        elif ntype == "BinaryOp":
            op = node["op"]
            if op == "And":
                left_v = self.eval_expr(node["left"], update_ans=False)
                if self._is_zero(left_v):
                    result = self._make_num("0")
                else:
                    right_v = self.eval_expr(node["right"], update_ans=False)
                    result = self._make_num("1" if not self._is_zero(right_v) else "0")
            elif op == "Or":
                left_v = self.eval_expr(node["left"], update_ans=False)
                if not self._is_zero(left_v):
                    result = self._make_num("1")
                else:
                    right_v = self.eval_expr(node["right"], update_ans=False)
                    result = self._make_num("1" if not self._is_zero(right_v) else "0")
            else:
                left = self.eval_expr(node["left"], update_ans=False)
                right = self.eval_expr(node["right"], update_ans=False)

                if op in ("+", "-", "*", "implicit_*", "/", "⌟", "^", "Exp"):
                    result = self._dec_binary(op, left, right)
                elif op == "nCr":
                    n_int = _to_nonneg_int(left, "nCr 第一个参数 n")
                    r_int = _to_nonneg_int(right, "nCr 第二个参数 r")
                    if r_int > n_int:
                        raise RuntimeError(f"nCr 参数不合法: {n_int} < {r_int}")
                    result = self._make_num(math.comb(n_int, r_int))
                elif op == "nPr":
                    n_int = _to_nonneg_int(left, "nPr 第一个参数 n")
                    r_int = _to_nonneg_int(right, "nPr 第二个参数 r")
                    if r_int > n_int:
                        raise RuntimeError(f"nPr 参数不合法: {n_int} < {r_int}")
                    result = self._make_num(math.perm(n_int, r_int))
                elif op == "=":
                    result = self._make_num("1" if self._values_equal(left, right) else "0")
                elif op == "!=":
                    result = self._make_num("0" if self._values_equal(left, right) else "1")
                elif op == "<":
                    result = self._make_num("1" if self._compare_values(left, right) < 0 else "0")
                elif op == "<=":
                    result = self._make_num("1" if self._compare_values(left, right) <= 0 else "0")
                elif op == ">":
                    result = self._make_num("1" if self._compare_values(left, right) > 0 else "0")
                elif op == ">=":
                    result = self._make_num("1" if self._compare_values(left, right) >= 0 else "0")
                else:
                    raise RuntimeError(f"不支持的二元运算符: {op}")
        else:
            raise RuntimeError(f"不支持的表达式节点: {ntype}")

        if update_ans:
            self._set_ans(result)

        if self.debug == "EXTRA" and ntype not in ("NumberLit", "VarRef", "ConstLit"):
            expr_str = _expr_to_text(node)
            extra_line = f"[EXTRA L{node.get('line', '?')}] {expr_str} = {self._fmt_raw_val(result)}"
            self._debugout(extra_line)
            self._write_extra_file(extra_line)

        return result

    def _eval_func(self, fname: str, args: List[NumVal], line: Any) -> NumVal:
        if fname == "ClrMemoryAlias":
            if self.strict_real_calc:
                raise RuntimeError(
                    f"第 {line} 行 [真实模式-严格] 不允许使用 ClrMemory 别名"
                )
            fname = "ClrMemory"

        if fname == "ClrMemory":
            if args:
                raise RuntimeError(f"第 {line} 行 ClrMemory 不需要参数")
            for name in self.vars:
                self.vars[name] = self._make_num("0")
            return self._set_ans("0")

        if fname == "Abs" and len(args) == 1:
            if isinstance(args[0], FractionValue):
                return self._set_ans(self._fraction_result(abs(args[0].value)))
            if isinstance(args[0], (NonFractionDecimal, NonFractionFloat)):
                return self._set_ans(self._non_fraction_num(abs(args[0])))
        args = [self._numeric_value(arg) for arg in args]

        if fname == "Int":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 Int 需要 1 个参数")
            if self.strict_real_calc:
                raise RuntimeError(
                    f"第 {line} 行 [真实模式-严格] 禁止使用 Int() 函数"
                )
            self._warn_once(
                "func_int",
                "普通模拟模式下使用了非原版严格指令 Int()（仅提示一次）",
            )
            val = args[0]
            if isinstance(val, Decimal):
                return self._set_ans(val.to_integral_value(rounding=ROUND_DOWN))
            return self._set_ans(math.trunc(float(val)))

        if fname == "Rnd":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 Rnd 需要 1 个参数")
            return self._set_ans(self._apply_rnd(args[0]))

        if fname == "Abs":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 Abs 需要 1 个参数")
            return self._set_ans(abs(args[0]))

        if fname == "log":
            if len(args) == 1:
                if args[0] <= 0:
                    raise RuntimeError(f"第 {line} 行 log 参数必须大于 0")
                if self.real_calc_sim and isinstance(args[0], Decimal):
                    with localcontext() as ctx:
                        ctx.prec = 15
                        ctx.rounding = ROUND_HALF_UP
                        return self._set_ans(args[0].log10())
                return self._set_ans(math.log10(float(args[0])))
            if len(args) == 2:
                base, x = args[0], args[1]
                if base <= 0 or base == 1 or x <= 0:
                    raise RuntimeError(f"第 {line} 行 log(base, x) 要求 base>0、base!=1 且 x>0")
                if self.real_calc_sim and isinstance(base, Decimal) and isinstance(x, Decimal):
                    with localcontext() as ctx:
                        ctx.prec = 15
                        ctx.rounding = ROUND_HALF_UP
                        return self._set_ans(x.ln() / base.ln())
                return self._set_ans(math.log(float(x)) / math.log(float(base)))
            raise RuntimeError(f"第 {line} 行 log 需要 1 或 2 个参数")

        if fname == "ln":
            if len(args) != 1 or args[0] <= 0:
                raise RuntimeError(f"第 {line} 行 ln 参数必须大于 0")
            if self.real_calc_sim and isinstance(args[0], Decimal):
                with localcontext() as ctx:
                    ctx.prec = 15
                    ctx.rounding = ROUND_HALF_UP
                    return self._set_ans(args[0].ln())
            return self._set_ans(math.log(float(args[0])))

        if fname == "sin":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 sin 需要 1 个参数")
            return self._set_ans(math.sin(self._to_radians(args[0])))

        if fname == "cos":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 cos 需要 1 个参数")
            return self._set_ans(math.cos(self._to_radians(args[0])))

        if fname == "tan":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 tan 需要 1 个参数")
            return self._set_ans(math.tan(self._to_radians(args[0])))

        if fname == "sin⁻¹":
            if len(args) != 1 or not (-1 <= args[0] <= 1):
                raise RuntimeError(f"第 {line} 行 sin⁻¹ 参数需在 [-1, 1] 之间")
            return self._set_ans(self._from_radians(math.asin(float(args[0]))))

        if fname == "cos⁻¹":
            if len(args) != 1 or not (-1 <= args[0] <= 1):
                raise RuntimeError(f"第 {line} 行 cos⁻¹ 参数需在 [-1, 1] 之间")
            return self._set_ans(self._from_radians(math.acos(float(args[0]))))

        if fname == "tan⁻¹":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 tan⁻¹ 需要 1 个参数")
            return self._set_ans(self._from_radians(math.atan(float(args[0]))))

        if fname == "Pol":
            if len(args) != 2:
                raise RuntimeError(f"第 {line} 行 Pol 需要 2 个参数 (X, Y)")
            x, y = float(args[0]), float(args[1])
            r = self._non_fraction_num(math.hypot(x, y))
            theta = self._non_fraction_num(self._from_radians(math.atan2(y, x)))
            self.vars["X"] = r
            self.vars["Y"] = theta
            return self._set_ans(r)

        if fname == "Rec":
            if len(args) != 2:
                raise RuntimeError(f"第 {line} 行 Rec 需要 2 个参数 (r, θ)")
            r, theta = float(args[0]), float(args[1])
            rad = self._to_radians(theta)
            x = self._non_fraction_num(r * math.cos(rad))
            y = self._non_fraction_num(r * math.sin(rad))
            self.vars["X"] = x
            self.vars["Y"] = y
            return self._set_ans(x)

        raise RuntimeError(f"第 {line} 行未知内置函数: {fname}")


# ==================== REPL ====================


HELP_TEXT = """CASIO FX-50 / BASIC 交互解释器帮助:
- 赋值与变量: 0->A（返回设置的值；合法变量仅 A, B, C, D, X, Y, M）
- 比较运算: A=1、A=0 等返回 1（真）或 0（假），无 True/False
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

            interp.run(ast_obj)
        except Exception as exc:
            stdout(f"错误: {exc}")


# ==================== CLI & Entrypoints ====================


VALID_DEBUG_MODES = {"OFF", "NORMAL", "ALL", "EXTRA"}
OFF_TOKENS = {"off", "--no-friendly", "no-friendly", "--off"}
COMPILED_FORMAT = "casio-basic-bytecode"
COMPILED_VERSION = 2
LEGACY_COMPILED_VERSION = 1
COMPILED_SUFFIX = ".fxbc"
COMPILED_MAGIC = b"FXBC\x00"
COMPILE_FORMATS = {"marshal", "json"}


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

        # 严格模式开关（未显式指定时保持 None，交由解释器按 friendly 决定：默认 True）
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

        # 警告输出开关（未显式指定时保持 None，交由解释器按 friendly 决定：默认 False）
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


def compile_source_file(
    source: str,
    output_path: Path,
    strict_real_calc: Optional[bool] = None,
    output_format: str = "marshal",
) -> None:
    ast_obj = parse_fx50_to_ast(source.strip(), strict_real_calc=strict_real_calc)
    if output_format not in COMPILE_FORMATS:
        raise ValueError(f"不支持的编译格式: {output_format!r}")

    version = COMPILED_VERSION if output_format == "marshal" else LEGACY_COMPILED_VERSION
    compiled = {"format": COMPILED_FORMAT, "version": version, "ast": ast_obj}
    if output_format == "json":
        output_path.write_text(
            json.dumps(compiled, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
    else:
        output_path.write_bytes(
            COMPILED_MAGIC
            + bytes((marshal.version,))
            + marshal.dumps(compiled, marshal.version)
        )


def load_program_file(
    file_path: Path,
    strict_real_calc: Optional[bool] = None,
) -> Dict[str, Any]:
    raw_content = file_path.read_bytes()
    if raw_content.startswith(COMPILED_MAGIC):
        if len(raw_content) <= len(COMPILED_MAGIC):
            raise RuntimeError("编译文件格式无效")
        stored_marshal_version = raw_content[len(COMPILED_MAGIC)]
        if stored_marshal_version != marshal.version:
            raise RuntimeError(
                f"marshal 格式版本不兼容: 文件 {stored_marshal_version}，当前 {marshal.version}"
            )
        try:
            compiled = marshal.loads(
                raw_content[len(COMPILED_MAGIC) + 1 :]
            )
        except (EOFError, ValueError, TypeError) as exc:
            raise RuntimeError("编译文件格式无效") from exc
        expected_version = COMPILED_VERSION
    else:
        try:
            content = raw_content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            if file_path.suffix.lower() == COMPILED_SUFFIX:
                raise RuntimeError("编译文件格式无效") from exc
            raise
        try:
            compiled = json.loads(content)
        except json.JSONDecodeError as exc:
            if file_path.suffix.lower() == COMPILED_SUFFIX:
                raise RuntimeError("编译文件格式无效") from exc
            return parse_fx50_to_ast(content.strip(), strict_real_calc=strict_real_calc)
        if not isinstance(compiled, dict) or compiled.get("format") != COMPILED_FORMAT:
            if file_path.suffix.lower() == COMPILED_SUFFIX:
                raise RuntimeError("编译文件格式无效")
            return parse_fx50_to_ast(content.strip(), strict_real_calc=strict_real_calc)
        expected_version = LEGACY_COMPILED_VERSION

    if not isinstance(compiled, dict) or compiled.get("format") != COMPILED_FORMAT:
        raise RuntimeError("编译文件内容无效")
    if compiled.get("version") != expected_version:
        raise RuntimeError(f"不支持的编译文件版本: {compiled.get('version')!r}")
    ast_obj = compiled.get("ast")
    if (
        not isinstance(ast_obj, dict)
        or ast_obj.get("type") != "Program"
        or not isinstance(ast_obj.get("body"), list)
    ):
        raise RuntimeError("编译文件内容无效")
    return ast_obj


def _compile_cli(
    argv: List[str],
) -> Tuple[bool, str, Path, str]:
    file_path: Optional[Path] = None
    output_path: Optional[Path] = None
    output_format = "marshal"
    filtered_args: List[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        low = arg.lower()
        if low == "--file":
            if i + 1 >= len(argv):
                raise SystemExit("compile 的 --file 需要文件路径")
            file_path = Path(argv[i + 1])
            i += 2
        elif low in {"--out", "-o"}:
            if i + 1 >= len(argv):
                raise SystemExit("compile 的 --out 需要输出路径")
            output_path = Path(argv[i + 1])
            i += 2
        elif low.startswith("--out="):
            output_path = Path(arg.split("=", 1)[1])
            i += 1
        elif low == "--format":
            if i + 1 >= len(argv):
                raise SystemExit("compile 的 --format 需要 marshal 或 json")
            output_format = argv[i + 1].lower()
            i += 2
        elif low.startswith("--format="):
            output_format = arg.split("=", 1)[1].lower()
            i += 1
        else:
            filtered_args.append(arg)
            i += 1

    friendly, _, strict, _, source_parts = parse_cli_options(filtered_args)
    if output_path is None and file_path is not None and source_parts:
        output_path = Path(source_parts.pop())
    elif (
        output_path is None
        and file_path is None
        and source_parts
        and Path(source_parts[-1]).suffix.lower() == COMPILED_SUFFIX
    ):
        output_path = Path(source_parts.pop())
    if file_path is not None:
        source = file_path.read_text(encoding="utf-8-sig")
        if output_path is None:
            output_path = file_path.with_suffix(COMPILED_SUFFIX)
    else:
        if not source_parts:
            raise SystemExit(
                "用法: python fx50_interpreter.py compile [选项] <源码> [--out 输出路径]"
            )
        source = " ".join(source_parts)
        if output_path is None:
            output_path = Path(f"compiled{COMPILED_SUFFIX}")
    strict_real_calc = (
        (STRICT_REAL_CALC if friendly else True) if strict is None else strict
    )
    if output_format not in COMPILE_FORMATS:
        raise SystemExit("compile 的 --format 仅支持 marshal 或 json")
    return strict_real_calc, source, output_path, output_format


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
    ast_obj = parse_fx50_to_ast(script.strip(), strict_real_calc=effective_strict)
    run_program(
        ast_obj,
        real_calc_sim=real_calc_sim,
        friendly=friendly,
        warnings=warnings,
        debug=debug,
        strict_real_calc=effective_strict,
    )


def run_program(
    ast_obj: Dict[str, Any],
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


def run_file_entry(raw_args: Optional[List[str]] = None) -> None:
    args = sys.argv[1:] if raw_args is None else raw_args
    friendly, dbg_override, strict_override, warn_override, rest = parse_cli_options(args)
    if not rest:
        raise SystemExit("用法: python3 fx50_interpreter.py --file <源码或编译文件> [参数...]")

    code_path = Path(rest[0])

    effective_friendly = (
        friendly if any(a.lower() in {"on", "--friendly", "friendly"} for a in args) else False
    )

    effective_strict = True if strict_override is None else strict_override
    program = load_program_file(code_path, strict_real_calc=effective_strict)
    run_program(
        program,
        real_calc_sim=REAL_CALC_SIM,
        friendly=effective_friendly,
        warnings=warn_override,
        debug=dbg_override,
        strict_real_calc=strict_override,
    )


if __name__ == "__main__":
    preset_script = """Lbl 0:If M=0:Then 1E3→M:IfEnd:Goto 6:Lbl 6:X×(1+.1×(X>0))→X:M◢:?→Y:?→D:(M>1E5)×(D<1E4)=>Goto 6:Y=1=>Goto 1:Y=2=>Goto 2:Y=3=>Goto 3:Y=4=>Goto 4:Lbl 1:Int(Ran#×10+1)→A:Int(Ran#×10+1)+A→A:A◢:?→C:While C=1:Int(Ran#×10+1)+A→A:A◢:A>21=>Goto 7:?→C:WhileEnd:Int(Ran#×10+1)→B:Int(Ran#×10+1)+B→B:While B<17:Int(Ran#×10+1)+B→B:WhileEnd:A◢:B◢:A>B=>Goto 8:Goto 7:Lbl 2:Int(Ran#×10+1)→A:Int(Ran#×10+1)→B:Int(Ran#×10+1)→C:A◢:B◢:C◢:A=B=>Goto 8:A=C=>Goto 8:B=C=>Goto 8:Goto 7:Lbl 3:?→C:Int(Ran#×10+1)→A:A◢:C=A=>Goto 8:Goto 7:Lbl 4:Int(Ran#×10+1)→A:Int(Ran#×10+1)→B:Int(Ran#×10+1)→C:Int(Ran#×10+1)→Y:A◢:B◢:C◢:Y◢:(A=B)+(A=C)+(A=Y)+(B=C)+(B=Y)+(C=Y)→A:4→Y:A=0=>Goto 7:Goto 8"""

    extra_args = sys.argv[1:]
    if not extra_args:
        run_repl(
            initial_debug="OFF",
            friendly=False,
            warnings=False,
            real_calc_sim=REAL_CALC_SIM,
            strict_real_calc=True,
            debug_file=DEBUG_LOG_FILE,
        )
    elif extra_args[0].lower() == "compile":
        strict_real_calc, source, output_path, output_format = _compile_cli(
            extra_args[1:]
        )
        compile_source_file(
            source,
            output_path,
            strict_real_calc=strict_real_calc,
            output_format=output_format,
        )
    elif any(arg.lower() == "--file" for arg in extra_args):
        file_args: List[str] = []
        i = 0
        while i < len(extra_args):
            if extra_args[i].lower() == "--file":
                if i + 1 >= len(extra_args):
                    raise SystemExit("--file 需要文件路径")
                file_args.append(extra_args[i + 1])
                i += 2
            else:
                file_args.append(extra_args[i])
                i += 1
        run_file_entry(file_args)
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