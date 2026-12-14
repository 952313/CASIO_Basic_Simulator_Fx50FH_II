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

import math
import random
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP, localcontext
from fractions import Fraction
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union

from config import (
    ALLOWED_VARS,
    DEBUG,
    DEBUG_LOG_FILE,
    FRAC_CHAR,
    FRIENDLY_MODE,
    MAX_EXEC_STEPS,
    REAL_CALC_SIM,
    SHOW_WARNINGS,
    STRICT_REAL_CALC,
    DebugMode,
    debugout,
    stdout,
)
from lexer import tokenize
from parser import Parser, parse_fx50_to_ast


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

    def _default_input(
        self, prompt: str, current_val: Optional[NumVal] = None
    ) -> Union[Decimal, float, int, str, None]:
        raw = input(prompt)
        if raw.strip() == "":
            return None
        return raw.strip()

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
                if abs(exponent) <= 10000:
                    result = fraction_left ** exponent
                else:
                    result = None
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
            val = self._set_ans(self.eval_expr(stmt["expr"], update_ans=False))
            ans_touched = True
            self._stdout(self._format_display(val))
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
                        else self._make_num(Decimal(root.numerator) / Decimal(root.denominator))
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
            self._stdout(
                f"[Pol -> r={self._format_display(r)}, θ={self._format_display(theta)}]"
            )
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
            self._stdout(
                f"[Rec -> X={self._format_display(x)}, Y={self._format_display(y)}]"
            )
            return self._set_ans(x)

        raise RuntimeError(f"第 {line} 行未知内置函数: {fname}")