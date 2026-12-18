# CASIO BASIC for fx-50FH II

[English](#english) | [简体中文](#简体中文)

---

## 简体中文

这是一个用 Python 编写的 CASIO fx-50FH II BASIC 风格解释器。它可以在电脑上解析并运行计算器风格的表达式和程序，模拟变量、控制流程、输入输出、角度和显示模式等功能。

项目包含两个入口：

- `main.py` 是日常使用的主程序，默认启动友好模式交互终端。
- `fx50_interpreter.py` 是一个独立的单文件解释器，面向评测机等场景，默认保持精简输出格式，例如 `[DISP]3`。它不依赖主程序的模块。

本文主要介绍主程序 `main.py` 及其配套模块。

欢迎在Issue报告bug。

### 目录与模块

| 文件 | 作用 |
| --- | --- |
| [`main.py`](main.py) | 主入口；解析命令行开关，并启动交互终端或执行命令行源码。 |
| [`repl.py`](repl.py) | 交互终端；读取每行输入，提供 `HELP`、`CHARS`、模式切换和表达式结果显示。 |
| [`lexer.py`](lexer.py) | 词法分析；将源码拆分为数字、变量、运算符、关键字等 Token。 |
| [`parser.py`](parser.py) | 语法分析；将 Token 转换为程序 AST，并检查语法和严格模式限制。 |
| [`interpreter.py`](interpreter.py) | 主解释器；执行 AST、进行计算、管理寄存器、处理输入输出和显示。 |
| [`config.py`](config.py) | 集中定义变量白名单、函数、常量、默认模式和运行限制。 |
| [`run_file.py`](run_file.py) | 从 UTF-8 文件读取程序并执行；默认关闭友好模式，适合脚本或评测输出。 |
| [`fx50_interpreter.py`](fx50_interpreter.py) | 独立单文件解释器；有自己的词法分析、解析和执行实现。 |

### 环境要求

- Python 3.9 或更新版本。
- 不需要安装第三方 Python 包；项目运行时使用 Python 标准库。
- 以 UTF-8 保存源码文件。程序中使用 `⌟`、`◢`、`π`、`√` 等字符，终端也需要能显示这些字符。

### 启动方式

#### 启动交互终端

```shell
python main.py
```

进入后输入 BASIC 风格程序或表达式，每次回车执行一行。友好模式默认显示 `>>>` 提示符，并在表达式没有显式输出时显示 `Ans`。

常用交互命令：

| 命令 | 作用 |
| --- | --- |
| `HELP` | 显示帮助。 |
| `CHARS` | 显示常用特殊字符。 |
| `STRICT ON` / `STRICT OFF` | 开启或关闭真实模式严格限制。 |
| `WARN ON` / `WARN OFF` | 开启或关闭非严格行为警告。 |
| `DEBUG OFF` / `NORMAL` / `ALL` / `EXTRA` | 切换调试输出级别。 |
| `EXIT` / `QUIT` | 退出交互终端。 |

`DEBUG EXTRA` 会写入 `debug.txt`。程序也支持 `Ctrl+C` 或输入结束信号退出。

#### 直接执行源码

```shell
python main.py "1+2"
python main.py "1+2◢"
python main.py "3⌟4→A:A+1"
```

命令行参数中的源码片段会以空格拼接。默认带友好输出；友好模式执行完成后还会打印最终寄存器状态。命令行直接执行时，`main.py` 默认使用非真实计算器模拟路径（浮点计算）；交互终端默认使用真实计算器模拟（15 位有效数字）。

#### 编译与运行

`compile` 只解析并编译源码，不执行程序。默认生成快速二进制 `.fxbc` 编译文件（使用 Python `marshal` 保存解释器 AST）；也可通过 `--format json` 生成便于检查的 JSON 文件。编译阶段的语法错误与运行阶段的错误因此可以分开处理。

```shell
python main.py compile "1+2" --out program.fxbc
python main.py compile --file path/to/program.bas --out path/to/program.fxbc
python main.py compile "1+2" --format json --out program.json
python main.py --file path/to/program.bas
python main.py --file path/to/program.fxbc
```

使用 `--file` 编译时，如果省略 `--out`，会在源文件旁生成同名 `.fxbc` 文件。编译直接传入的代码时，默认输出为当前目录下的 `compiled.fxbc`。运行 `--file` 时会自动识别源码、快速二进制或 JSON 编译文件；不带 `compile` 的原有直接传入源码方式保持不变。旧版 JSON 编译文件仍可运行。

独立解释器 `fx50_interpreter.py` 支持相同的 `compile`、`--file`、`--out`、`--format` 用法，且两种解释器生成的编译文件格式兼容。`marshal` 文件适用于可信任的本地编译产物，不应将不可信文件交给不同 Python 版本读取；JSON 更适合检查、交换或长期保存。

如果命令行参数只包含选项而没有源码，程序会运行内置的演示程序：

```shell
python main.py --debug EXTRA
```

#### 执行源码文件

```shell
python run_file.py path/to/program.bas
```

默认关闭友好输出，适合需要精简、稳定输出的场景。若要显式开启友好模式：

```shell
python run_file.py path/to/program.bas --friendly
```

文件以 UTF-8 编码读取。

### 命令行开关

开关可与直接执行的源码一起使用；以 `-` 开头的参数会作为选项消费，不会拼进源码。

| 功能 | 开启 / 设置 | 关闭 |
| --- | --- | --- |
| 友好模式 | `on`、`friendly`、`--friendly`、`--friendly=on` | `off`、`--off`、`--no-friendly`、`--friendly=off` |
| 严格模式 | `--strict`、`--strict-on`、`--strict=on` | `--no-strict`、`--strict-off`、`--strict=off` |
| 警告 | `--warnings`、`--warn`、`--warn=on` | `--no-warnings`、`--no-warn`、`--warn=off` |
| 调试 | `--debug OFF`、`--debug NORMAL`、`--debug ALL`、`--debug EXTRA` | 使用 `--debug OFF` |

布尔开关可使用 `on/true/yes/1` 或 `off/false/no/0`。严格模式和警告未显式指定时，会按友好模式使用不同默认值：友好模式默认遵循 `config.py`；非友好模式默认严格开启、警告关闭。`run_file.py` 只有在参数中明确出现友好模式开启选项时才启用友好模式。

### BASIC 风格语法速览

语句可以用冒号 `:` 或换行分隔。变量仅限 `A`、`B`、`C`、`D`、`X`、`Y`、`M`，变量名不区分大小写，解释器内部使用大写名称。

```basic
1+2→A
A◢
?→B
If B>0:Then B×2→B:Else 0→B:IfEnd
B◢
```

- `→`、`->`、`➡`：赋值，例如 `1+2→A`。支持连续赋值到多个变量。
- `◢`：显示表达式或当前 `Ans`。友好模式会显示带标签的结果；非友好模式使用精简的 `[DISP]...` 格式。程序末尾的返回值会自动显示，因此最后一条语句不能再写 `◢`，否则会报语法错误；中间语句仍可显式显示。
- `?→A`：读取一个数值表达式并存入变量；直接回车保留原值。独立的 `?` 是暂停输入。
- `:`：在一行中分隔多条语句。
- `=>`：条件成立时执行后续的一条语句，例如 `A=1=>Goto 10`。
- `Lbl` / `Goto`：定义标签并跳转。
- `If ... Then ... Else ... IfEnd`、`While ... WhileEnd`、`For ... To ... Step ... Next`：条件分支和循环。
- `M+` / `M-`：将前面的表达式值累加到或从记忆变量 `M` 中减去；单独作为语句时使用 `Ans`。例如 `9M+` 会把 9 加到 M，而 `M+1→M` 是普通加法赋值。

严格模式下，嵌套 `If`、`While`、`For` 会报错；非严格模式允许这些结构，但可按设置输出警告。每次执行都有最大步数限制，避免程序无限运行。

### 表达式、运算符与函数

支持整数、小数、科学计数法和 `.1` 形式的小数。省略科学计数法前面的系数时，`E3` 等价于 `1E3`，并可与后续常量隐式相乘，例如 `E3Ran#`。常用运算包括：

- 算术：`+`、`-`、`−`、`*`、`×`、`/`、`÷`、`^`、`²`、`³`、`⁻¹`、`Exp`。
- 分数：`⌟` 或 `┘`，例如 `1⌟2` 或 `1┘2` 都表示二分之一。输入 `┘` 后，结果仍按标准分数符 `⌟` 显示。
- 根号：`√`、`n√`、`³√`、`sqrt(x)`，例如 `√(1⌟4)`、`³√8` 或 `sqrt(4)`。
- 比较：`=`、`<>` / `≠`、`<`、`<=` / `≤`、`>`、`>=` / `≥`。比较结果为 `1` 或 `0`。
- 逻辑：`And`、`Or`、`Not`。
- 组合：`nCr`、`nPr`。
- 隐式乘法：连续合法变量会相乘，例如 `YB` 表示 `Y*B`、`ABCD` 表示 `A*B*C*D`；数字系数必须写在变量前，例如 `3AB` 合法，`A3B` 和 `BA3` 不合法。也支持 `2π` 或 `3(A+1)`。

可用函数：`log`、`ln`、`sqrt`、`Rnd`、`Int`、`sin`、`cos`、`tan`、`sin-1`、`cos-1`、`tan-1`、`Abs`、`Pol`、`Rec`、`ClrMemory`。直接输入 `ClrMemory` 即可将所有变量及 `Ans` 清零，无需括号。非严格模式还接受 `ClrMem`、`ClearMemory`、`ClearMem` 三个别名；严格模式不允许使用这些别名。支持常量 `π` / `pi`、`e`、`Ran#` 和 `Ans`。

角标 `⁻¹` 只支持作为后缀使用，表示乘方 `^(-1)`，例如 `2⁻¹` 等同于 `2^(-1)`。`³√` 表示立方根。除已有的 `²`、`³` 以及新增的 `⁻¹` 外，不支持其他数字角标；例如 `2⁹` 会报语法错误，应写作 `2^(9)`。

三角函数使用当前角度模式。可用 `Deg`、`Rad`、`Gra` 切换角度单位。`Pol(x,y)` 和 `Rec(r,θ)` 会读写 `X`、`Y` 寄存器。

函数参数可以用括号括起；部分函数调用允许在行末或语句分隔符前省略最后一个右括号，例如 `sin(30`。

### 分数与小数规则

- 使用 `⌟` 或 `┘` 构建的数值具有分数类型；显示时约分，结果为整数时显示整数，大于 1 时显示带分数，小于 1 时显示真分数。例如 `1⌟2` / `1┘2`、`5⌟2`（显示为 `2⌟1⌟2`）。输入 `┘` 后结果统一使用 `⌟` 显示。
- 三段式 `整数⌟分子⌟分母` 表示带分数，例如 `2⌟1⌟2` 表示 `5/2`，`-108⌟9⌟10` 表示 `-108.9`；负号作用于整个带分数。
- 分数与整数或其他分数做四则运算、整数次幂时，尽量保持精确分数；例如 `1⌟2+1` 得到 `1⌟1⌟2`。
- 分数与非整数小数混合运算时，结果为小数；例如 `1⌟2*0.3` 得到 `0.15`。
- 普通除号 `/` 的结果是小数；但已经构建好的分数与整数继续用 `/` 运算时保留分数，例如 `1⌟2/10` 得到 `1⌟20`。
- 分数开平方后，若结果仍是有理分数则显示分数；否则显示小数。例如 `sqrt(1⌟4)` 得到 `1⌟2`，`sqrt(1⌟2)` 得到约 `0.7071067812`。
- 无理数或无法在 15 位范围内表示的精确分数结果会退回小数。
- `REAL_CALC_SIM` 模式下内部计算按 15 位有效数字处理；常规显示最多 10 位有效数字。可在 [`config.py`](config.py) 修改默认设置。

### 显示、调试与限制

- 启动时显示模式为 `Norm 2`。
- 支持 `Fix n`、`Sci n`、`Norm 1`、`Norm 2` 设置显示格式；`Deg`、`Rad`、`Gra` 设置角度模式。
- 调试级别：`OFF` 不输出调试信息；`NORMAL` 显示分支等概要；`ALL` 显示语句执行后的寄存器快照；`EXTRA` 还记录表达式求值信息，并写入 `debug.txt`。
- 合法变量受白名单限制；不支持的变量或标识符会产生语法错误。
- 严格真实计算器模式禁止嵌套控制结构和 `Int()`；具体限制及警告行为可通过 `STRICT`、`WARN` 控制。

### 测试

运行分数和数值表达式相关回归测试：

```shell
python -m unittest -v test_fraction_behavior
```

### 许可证

本项目采用 GNU Affero General Public License v3.0 或更高版本。详情见 [`LICENSE`](LICENSE)。

---

## English

This project is a Python interpreter for a CASIO fx-50FH II BASIC-style language. It parses and runs calculator-style expressions and programs on a computer, including variables, control flow, input/output, angle modes, and display modes.

The repository has two entry points:

- `main.py` is the primary application and starts the friendly interactive REPL by default.
- `fx50_interpreter.py` is a standalone, single-file interpreter intended for online judges and similar environments. It keeps compact output such as `[DISP]3` and does not depend on the main application modules.

This guide focuses on the primary application, `main.py`, and its supporting modules.

Please report bugs at Issue.

### Files and modules

| File | Purpose |
| --- | --- |
| [`main.py`](main.py) | Main entry point; parses command-line options and starts the REPL or executes source passed on the command line. |
| [`repl.py`](repl.py) | Interactive terminal; reads one line at a time and provides `HELP`, `CHARS`, mode controls, and result display. |
| [`lexer.py`](lexer.py) | Tokenizes source into numbers, variables, operators, keywords, and other tokens. |
| [`parser.py`](parser.py) | Converts tokens into a program AST and checks syntax and strict-mode restrictions. |
| [`interpreter.py`](interpreter.py) | Executes the AST, evaluates expressions, manages registers, handles I/O, and formats output. |
| [`config.py`](config.py) | Defines the variable whitelist, built-in functions, constants, defaults, and execution limits. |
| [`run_file.py`](run_file.py) | Reads a UTF-8 source file and executes it; friendly output is off by default, which is useful for scripts and judge-style output. |
| [`fx50_interpreter.py`](fx50_interpreter.py) | Independent single-file interpreter with its own lexer, parser, and execution implementation. |

### Requirements

- Python 3.9 or later.
- No third-party Python packages are required; the application uses the Python standard library.
- Save source files as UTF-8. The program uses characters such as `⌟`, `◢`, `π`, and `√`; the terminal should be able to display them.

### Running the application

#### Start the interactive REPL

```shell
python main.py
```

Enter a BASIC-style program or expression and press Enter to execute that line. Friendly mode displays the `>>>` prompt and shows `Ans` when an expression has no explicit output.

Useful REPL commands:

| Command | Purpose |
| --- | --- |
| `HELP` | Show help. |
| `CHARS` | Show commonly used special characters. |
| `STRICT ON` / `STRICT OFF` | Enable or disable real-calculator strict restrictions. |
| `WARN ON` / `WARN OFF` | Enable or disable warnings for non-strict behavior. |
| `DEBUG OFF` / `NORMAL` / `ALL` / `EXTRA` | Change the debug output level. |
| `EXIT` / `QUIT` | Leave the REPL. |

`DEBUG EXTRA` writes a log to `debug.txt`. The REPL can also be interrupted with `Ctrl+C` or an end-of-input signal.

#### Execute source directly

```shell
python main.py "1+2"
python main.py "1+2◢"
python main.py "3⌟4→A:A+1"
```

Command-line source arguments are joined with spaces. Friendly output is enabled by default; after execution, the final register state is also printed. Direct command-line execution through `main.py` uses the non-real-calculator simulation path (floating-point arithmetic) by default, while the interactive REPL uses real-calculator simulation (15 significant digits) by default.

#### Compile and run

`compile` parses and compiles source without executing it. By default, it creates a fast binary `.fxbc` compiled file using Python `marshal` to store the interpreter AST. Use `--format json` to create a human-readable JSON file instead. This separates compile-time syntax errors from execution-time errors.

```shell
python main.py compile "1+2" --out program.fxbc
python main.py compile --file path/to/program.bas --out path/to/program.fxbc
python main.py compile "1+2" --format json --out program.json
python main.py --file path/to/program.bas
python main.py --file path/to/program.fxbc
```

When compiling with `--file`, omitting `--out` creates a same-name `.fxbc` file beside the source. Directly supplied code defaults to `compiled.fxbc` in the current directory. Running with `--file` detects source, binary, and JSON compiled files automatically; legacy JSON compiled files remain supported. The existing direct-source invocation remains unchanged when `compile` is absent.

The standalone interpreter, `fx50_interpreter.py`, supports the same `compile`, `--file`, `--out`, and `--format` options, and its compiled files are compatible with those produced by either interpreter. `marshal` files are intended for trusted local build artifacts and should not be exchanged across different Python versions; use JSON for inspection, interchange, or long-term storage.

If command-line arguments contain options but no source, the built-in demo program is run:

```shell
python main.py --debug EXTRA
```

#### Execute a source file

```shell
python run_file.py path/to/program.bas
```

Friendly output is disabled by default, making this entry point suitable for concise and predictable output. To explicitly enable friendly mode:

```shell
python run_file.py path/to/program.bas --friendly
```

Source files are read as UTF-8.

### Command-line options

Options can be combined with source passed directly to the interpreter. Arguments starting with `-` are consumed as options and are not appended to the source.

| Feature | Enable / set | Disable |
| --- | --- | --- |
| Friendly mode | `on`, `friendly`, `--friendly`, `--friendly=on` | `off`, `--off`, `--no-friendly`, `--friendly=off` |
| Strict mode | `--strict`, `--strict-on`, `--strict=on` | `--no-strict`, `--strict-off`, `--strict=off` |
| Warnings | `--warnings`, `--warn`, `--warn=on` | `--no-warnings`, `--no-warn`, `--warn=off` |
| Debugging | `--debug OFF`, `--debug NORMAL`, `--debug ALL`, `--debug EXTRA` | Use `--debug OFF` |

Boolean options accept `on/true/yes/1` and `off/false/no/0`. Unless explicitly specified, strictness and warning defaults depend on friendly mode: friendly mode follows the defaults in `config.py`; non-friendly mode defaults to strict mode on and warnings off. `run_file.py` enables friendly mode only when an explicit friendly-on option is present.

### BASIC-style syntax overview

Statements can be separated by a colon (`:`) or a newline. The only legal variables are `A`, `B`, `C`, `D`, `X`, `Y`, and `M`. Variable names are case-insensitive; the interpreter stores them in uppercase.

```basic
1+2→A
A◢
?→B
If B>0:Then B×2→B:Else 0→B:IfEnd
B◢
```

- `→`, `->`, and `➡`: assignment, for example `1+2→A`. Chained assignment to multiple variables is supported.
- `◢`: display an expression or the current `Ans`. Friendly mode adds a label; non-friendly mode uses compact `[DISP]...` output. The program's final value is displayed automatically, so a trailing `◢` is redundant and causes a syntax error; explicit display remains valid for intermediate statements.
- `?→A`: read and evaluate a numeric expression into a variable; pressing Enter keeps the previous value. A standalone `?` pauses for input.
- `:`: separate multiple statements on one line.
- `=>`: execute the following statement when a condition is true, for example `A=1=>Goto 10`.
- `Lbl` / `Goto`: define and jump to labels.
- `If ... Then ... Else ... IfEnd`, `While ... WhileEnd`, and `For ... To ... Step ... Next`: conditional branches and loops.
- `M+` / `M-`: add the preceding expression value to or subtract it from memory variable `M`; when used alone as a statement, they use `Ans`. For example, `9M+` adds 9 to M, while `M+1→M` is an ordinary addition assignment.

Strict mode rejects nested `If`, `While`, and `For` structures. Non-strict mode allows them and can emit warnings depending on configuration. Execution has a maximum-step limit to prevent infinite programs.

### Expressions, operators, and functions

Integer, decimal, scientific-notation, and leading-dot decimal literals such as `.1` are supported. When the coefficient is omitted from scientific notation, `E3` is equivalent to `1E3` and can be implicitly multiplied by a following constant, as in `E3Ran#`. Common operations include:

- Arithmetic: `+`, `-`, `−`, `*`, `×`, `/`, `÷`, `^`, `²`, `³`, `⁻¹`, and `Exp`.
- Fractions: `⌟` or `┘`; for example, both `1⌟2` and `1┘2` represent one half. Results use the standard `⌟` display symbol.
- Roots: `√`, `n√`, `³√`, and `sqrt(x)`, for example `√(1⌟4)`, `³√8`, or `sqrt(4)`.
- Comparisons: `=`, `<>` / `≠`, `<`, `<=` / `≤`, `>`, and `>=` / `≥`. Comparisons return `1` or `0`.
- Logic: `And`, `Or`, and `Not`.
- Combinatorics: `nCr` and `nPr`.
- Implicit multiplication: adjacent legal variables are multiplied, so `YB` means `Y*B` and `ABCD` means `A*B*C*D`. Numeric coefficients must come before variables: `3AB` is valid, while `A3B` and `BA3` are invalid. Forms such as `2π` and `3(A+1)` are also supported.

Available functions: `log`, `ln`, `sqrt`, `Rnd`, `Int`, `sin`, `cos`, `tan`, `sin-1`, `cos-1`, `tan-1`, `Abs`, `Pol`, `Rec`, and `ClrMemory`. Enter `ClrMemory` without parentheses to reset every variable and `Ans` to zero. The aliases `ClrMem`, `ClearMemory`, and `ClearMem` are accepted only in non-strict mode; strict mode rejects them. Constants include `π` / `pi`, `e`, `Ran#`, and `Ans`.

The superscript `⁻¹` is supported only as a postfix and means exponentiation by `-1`, so `2⁻¹` is equivalent to `2^(-1)`. `³√` denotes the cube root. Apart from the existing `²` and `³` and the new `⁻¹`, other superscript digits are not supported; for example, `2⁹` is a syntax error and should be written as `2^(9)`.

Trigonometric functions use the current angle mode. Use `Deg`, `Rad`, or `Gra` to change angle units. `Pol(x,y)` and `Rec(r,θ)` read and write the `X` and `Y` registers.

Function arguments can be enclosed in parentheses. Some calls allow the final closing parenthesis to be omitted at the end of a line or before a statement separator, for example `sin(30`.

### Fraction and decimal behavior

- Values constructed with `⌟` or `┘` have a fraction type. They are reduced for display; integer results display as integers, values greater than 1 display as mixed numbers, and values below 1 display as proper fractions. For example, `1⌟2` / `1┘2` and `5⌟2` (displayed as `2⌟1⌟2`). The output uses `⌟` consistently.
- The three-part form `whole⌟numerator⌟denominator` is an input mixed number, e.g. `2⌟1⌟2` means `5/2`, and `-108⌟9⌟10` means `-108.9`; the leading minus applies to the whole mixed number.
- Arithmetic and integer powers between fractions and integers or other fractions remain exact fractions where possible. For example, `1⌟2+1` produces `1⌟1⌟2`.
- Mixing a fraction with a non-integer decimal produces a decimal result. For example, `1⌟2*0.3` produces `0.15`.
- Ordinary division (`/`) produces a decimal. However, applying `/` to an already constructed fraction and an integer preserves the fraction, for example `1⌟2/10` produces `1⌟20`.
- A square root remains a fraction when its result is rational; otherwise it is displayed as a decimal. For example, `sqrt(1⌟4)` produces `1⌟2`, while `sqrt(1⌟2)` produces approximately `0.7071067812`.
- Irrational values and exact fraction results that cannot be represented within the 15-digit limit fall back to decimals.
- With `REAL_CALC_SIM` enabled, internal calculations use 15 significant digits and normal display uses up to 10 significant digits. Change the defaults in [`config.py`](config.py).

### Display modes, debugging, and limitations

- The initial display mode is `Norm 2`.
- `Fix n`, `Sci n`, `Norm 1`, and `Norm 2` configure number display. `Deg`, `Rad`, and `Gra` configure angle units.
- Debug levels: `OFF` emits no debug details; `NORMAL` shows summaries such as branch decisions; `ALL` shows register snapshots after statements; `EXTRA` also records expression evaluations and writes to `debug.txt`.
- Variables are restricted to the configured whitelist. Unsupported variables or identifiers result in syntax errors.
- Strict real-calculator mode prohibits nested control structures and `Int()`. Use `STRICT` and `WARN` to control these restrictions and warnings.

### Tests

Run the fraction and numeric-expression regression tests:

```shell
python -m unittest -v test_fraction_behavior
```

### License

This project is licensed under the GNU Affero General Public License v3.0 or later. See [`LICENSE`](LICENSE) for details.
