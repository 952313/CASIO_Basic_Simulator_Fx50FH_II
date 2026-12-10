from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from typing import Any, Callable, Dict, List, Literal, Optional, Set, Tuple, Union

DebugMode = Literal["OFF", "NORMAL", "ALL", "EXTRA"]
NumVal = Union[Decimal, float]
InputProvider = Callable[..., Union[Decimal, float, int, str, None]]

# ==========================================
# 全局配置开关
# ==========================================
DEBUG: DebugMode = "NORMAL"  # "OFF" | "NORMAL" | "ALL" | "EXTRA"
REAL_CALC_SIM: bool = True  # 真实计算器模拟：十进制 15 位有效数字内部计算，常规显示最多 10 位有效数字
MAX_EXEC_STEPS: int = 100_000

# 计算器合法变量白名单（仅 A, B, C, D, X, Y, M）
ALLOWED_VARS: Set[str] = {"A", "B", "C", "D", "X", "Y", "M"}


# ==========================================
# 1. Token 定义与词法分析器 (Lexer)
# ==========================================

@dataclass
class Token:
    kind: str
    value: Any
    line: int
    col: int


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
FRACTION_SLASHES = {"⁄", "／"}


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

        if ch == FRAC_CHAR:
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

        if ch == "π":
            tokens.append(Token("CONST", "π", line, col))
            advance(1)
            continue

        lower_rest = source[i:].lower()
        matched_multi = False
        for sym, kind in MULTI_CHAR_OPS:
            if lower_rest.startswith(sym):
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
            elif len(word) == 1 and word.upper() in ALLOWED_VARS:
                tokens.append(Token("VAR", word.upper(), line, col))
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
            "*": "STAR",
            "/": "SLASH",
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


# ==========================================
# 2. 递归下降解析器 (输出 dict / list AST)
# ==========================================

