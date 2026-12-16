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
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
                "用法: python main.py compile [选项] <源码> [--out 输出路径]"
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
    else:
        file_path: Optional[Path] = None
        remaining_args: List[str] = []
        i = 0
        while i < len(extra_args):
            if extra_args[i].lower() == "--file":
                if i + 1 >= len(extra_args):
                    raise SystemExit("--file 需要文件路径")
                file_path = Path(extra_args[i + 1])
                i += 2
            else:
                remaining_args.append(extra_args[i])
                i += 1

        friendly_flag, dbg_mode, strict_override, warn_override, remaining = (
            parse_cli_options(remaining_args)
        )
        if file_path is not None:
            explicit_friendly = any(
                arg.lower() in {"on", "--friendly", "friendly"}
                for arg in extra_args
            )
            effective_friendly = friendly_flag if explicit_friendly else False
            effective_strict = (
                True if strict_override is None else strict_override
            )
            ast_obj = load_program_file(
                file_path, strict_real_calc=effective_strict
            )
            run_program(
                ast_obj,
                real_calc_sim=REAL_CALC_SIM,
                friendly=effective_friendly,
                warnings=warn_override,
                debug=dbg_mode,
                strict_real_calc=strict_override,
            )
        else:
            script_to_run = " ".join(remaining).strip() or preset_script
            run_direct_script(
                script_to_run,
                real_calc_sim=False,
                friendly=friendly_flag,
                warnings=warn_override,
                debug=dbg_mode,
                strict_real_calc=strict_override,
            )
