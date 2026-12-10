from __future__ import annotations

from typing import Optional

from config import DEBUG, DEBUG_LOG_FILE, REAL_CALC_SIM, DebugMode, stdout
from interpreter import FX50Interpreter
from parser import parse_fx50_to_ast

HELP_TEXT = """CASIO FX-50 / BASIC 交互解释器帮助:
- 赋值与变量: 0->A（返回设置的值；合法变量仅 A, B, C, D, X, Y, M）
- 比较运算: A=1、A=0 等返回 1（真）或 0（假），无 True/False
- 简写与函数: 支持 .1 写法、sin(30->A 省略末尾右括号、log(base, x)、Pol(x, y)、Rec(r, θ)、π、e、Ran#、Ans
- 输入默认值: ?->变量 提示 "请输入 变量名[原来值]: "，直接回车保留原值
- 模式切换: Fix 0 / Sci 9 / Norm 2（开机默认 Norm 2）/ Deg / Rad / Gra（无多余回复，直接继续）
- 调试开关: DEBUG NORMAL / ALL / EXTRA / OFF（输出 Debug set to XX.；EXTRA 会将 ALL+EXTRA 写入 debug.txt）
- 退出命令: EXIT / QUIT（或 Ctrl+C / Ctrl+Z）"""

VALID_DEBUG_LEVELS = {"NORMAL", "ALL", "EXTRA", "OFF"}


def run_repl(
    initial_debug: DebugMode = DEBUG,
    real_calc_sim: bool = REAL_CALC_SIM,
    debug_file: str = DEBUG_LOG_FILE,
) -> None:
    interp = FX50Interpreter(
        input_provider=None,
        stdout_sink=stdout,
        debug=initial_debug,
        real_calc_sim=real_calc_sim,
        debug_file=debug_file,
    )

    while True:
        try:
            line = input(">>> ")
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
            ast_obj = parse_fx50_to_ast(stripped)
            body = ast_obj.get("body", [])
            if not body:
                continue

            # 若整行是一条独立的 ModeStmt（如 Fix 0 / Sci 9 / Norm 2），执行后不打印返回值，直接继续
            if len(body) == 1 and body[0].get("type") == "ModeStmt":
                interp.steps = 0
                interp._global_labels.clear()
                interp._collect_global_labels(body)
                try:
                    interp._exec_block(body)
                finally:
                    interp._close_debug_file()
                continue

            interp.steps = 0
            interp._global_labels.clear()
            interp._collect_global_labels(body)
            try:
                interp._exec_block(body)
            finally:
                interp._close_debug_file()

            stdout(interp._format_display(interp.ans))
        except Exception as exc:
            stdout(f"错误: {exc}")