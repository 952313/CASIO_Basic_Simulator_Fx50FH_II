import marshal
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from interpreter import FX50Interpreter, FractionValue
from lexer import tokenize
from parser import parse_fx50_to_ast
from fx50_interpreter import (
    FX50Interpreter as StandaloneFX50Interpreter,
    FractionValue as StandaloneFractionValue,
    compile_source_file as compile_standalone_source_file,
    load_program_file as load_standalone_program_file,
    parse_fx50_to_ast as parse_standalone_fx50,
    run_direct_script as run_standalone_direct_script,
    tokenize as tokenize_standalone,
)
from fx50_interpreter import run_repl as run_standalone_repl
from main import (
    compile_source_file,
    load_program_file,
    run_direct_script as run_main_direct_script,
)
from repl import run_repl


class FractionBehaviorTests(unittest.TestCase):
    def run_expression(self, expression: str) -> tuple[FX50Interpreter, list[str]]:
        output: list[str] = []
        interpreter = FX50Interpreter(
            friendly=False,
            stdout_sink=output.append,
        )
        interpreter.run(parse_fx50_to_ast(expression))
        return interpreter, output

    def run_standalone_expression(
        self, expression: str
    ) -> tuple[StandaloneFX50Interpreter, list[str]]:
        output: list[str] = []
        interpreter = StandaloneFX50Interpreter(stdout_sink=output.append)
        interpreter.run(parse_standalone_fx50(expression))
        return interpreter, output

    def test_fraction_displays_as_proper_fraction_mixed_number_or_integer(self) -> None:
        cases = {
            "1⌟2": "1⌟2",
            "5⌟2": "2⌟1⌟2",
            "4⌟2": "2",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_memory_accumulation_tokens_do_not_consume_arithmetic(self) -> None:
        for lexer in (tokenize, tokenize_standalone):
            with self.subTest(lexer=lexer.__module__):
                for source in ("M+1→M", "M-1→M"):
                    tokens = lexer(source)
                    self.assertEqual(
                        [token.kind for token in tokens[:-1]],
                        ["VAR", "PLUS" if "+" in source else "MINUS", "NUMBER", "ARROW", "VAR"],
                    )

        for run in (self.run_expression, self.run_standalone_expression):
            with self.subTest(runner=run.__name__):
                interpreter, _ = run("4→M:M+1→M")
                self.assertEqual(interpreter.vars["M"], Decimal(5))
                interpreter, _ = run("4→M:M-1→M")
                self.assertEqual(interpreter.vars["M"], Decimal(3))

                interpreter, _ = run("9M+")
                self.assertEqual(interpreter.vars["M"], Decimal(9))
                interpreter, _ = run("20→M:9M-")
                self.assertEqual(interpreter.vars["M"], Decimal(11))

    def test_exponent_without_leading_coefficient_allows_implicit_ran_multiplication(self) -> None:
        for lexer in (tokenize, tokenize_standalone):
            with self.subTest(lexer=lexer.__module__):
                tokens = lexer("E3Ran#")
                self.assertEqual(
                    [(token.kind, token.value) for token in tokens[:-1]],
                    [("NUMBER", "1E3"), ("CONST", "Ran#")],
                )

        for run in (self.run_expression, self.run_standalone_expression):
            with self.subTest(runner=run.__name__):
                interpreter, _ = run("E3Ran#")
                self.assertGreaterEqual(interpreter.ans, 0)
                self.assertLess(interpreter.ans, 1000)

    def test_compiled_program_loads_and_runs_without_reparsing_source(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "program.fxbc"
            compile_source_file("2→A:A+3", compiled_path)
            self.assertTrue(compiled_path.read_bytes().startswith(b"FXBC\x00"))
            program = load_program_file(compiled_path)

            interpreter, output = self.run_program(program)

        self.assertEqual(interpreter.vars["A"], Decimal(2))
        self.assertEqual(interpreter.ans, Decimal(5))
        self.assertEqual(output, ["5"])

    def test_json_compiled_files_remain_selectable_and_compatible(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "program.fxbc"
            compile_source_file("2→A:A+3", compiled_path, output_format="json")
            self.assertTrue(compiled_path.read_bytes().startswith(b"{"))
            program = load_program_file(compiled_path)

            interpreter, output = self.run_program(program)

        self.assertEqual(interpreter.ans, Decimal(5))
        self.assertEqual(output, ["5"])

    def test_compiled_files_reject_incompatible_marshal_versions(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "incompatible.fxbc"
            compile_source_file("1+2", compiled_path)
            content = bytearray(compiled_path.read_bytes())
            content[len(b"FXBC\x00")] = marshal.version + 1
            compiled_path.write_bytes(content)

            with self.assertRaisesRegex(RuntimeError, "marshal 格式版本不兼容"):
                load_program_file(compiled_path)

    def test_standalone_compiled_program_is_self_contained(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "program.fxbc"
            compile_standalone_source_file("2→A:A+3", compiled_path)
            self.assertTrue(compiled_path.read_bytes().startswith(b"FXBC\x00"))
            program = load_standalone_program_file(compiled_path)

            interpreter, output = self.run_standalone_program(program)

        self.assertEqual(interpreter.vars["A"], Decimal(2))
        self.assertEqual(interpreter.ans, Decimal(5))
        self.assertEqual(output, ["5"])

    def test_standalone_json_compiled_files_can_be_loaded(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "program.fxbc"
            compile_standalone_source_file(
                "2→A:A+3", compiled_path, output_format="json"
            )
            program = load_standalone_program_file(compiled_path)

            interpreter, output = self.run_standalone_program(program)

        self.assertEqual(interpreter.ans, Decimal(5))
        self.assertEqual(output, ["5"])

    def test_compilation_errors_happen_before_output_file_is_written(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "invalid.fxbc"
            with self.assertRaises(SyntaxError):
                compile_source_file("1+", compiled_path)

            self.assertFalse(compiled_path.exists())

    def test_source_file_and_invalid_compiled_file_are_distinguished(self) -> None:
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / "program.bas"
            source_path.write_text("1+2", encoding="utf-8")
            source_program = load_program_file(source_path)
            self.assertEqual(source_program["type"], "Program")

            compiled_path = Path(temp_dir) / "corrupt.fxbc"
            compiled_path.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "编译文件格式无效"):
                load_program_file(compiled_path)

    def test_runtime_errors_are_preserved_after_successful_compilation(self) -> None:
        with TemporaryDirectory() as temp_dir:
            compiled_path = Path(temp_dir) / "runtime-error.fxbc"
            compile_source_file("1/0", compiled_path)
            program = load_program_file(compiled_path)
            interpreter = FX50Interpreter(stdout_sink=lambda _: None)

            with self.assertRaisesRegex(RuntimeError, "除数不能为 0"):
                interpreter.run(program)

    def run_program(self, program: dict) -> tuple[FX50Interpreter, list[str]]:
        output: list[str] = []
        interpreter = FX50Interpreter(
            friendly=False,
            stdout_sink=output.append,
        )
        interpreter.run(program)
        return interpreter, output

    def run_standalone_program(
        self, program: dict
    ) -> tuple[StandaloneFX50Interpreter, list[str]]:
        output: list[str] = []
        interpreter = StandaloneFX50Interpreter(
            friendly=False,
            stdout_sink=output.append,
        )
        interpreter.run(program)
        return interpreter, output

    def test_fraction_value_survives_assignment_and_arithmetic(self) -> None:
        interpreter, output = self.run_expression("3⌟2→A:A+1")

        self.assertIsInstance(interpreter.vars["A"], FractionValue)
        self.assertIsInstance(interpreter.ans, FractionValue)
        self.assertEqual(output[-1], "2⌟1⌟2")

    def test_fraction_separator_alias_is_supported_in_main_interpreter(self) -> None:
        interpreter, output = self.run_expression("1┘2")

        self.assertIsInstance(interpreter.ans, FractionValue)
        self.assertEqual(output[-1], "1⌟2")

    def test_fraction_arithmetic_with_integers_remains_fractional(self) -> None:
        cases = {
            "1⌟2+1": "1⌟1⌟2",
            "1⌟2-1": "-1⌟2",
            "1⌟2*3": "1⌟1⌟2",
            "1⌟2/3": "1⌟6",
            "(1⌟2)^2": "1⌟4",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_mixed_fraction_notation_parses_as_a_whole_number_and_fraction(self) -> None:
        cases = {
            "1⌟1⌟2": "1⌟1⌟2",
            "2┘1┘2": "2⌟1⌟2",
            "-108⌟9⌟10": "-108⌟9⌟10",
            "(-108⌟9⌟10)*(10⌟1089)": "-1",
        }
        runners = (
            (self.run_expression, FractionValue),
            (self.run_standalone_expression, StandaloneFractionValue),
        )
        for run, fraction_type in runners:
            for expression, expected in cases.items():
                with self.subTest(runner=run.__name__, expression=expression):
                    interpreter, output = run(expression)
                    self.assertIsInstance(interpreter.ans, fraction_type)
                    self.assertEqual(output[-1], expected)

    def test_fraction_arithmetic_with_decimal_uses_decimal_result(self) -> None:
        cases = {
            "1⌟2*0.3": "0.15",
            "1⌟2/0.3": "1.666666667",
            "1⌟2+0.3": "0.8",
            "1⌟2-0.3": "0.2",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, Decimal)
                self.assertNotIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_slash_after_fraction_construction_preserves_fraction_value(self) -> None:
        cases = {
            "1⌟2/10": "1⌟20",
            "1⌟2/10/2": "1⌟40",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_exact_square_root_keeps_fraction_value(self) -> None:
        cases = {
            "√(4⌟9)": "2⌟3",
            "sqrt(1⌟4)": "1⌟2",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_division_results_stay_decimal_even_when_used_in_fraction_expression(self) -> None:
        cases = {
            "1/2⌟3": "0.1666666667",
            "-(1/2)⌟3": "-0.1666666667",
            "Abs(1/2)⌟3": "0.1666666667",
            "Rnd(1/2)⌟3": "0.1666666667",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, Decimal)
                self.assertNotIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_irrational_fraction_operands_fall_back_to_decimal(self) -> None:
        cases = {
            "π⌟2": "1.570796327",
            "√(2)⌟2": "0.7071067812",
            "sqrt(1⌟2)": "0.7071067812",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                interpreter, output = self.run_expression(expression)
                self.assertIsInstance(interpreter.ans, Decimal)
                self.assertNotIsInstance(interpreter.ans, FractionValue)
                self.assertEqual(output[-1], expected)

    def test_decimal_division_keeps_fifteen_significant_digits(self) -> None:
        interpreter, _ = self.run_expression("1/3")

        self.assertEqual(interpreter.ans, Decimal("0.333333333333333"))

    def test_input_statement_evaluates_numeric_expressions(self) -> None:
        cases = {
            "1⌟2": ("1⌟2", FractionValue),
            "2+8": ("10", Decimal),
            "2 + 8": ("10", Decimal),
            "sqrt(4)": ("2", Decimal),
        }
        for entered, (expected_output, expected_type) in cases.items():
            with self.subTest(entered=entered):
                output: list[str] = []
                interpreter = FX50Interpreter(
                    friendly=False,
                    stdout_sink=output.append,
                )
                with patch("builtins.input", return_value=entered):
                    interpreter.run(parse_fx50_to_ast("?->A:A"))
                self.assertIsInstance(interpreter.vars["A"], expected_type)
                self.assertEqual(output[-1], expected_output)

    def test_input_statement_rejects_program_syntax(self) -> None:
        interpreter = FX50Interpreter(
            friendly=False,
            input_provider=lambda *_: "2+8->B",
            stdout_sink=lambda _: None,
        )

        with self.assertRaisesRegex(SyntaxError, "只能包含数值表达式"):
            interpreter.run(parse_fx50_to_ast("?->A"))

    def test_question_mark_is_only_allowed_as_input_statement(self) -> None:
        for parse in (parse_fx50_to_ast, parse_standalone_fx50):
            for source in ("?+9", "?+9->A", "(?+?)*7", "?"):
                with self.subTest(parser=parse.__module__, source=source):
                    with self.assertRaises(SyntaxError):
                        parse(source)

            ast = parse("?->A")
            self.assertEqual(ast["body"][0]["type"], "InputStmt")

    def test_repl_outputs_final_assignment_after_explicit_display(self) -> None:
        output: list[str] = []
        with patch("builtins.input", side_effect=["1◢2→A", "EXIT"]):
            with patch("repl.stdout", output.append):
                run_repl(friendly=False, warnings=False, real_calc_sim=False)

        self.assertEqual(output, ["[DISP]1", "2"])

    def test_standalone_repl_outputs_final_assignment_after_explicit_display(self) -> None:
        output: list[str] = []
        script = (
            "?→A:?→B:?→C:?→D:?→X:?→Y:"
            "(YB-CX)┘(DB-AX→X◢(C-A Ans)┘B→Y"
        )
        with patch(
            "builtins.input",
            side_effect=[script, "2 3 8", "1 -1 -1", "EXIT"],
        ):
            with patch("fx50_interpreter.stdout", output.append):
                run_standalone_repl(
                    friendly=False, warnings=False, real_calc_sim=False
                )

        self.assertEqual(output, ["[DISP]1", "2"])

    def test_main_direct_script_outputs_final_assignment_after_explicit_display(self) -> None:
        output: list[str] = []
        script = (
            "?→A:?→B:?→C:?→D:?→X:?→Y:"
            "(YB-CX)┘(DB-AX→X◢(C-A Ans)┘B→Y"
        )
        with patch("builtins.input", side_effect=["2", "3", "8", "1", "-1", "-1"]):
            with patch("main.stdout", output.append):
                run_main_direct_script(
                    script,
                    friendly=False,
                    warnings=False,
                    real_calc_sim=False,
                )

        self.assertEqual(output, ["[DISP]1", "2"])

    def test_standalone_direct_script_outputs_final_assignment_after_explicit_display(self) -> None:
        output: list[str] = []
        script = (
            "?→A:?→B:?→C:?→D:?→X:?→Y:"
            "(YB-CX)┘(DB-AX→X◢(C-A Ans)┘B→Y"
        )
        with patch("builtins.input", side_effect=["2 3 8", "1 -1 -1"]):
            with patch("fx50_interpreter.stdout", output.append):
                run_standalone_direct_script(
                    script,
                    friendly=False,
                    warnings=False,
                    real_calc_sim=False,
                )

        self.assertEqual(output, ["[DISP]1", "2"])

    def test_trailing_disp_is_rejected_by_both_parsers(self) -> None:
        invalid_scripts = (
            "1◢",
            "1◢2◢",
            "2→A◢",
            "1=>2◢",
            "0→M:Ran#E3→A:Lbl 1:?→X:M+1→M:"
            "X>A=>1◢X>A=>Goto 1:X<A=>-1◢X<A=>Goto 1:M◢",
        )
        for parse in (parse_fx50_to_ast, parse_standalone_fx50):
            for script in invalid_scripts:
                with self.subTest(parser=parse.__module__, script=script):
                    with self.assertRaisesRegex(
                        SyntaxError,
                        "末尾的 '◢' 多余",
                    ):
                        parse(script)

    def test_disp_statements_separated_by_newline_remain_valid(self) -> None:
        for parse in (parse_fx50_to_ast, parse_standalone_fx50):
            with self.subTest(parser=parse.__module__):
                ast = parse("1◢\n2→A")
                self.assertEqual(len(ast["body"]), 2)
                parse("2→A◢3→B")

    def test_standalone_interpreter_keeps_intermediate_disp_output(self) -> None:
        interpreter, output = self.run_standalone_expression("1⌟2◢\n1⌟2→M")

        self.assertFalse(interpreter.friendly)
        self.assertTrue(interpreter.strict_real_calc)
        self.assertTrue(interpreter.real_calc_sim)
        self.assertEqual(interpreter.display_mode, "NORM2")
        self.assertIsInstance(interpreter.ans, StandaloneFractionValue)
        self.assertIsInstance(interpreter.ans, StandaloneFractionValue)
        self.assertEqual(output, ["[DISP]1⌟2", "1⌟2"])

    def test_standalone_interpreter_fraction_arithmetic(self) -> None:
        cases = {
            "1⌟2*0.3◢\n0→M": "[DISP]0.15",
            "1⌟2/0.3◢\n0→M": "[DISP]1.666666667",
            "1⌟2+0.3◢\n0→M": "[DISP]0.8",
            "1⌟2-0.3◢\n0→M": "[DISP]0.2",
            "1⌟2+1◢\n0→M": "[DISP]1⌟1⌟2",
            "sqrt(1⌟4)◢\n0→M": "[DISP]1⌟2",
            "sqrt(1⌟2)◢\n0→M": "[DISP]0.7071067812",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                _, output = self.run_standalone_expression(expression)
                self.assertEqual(output[0], expected)

    def test_fraction_separator_alias_is_supported_in_standalone_interpreter(self) -> None:
        interpreter, output = self.run_standalone_expression("1┘2")

        self.assertIsInstance(interpreter.ans, StandaloneFractionValue)
        self.assertEqual(output[-1], "1⌟2")

    def test_standalone_interpreter_keeps_fifteen_significant_digits(self) -> None:
        interpreter, _ = self.run_standalone_expression("1/3")

        self.assertEqual(interpreter.ans, Decimal("0.333333333333333"))

    def test_standalone_input_evaluates_expressions_from_queued_tokens(self) -> None:
        output: list[str] = []
        interpreter = StandaloneFX50Interpreter(stdout_sink=output.append)
        with patch("builtins.input", return_value="1⌟2 2 + 8 sqrt ( 4 )"):
            interpreter.run(
                parse_standalone_fx50("?->A:?->B:?->C:A+B+C◢\n0→M")
            )

        self.assertIsInstance(interpreter.vars["A"], StandaloneFractionValue)
        self.assertEqual(interpreter.vars["B"], Decimal("10"))
        self.assertEqual(interpreter.vars["C"], Decimal("2"))
        self.assertEqual(output[-2], "[DISP]12⌟1⌟2")

    def test_standalone_input_rejects_program_syntax(self) -> None:
        interpreter = StandaloneFX50Interpreter(
            input_provider=lambda *_: "2+8->B",
            stdout_sink=lambda _: None,
        )

        with self.assertRaisesRegex(SyntaxError, "只能包含数值表达式"):
            interpreter.run(parse_standalone_fx50("?->A"))

    def test_fraction_with_more_than_fifteen_digits_falls_back_to_decimal(self) -> None:
        interpreter, _ = self.run_expression("1234567890123456⌟2")

        self.assertIsInstance(interpreter.ans, Decimal)
        self.assertNotIsInstance(interpreter.ans, FractionValue)

    def test_inverse_superscript_cube_root_and_unicode_minus(self) -> None:
        cases = {
            "2⁻¹": "0.5",
            "³√8": "2",
            "1−2": "-1",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                _, output = self.run_expression(expression)
                self.assertEqual(output[-1], expected)

    def test_other_superscripts_and_cls_are_not_recognized(self) -> None:
        for expression in ("2⁹", "2⁴", "Cls"):
            with self.subTest(expression=expression):
                with self.assertRaises(SyntaxError):
                    self.run_expression(expression)

    def test_clear_memory_clears_all_variables_and_ans(self) -> None:
        interpreter, output = self.run_expression(
            "5→A:3⌟2→B:ClrMemory"
        )

        self.assertTrue(all(value == Decimal(0) for value in interpreter.vars.values()))
        self.assertEqual(interpreter.ans, Decimal(0))
        self.assertEqual(output[-1], "0")

    def test_intermediate_clear_memory_does_not_display_its_return_value(self) -> None:
        _, output = self.run_expression("ClrMemory:2")

        self.assertEqual(output, ["2"])

    def test_polar_coordinate_functions_do_not_print_intermediate_values(self) -> None:
        for expression in ("Pol(3,4):7", "Rec(2,0):7"):
            with self.subTest(expression=expression):
                _, output = self.run_expression(expression)
                self.assertEqual(output, ["7"])

                _, standalone_output = self.run_standalone_expression(expression)
                self.assertEqual(standalone_output, ["7"])

    def test_clear_memory_aliases_are_silent_only_outside_strict_mode(self) -> None:
        aliases = ("ClrMem", "ClearMemory", "ClearMem")
        for alias in aliases:
            with self.subTest(alias=alias):
                output: list[str] = []
                interpreter = FX50Interpreter(
                    friendly=False,
                    strict_real_calc=False,
                    stdout_sink=output.append,
                )
                interpreter.vars["A"] = Decimal(7)
                interpreter.run(parse_fx50_to_ast(alias))
                self.assertEqual(interpreter.vars["A"], Decimal(0))
                self.assertEqual(output, ["0"])

                strict_interpreter = FX50Interpreter(
                    friendly=False,
                    strict_real_calc=True,
                    stdout_sink=lambda _: None,
                )
                with self.assertRaisesRegex(RuntimeError, "不允许使用 ClrMemory 别名"):
                    strict_interpreter.run(parse_fx50_to_ast(alias))

    def test_canonical_clear_memory_is_allowed_in_strict_mode(self) -> None:
        interpreter = FX50Interpreter(
            friendly=False,
            strict_real_calc=True,
            stdout_sink=lambda _: None,
        )
        interpreter.vars["A"] = Decimal(7)

        interpreter.run(parse_fx50_to_ast("ClrMemory"))

        self.assertEqual(interpreter.vars["A"], Decimal(0))
        self.assertEqual(interpreter.ans, Decimal(0))

    def test_standalone_interpreter_supports_new_syntax_and_clear_memory(self) -> None:
        cases = {
            "2⁻¹◢\n0→M": "[DISP]0.5",
            "³√8◢\n0→M": "[DISP]2",
            "1−2◢\n0→M": "[DISP]-1",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                _, output = self.run_standalone_expression(expression)
                self.assertEqual(output[0], expected)

        interpreter, output = self.run_standalone_expression(
            "5→A:3⌟2→B:ClrMemory"
        )
        self.assertEqual(interpreter.vars["A"], Decimal(0))
        self.assertEqual(interpreter.vars["B"], Decimal(0))
        self.assertEqual(interpreter.ans, Decimal(0))
        self.assertEqual(output[-1], "0")

        _, output = self.run_standalone_expression("ClrMemory:2")
        self.assertEqual(output, ["2"])

    def test_standalone_clear_memory_aliases_follow_strict_mode(self) -> None:
        for alias in ("ClrMem", "ClearMemory", "ClearMem"):
            with self.subTest(alias=alias):
                output: list[str] = []
                interpreter = StandaloneFX50Interpreter(
                    strict_real_calc=False,
                    stdout_sink=output.append,
                )
                interpreter.vars["A"] = Decimal(7)
                interpreter.run(parse_standalone_fx50(alias))
                self.assertEqual(interpreter.vars["A"], Decimal(0))
                self.assertEqual(output, ["0"])

                strict_interpreter = StandaloneFX50Interpreter(
                    strict_real_calc=True,
                    stdout_sink=lambda _: None,
                )
                with self.assertRaisesRegex(RuntimeError, "不允许使用 ClrMemory 别名"):
                    strict_interpreter.run(parse_standalone_fx50(alias))

    def test_standalone_rejects_unsupported_superscripts_and_cls(self) -> None:
        for expression in ("2⁹", "2⁴", "Cls"):
            with self.subTest(expression=expression):
                with self.assertRaises(SyntaxError):
                    self.run_standalone_expression(expression)

    def test_adjacent_variable_names_are_implicit_multiplication(self) -> None:
        script = "2→A:3→B:4→C:5→D:5→Y\nYB◢\nABCD◢\n3AB◢\n0→M"
        _, output = self.run_expression(script)

        self.assertEqual(output, ["[DISP]15", "[DISP]120", "[DISP]18", "0"])

    def test_digits_must_precede_adjacent_variable_names(self) -> None:
        for expression in ("A3B", "BA3"):
            with self.subTest(expression=expression):
                with self.assertRaises(SyntaxError):
                    self.run_expression(expression)

    def test_standalone_adjacent_variable_names_are_implicit_multiplication(self) -> None:
        script = "2→A:3→B:4→C:5→D:5→Y\nYB◢\nABCD◢\n3AB◢\n0→M"
        _, output = self.run_standalone_expression(script)

        self.assertEqual(output, ["[DISP]15", "[DISP]120", "[DISP]18", "0"])

    def test_standalone_rejects_digits_after_adjacent_variable_names(self) -> None:
        for expression in ("A3B", "BA3"):
            with self.subTest(expression=expression):
                with self.assertRaises(SyntaxError):
                    self.run_standalone_expression(expression)


if __name__ == "__main__":
    unittest.main()