class Parser:
    def __init__(self, tokens: List[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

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

    def parse_program(self) -> Dict[str, Any]:
        start = self.current
        body = self.parse_block(stop_kinds={"EOF"})
        return {
            "type": "Program",
            "line": start.line,
            "col": start.col,
            "body": body,
        }

    def parse_block(self, stop_kinds: set[str]) -> List[Dict[str, Any]]:
        stmts: List[Dict[str, Any]] = []
        while True:
            self.skip_seps()
            if self.current.kind in stop_kinds or self.match("EOF"):
                break
            stmt = self.parse_statement()
            if stmt is not None:
                stmts.append(stmt)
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
            if cmd_tok.value != "CLS" and self.match("NUMBER", "VAR", "LPAREN"):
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
            return {
                "type": "DispStmt",
                "line": disp_tok.line,
                "col": disp_tok.col,
                "expr": None,
            }

        if self.match("QUESTION"):
            q_tok = self.eat("QUESTION")
            if self.match("ARROW"):
                self.eat("ARROW")
                target_node = self._parse_assign_target()
                return {
                    "type": "InputStmt",
                    "line": q_tok.line,
                    "col": q_tok.col,
                    "target": target_node,
                }
            return {
                "type": "PauseInputStmt",
                "line": q_tok.line,
                "col": q_tok.col,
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
        cond = self.parse_expr()

        self.skip_seps()
        body = self.parse_block(stop_kinds={"WHILEEND", "IFEND", "ELSE", "NEXT", "EOF"})

        if self.match("WHILEEND"):
            self.eat("WHILEEND")
        else:
            cur = self.current
            raise SyntaxError(f"第 {cur.line} 行第 {cur.col} 列缺少 WhileEnd")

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
                if op_tok.kind == "STAR":
                    op_sym = "*"
                elif op_tok.kind == "SLASH":
                    op_sym = "/"
                elif op_tok.kind == "FRAC_OP":
                    op_sym = "⌟"
                else:
                    op_sym = "Exp"

                right = self.parse_nth_root_or_power()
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
                if not self.match("RPAREN"):
                    args.append(self.parse_expr())
                    while self.match("COMMA"):
                        self.eat("COMMA")
                        args.append(self.parse_expr())
                self.eat("RPAREN")
            else:
                args.append(self.parse_unary())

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
            self.eat("RPAREN")
            return inner

        raise SyntaxError(
            f"第 {tok.line} 行第 {tok.col} 列出现意外的 Token: {tok.kind} ({tok.value!r})"
        )


def parse_fx50_to_ast(code: str) -> Dict[str, Any]:
    tokens = tokenize(code)
    parser = Parser(tokens)
    return parser.parse_program()


# ==========================================
# 3. 十进制 15 位有效数字 & 显示格式化辅助函数
# ==========================================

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
    if isinstance(val, Decimal):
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


# ==========================================
# 4. 安全 AST 解释器（十进制 15 位核心 + math / random）
# ==========================================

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
        debug: DebugMode = DEBUG,
        real_calc_sim: bool = REAL_CALC_SIM,
    ) -> None:
        self.debug: DebugMode = debug
        self.real_calc_sim: bool = real_calc_sim
        self.vars: Dict[str, NumVal] = {ch: self._make_num("0") for ch in sorted(ALLOWED_VARS)}
        self.ans: NumVal = self._make_num("0")
        self.angle_mode: str = "DEG"
        self.display_mode: str = "NORM1"
        self.display_digits: Optional[int] = None
        self.steps: int = 0
        self._global_labels: Dict[Any, Tuple[List[Dict[str, Any]], int]] = {}
        self._input_provider: InputProvider = input_provider or self._default_input
        self._output_sink = output_sink or print

    def _make_num(self, raw: Union[Decimal, float, int, str]) -> NumVal:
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
            return _dec_sig_figs(d, 15)
        else:
            if isinstance(raw, Decimal):
                return float(raw)
            return float(raw)

    def _set_ans(self, val: Union[Decimal, float, int, str]) -> NumVal:
        num = self._make_num(val)
        self.ans = num
        return num

    def _is_zero(self, val: NumVal) -> bool:
        if isinstance(val, Decimal):
            return val.is_zero()
        return val == 0.0

    def _values_equal(self, a: NumVal, b: NumVal) -> bool:
        if isinstance(a, Decimal) and isinstance(b, Decimal):
            return a.compare(b) == Decimal("0")
        return float(a) == float(b)

    def _default_input(
        self, prompt: str, current_val: Optional[NumVal] = None
    ) -> Union[Decimal, float, int, str, None]:
        raw = input(prompt)
        if raw.strip() == "":
            return None
        stripped = raw.strip()
        try:
            if self.real_calc_sim:
                return Decimal(stripped)
            return float(stripped)
        except (InvalidOperation, ValueError) as exc:
            raise RuntimeError(f"输入不是有效数字: {stripped!r}") from exc

    def _fmt_raw_val(self, val: NumVal) -> str:
        if isinstance(val, Decimal):
            return _format_decimal_clean(val)
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return f"{val:.10g}"

    def _format_display(self, val: NumVal) -> str:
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
        if self.real_calc_sim:
            d = val if isinstance(val, Decimal) else self._make_num(val)
            if self.display_mode == "FIX" and self.display_digits is not None:
                n = max(0, min(9, self.display_digits))
                q = Decimal("1") if n == 0 else Decimal("0." + "0" * (n - 1) + "1")
                return _dec_sig_figs(d.quantize(q, rounding=ROUND_HALF_UP), 15)
            if self.display_mode == "SCI" and self.display_digits is not None:
                sig = 10 if self.display_digits == 0 else max(1, min(10, self.display_digits))
                return _dec_sig_figs(d, sig)
            return _dec_sig_figs(d, 10)
        return round(float(val), 10)

    def _snapshot(self) -> Dict[str, NumVal]:
        snap = dict(self.vars)
        snap["Ans"] = self.ans
        return snap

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
            parts = [f"Ans={self._fmt_raw_val(after['Ans'])}"]
            for k in sorted(self.vars.keys()):
                parts.append(f"{k}={self._fmt_raw_val(after[k])}")
            note_suffix = f" ({extra_note})" if extra_note else ""
            self._output_sink(f"{prefix}{note_suffix} " + "; ".join(parts))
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
            self._output_sink(f"{prefix} " + " ".join(msg_parts))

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
                        return self._make_num(fv)
                else:
                    raise RuntimeError(f"未知十进制运算符: {op}")
            return _dec_sig_figs(res, 15)

        fa, fb = float(left), float(right)
        if op == "+":
            return fa + fb
        if op == "-":
            return fa - fb
        if op in ("*", "implicit_*"):
            return fa * fb
        if op in ("/", "⌟"):
            if fb == 0.0:
                raise RuntimeError("除数不能为 0")
            return fa / fb
        if op == "Exp":
            return fa * math.pow(10.0, fb)
        if op == "^":
            return math.pow(fa, fb)
        raise RuntimeError(f"未知运算符: {op}")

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
            elif mode == "CLS":
                self._output_sink("[CLS]")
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
            prompt = f"请输入 {target_name}[{self._fmt_raw_val(orig_val)}]: "

            try:
                provided = self._input_provider(prompt, orig_val)
            except TypeError:
                provided = self._input_provider(prompt)

            if provided is None or (isinstance(provided, str) and provided.strip() == ""):
                val = orig_val
            else:
                val = self._make_num(provided)

            self.vars[target_name] = val
            self._set_ans(val)
            touched.add(target_name)
            ans_touched = True
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "PauseInputStmt":
            self._input_provider("[PAUSE - 按回车继续]")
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
                self._output_sink(f"{self._format_display(val)} ◢")
            else:
                self._output_sink(f"{self._format_display(self.ans)} ◢")
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "ExprStmt":
            val = self._set_ans(self.eval_expr(stmt["expr"], update_ans=False))
            ans_touched = True
            self._output_sink(self._format_display(val))
            self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "IfStmt":
            cond_val = self.eval_expr(stmt["cond"], update_ans=False)
            branch_taken = not self._is_zero(cond_val)
            extra_note = "分支: Then" if branch_taken else "分支: Else"
            if self.debug in ("NORMAL", "EXTRA"):
                self._output_sink(
                    f"[DEBUG:{self.debug} L{stmt.get('line', '?')} IfStmt] {extra_note}"
                )
            if branch_taken:
                self._exec_block(stmt.get("then", []))
            else:
                self._exec_block(stmt.get("else", []))
            if self.debug == "ALL":
                self._log_stmt_debug(before, stmt, touched, ans_touched, extra_note)
            return

        if stype == "WhileStmt":
            while not self._is_zero(self.eval_expr(stmt["cond"], update_ans=False)):
                self._tick(stmt)
                self._exec_block(stmt.get("body", []))
            if self.debug == "ALL":
                self._log_stmt_debug(before, stmt, touched, ans_touched, "While 结束")
            return

        if stype == "ForStmt":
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

            while (cur <= end) if (step > 0) else (cur >= end):
                self._tick(stmt)
                self.vars[var_name] = cur
                self._exec_block(stmt.get("body", []))
                cur = self._dec_binary("+", cur, step)
            if self.debug == "ALL":
                self._log_stmt_debug(before, stmt, touched, ans_touched, "For 结束")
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
                result = PI_DEC_15 if self.real_calc_sim else math.pi
            elif cname == "e":
                result = E_DEC_15 if self.real_calc_sim else math.e
            else:
                raise RuntimeError(f"未知常量: {cname}")

        elif ntype == "VarRef":
            result = self._make_num(self.vars.get(node["name"], self._make_num("0")))

        elif ntype == "UnaryOp":
            op = node["op"]
            operand = self.eval_expr(node["operand"], update_ans=False)
            if op == "+":
                result = self._make_num(+operand)
            elif op == "-":
                result = self._make_num(-operand)
            elif op == "Not":
                result = self._make_num("1" if self._is_zero(operand) else "0")
            else:
                raise RuntimeError(f"不支持的一元运算符: {op}")

        elif ntype == "SqrtExpr":
            val = self.eval_expr(node["operand"], update_ans=False)
            if val < 0:
                raise RuntimeError("根号内不能为负数")
            if self.real_calc_sim and isinstance(val, Decimal):
                with localcontext() as ctx:
                    ctx.prec = 15
                    ctx.rounding = ROUND_HALF_UP
                    result = _dec_sig_figs(val.sqrt(), 15)
            else:
                result = self._make_num(math.sqrt(float(val)))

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
                result = self._make_num(-((-f_op) ** (1.0 / f_idx)))
            else:
                result = self._make_num(f_op ** (1.0 / f_idx))

        elif ntype == "CallExpr":
            fname = node["func"]
            args = [self.eval_expr(a, update_ans=False) for a in node.get("args", [])]
            result = self._make_num(self._eval_func(fname, args, node.get("line", "?")))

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
                    result = self._make_num("1" if left < right else "0")
                elif op == "<=":
                    result = self._make_num("1" if left <= right else "0")
                elif op == ">":
                    result = self._make_num("1" if left > right else "0")
                elif op == ">=":
                    result = self._make_num("1" if left >= right else "0")
                else:
                    raise RuntimeError(f"不支持的二元运算符: {op}")
        else:
            raise RuntimeError(f"不支持的表达式节点: {ntype}")

        if update_ans:
            self._set_ans(result)

        if self.debug == "EXTRA" and ntype not in ("NumberLit", "VarRef", "ConstLit"):
            expr_str = _expr_to_text(node)
            self._output_sink(f"[EXTRA L{node.get('line', '?')}] {expr_str} = {self._fmt_raw_val(result)}")

        return result

    def _eval_func(self, fname: str, args: List[NumVal], line: Any) -> NumVal:
        if fname == "Rnd":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 Rnd 需要 1 个参数")
            return self._set_ans(self._apply_rnd(args[0]))

        if fname == "Abs":
            if len(args) != 1:
                raise RuntimeError(f"第 {line} 行 Abs 需要 1 个参数")
            return self._set_ans(abs(args[0]))

        if fname == "log":
            if len(args) != 1 or args[0] <= 0:
                raise RuntimeError(f"第 {line} 行 log 参数必须大于 0")
            if self.real_calc_sim and isinstance(args[0], Decimal):
                with localcontext() as ctx:
                    ctx.prec = 15
                    ctx.rounding = ROUND_HALF_UP
                    return self._set_ans(args[0].log10())
            return self._set_ans(math.log10(float(args[0])))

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
            r = self._make_num(math.hypot(x, y))
            theta = self._make_num(self._from_radians(math.atan2(y, x)))
            self._output_sink(
                f"[Pol -> r={self._format_display(r)}, θ={self._format_display(theta)}]"
            )
            return self._set_ans(r)

        if fname == "Rec":
            if len(args) != 2:
                raise RuntimeError(f"第 {line} 行 Rec 需要 2 个参数 (r, θ)")
            r, theta = float(args[0]), float(args[1])
            rad = self._to_radians(theta)
            x = self._make_num(r * math.cos(rad))
            y = self._make_num(r * math.sin(rad))
            self._output_sink(
                f"[Rec -> X={self._format_display(x)}, Y={self._format_display(y)}]"
            )
            return self._set_ans(x)

        raise RuntimeError(f"第 {line} 行未知内置函数: {fname}")

"""
CASIO FX-50 / BASIC 解释器支持符号与关键字速查表
====================================================
1. 变量与常量（仅限 7 个变量）:
   - 变量: A, B, C, D, X, Y, M（大小写不敏感，词法层统一转大写）
   - 常量: Ans, Ran#, π, pi, e

2. 赋值、输入、内存累加与分隔:
   - 赋值: ->, ➡
   - 条件跳转/动作: =>
   - 输入/暂停: ?->变量（支持直接回车保留原值）, ?
   - 内存累加: m+, m-, M+, M-
   - 语句分隔: : 或 换行（\n / \r\n）
   - 输出暂停显示: ◢

3. 算术、分数、指数与组合运算:
   - 四则与乘方: +, -, *, /, ^, ², ³
   - 分数与科学计数: ⌟, ⁄, ／, Exp（例: 1.5Exp2 -> 150）
   - 根号: √, n√（例: 3√27 -> 3）
   - 排列组合: nCr, nPr（词法层不区分大小写，如 5nCr2 / 5nPr3）
   - 隐式乘法: 数字/变量/常量/函数/括号紧挨着时自动识别（如 2π, 3(A+1)）

4. 比较与逻辑运算:
   - 比较: =, <>, ≠, <, <=, ≤, >, >=, ≥
   - 逻辑: And, Or, Not

5. 控制流与模式指令:
   - 分支: If ... Then ... Else ... IfEnd
   - 循环: For 初始值->变量 To 结束值 [Step 步长] ... Next | While 条件 ... WhileEnd
   - 标签跳转: Lbl 标签名 | Goto 标签名
   - 模式: FIX [n], SCI [n], NORM [1|2], DEG, RAD, GRA, CLS

6. 内置函数:
   - 对数与绝对值/取整: log(...), ln(...), Abs(...), Rnd(...)
   - 三角与反三角: sin(...), cos(...), tan(...), sin-1(...), cos-1(...), tan-1(...)（也支持 sin⁻¹ 等记号）
   - 坐标转换: Pol(x, y), Rec(r, θ)
"""

"""
CASIO BASIC 解释器语法说明（缩进 / 分隔符 / 结构）
======================================================
1. 语句分隔与缩进:
   - 解释器以换行（\n / \r\n）和冒号（:）作为语句分隔符（SEP），连续空行或多余冒号会自动跳过。
   - 缩进（空格 / Tab）会被词法分析器忽略，仅用于提高多行脚本可读性，不参与语法层级判定。
   - 单行内可用 ':' 串联多条语句；多行内每行可写一条或多条语句。

2. 条件分支（If / Then / Else / IfEnd）:
   - 标准多行结构（配合缩进更清晰）：
       If X<A
           Then -1->C
           C◢
           Goto 1
       Else
           0->C
           C◢
       IfEnd
   - 也可在同一行用 ':' 分隔，或使用 '=>' 单条件触发：
       X>0 => 1->A:A◢

3. 循环与跳转（For / While / Lbl / Goto）:
   - For 循环（默认步长为 1，可加 Step 指定步长）：
       For 1->A To 10 Step 2
           A M+
       Next
   - While 循环：
       While X>0
           X-1->X
       WhileEnd
   - 标签与跳转（作用域全局共享，支持从内层块跳回外层标签）：
       Lbl 1
       ...
       Goto 1

4. 输入、赋值、累加与显示:
   - ?->变量：提示 "请输入 变量名[原来值]: "，直接回车保留原值并更新 Ans。
   - 值->变量1->变量2：支持链式赋值，结果写入目标变量与 Ans。
   - 表达式 M+ / 表达式 M-：将结果累加/累减到寄存器 M（单独写 M+ / M- 则操作 Ans）。
   - 表达式◢ 或 ◢：暂停并显示结果（无表达式时显示当前 Ans）。
"""

if __name__ == "__main__":
    script = """Fix 0
M≠0 => Goto 0
1000->M
Lbl 0
M◢
?->X
X=1 => Goto 1
X=2 => Goto 2
X=3 => Goto 3
X=4 => Goto 4
Goto 0

Lbl 1
M◢
?->D
Rnd(Ran#*10)+1->A
Rnd(Ran#*10)+1+A->A
Rnd(Ran#*10)+1->B
Rnd(Ran#*10)+1+B->B
Lbl 5
A◢
?->C
C=0 => Goto 6
Rnd(Ran#*10)+1+A->A
A>21 => Goto 7
Goto 5
Lbl 6
While B<17
  Rnd(Ran#*10)+1+B->B
WhileEnd
B◢
A◢
B>21 => Goto 8
A>B => Goto 8
A<B => Goto 7
Goto 9

Lbl 7
D M-
M◢
Goto 0

Lbl 8
D M+
M◢
Goto 0

Lbl 9
M◢
Goto 0

Lbl 2
M◢
?->D
Rnd(Ran#*10)->A
Rnd(Ran#*10)->B
Rnd(Ran#*10)->C
A◢
B◢
C◢
A=B => Goto 8
A=C => Goto 8
B=C => Goto 8
Goto 7

Lbl 3
Goto 0

Lbl 4
Goto 0"""

    ast_obj = parse_fx50_to_ast(script.strip())

    interp = FX50Interpreter(
        input_provider=None,  # 使用默认人工输入 _default_input（直接回车用原值）
        output_sink=print,
        debug=DEBUG,
        real_calc_sim=REAL_CALC_SIM,
    )
    final_ans = interp.run(ast_obj)
    print("\n=== 最终寄存器状态 ===")
    print("Ans =", interp._fmt_raw_val(final_ans))
    for k in sorted(interp.vars.keys()):
        print(f"{k} = {interp._fmt_raw_val(interp.vars[k])}")