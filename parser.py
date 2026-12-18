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

from typing import Any, Dict, List, Optional

from config import PAREN_AUTO_CLOSE_KINDS, STRICT_REAL_CALC
from lexer import Token, tokenize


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