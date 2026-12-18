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

import re
from dataclasses import dataclass
from typing import Any, List

from config import (
    ALLOWED_VARS,
    BUILTIN_FUNCS,
    CONSTANTS,
    DISP_CHAR,
    FRAC_CHAR,
    FRAC_CHARS,
    FRACTION_SLASHES,
    KEYWORDS,
    MODE_COMMANDS,
    MULTI_CHAR_OPS,
)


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