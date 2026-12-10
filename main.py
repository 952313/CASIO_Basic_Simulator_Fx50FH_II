from __future__ import annotations

from config import DEBUG, DEBUG_LOG_FILE, REAL_CALC_SIM, stdout
from interpreter import FX50Interpreter
from parser import parse_fx50_to_ast
from repl import run_repl


def run_direct_script(script: str) -> None:
    ast_obj = parse_fx50_to_ast(script.strip())
    interp = FX50Interpreter(
        input_provider=None,
        stdout_sink=stdout,
        debug=DEBUG,
        real_calc_sim=REAL_CALC_SIM,
        debug_file=DEBUG_LOG_FILE,
    )
    final_ans = interp.run(ast_obj)
    stdout("\n=== 最终寄存器状态 ===")
    stdout("Ans =", interp._fmt_raw_val(final_ans))
    for k in sorted(interp.vars.keys()):
        stdout(f"{k} = {interp._fmt_raw_val(interp.vars[k])}")


if __name__ == "__main__":
    direct_script = """0->A:0->B:0->C:0->D:0->X:0->Y:0->M
10->A:20->B
?->A
A◢
?->X
X◢
A+B->C
C M+
M◢

.1◢
0.0000000000000001<>0◢
1.0000000000000001=1◢
10^19+1=10^19◢
π◢
e◢
Ran#◢
3²◢
2³◢
2^5◢
√9◢
3√27◢
5nCr2◢
5nPr3◢
1.5Exp2◢

sin(30->A
A◢
cos(60)◢
tan(45)◢
sin-1(0.5)◢
cos-1(0.5)◢
tan-1(1)◢

log(100)◢
log(2,16)◢
ln(e)◢
Abs(-12.5)◢
3.14159265358979->D
Rnd(D)◢
Pol(A*20, B/5->D
D◢
Rec(5,60)◢

RAD
sin(π/2)◢
DEG
FIX 2
1/3◢
NORM 1
1/3◢"""

    # 模式 1：解释-运行模式（REPL，默认启用）
    run_repl(initial_debug=DEBUG, real_calc_sim=REAL_CALC_SIM, debug_file=DEBUG_LOG_FILE)

    # 模式 2：旧的直接运行模式（需要时取消下面一行注释即可运行）
    # run_direct_script(direct_script)