import unittest
from decimal import Decimal
from unittest.mock import patch

from interpreter import FX50Interpreter, FractionValue
from parser import parse_fx50_to_ast
from fx50_interpreter import (
    FX50Interpreter as StandaloneFX50Interpreter,
    FractionValue as StandaloneFractionValue,
    parse_fx50_to_ast as parse_standalone_fx50,
)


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

    def test_fraction_value_survives_assignment_and_arithmetic(self) -> None:
        interpreter, output = self.run_expression("3⌟2→A:A+1")

        self.assertIsInstance(interpreter.vars["A"], FractionValue)
        self.assertIsInstance(interpreter.ans, FractionValue)
        self.assertEqual(output[-1], "2⌟1⌟2")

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

    def test_standalone_interpreter_keeps_its_default_disp_output(self) -> None:
        interpreter, output = self.run_standalone_expression("1⌟2◢")

        self.assertFalse(interpreter.friendly)
        self.assertTrue(interpreter.strict_real_calc)
        self.assertTrue(interpreter.real_calc_sim)
        self.assertEqual(interpreter.display_mode, "NORM2")
        self.assertIsInstance(interpreter.ans, StandaloneFractionValue)
        self.assertEqual(output[-1], "[DISP]1⌟2")

    def test_standalone_interpreter_fraction_arithmetic(self) -> None:
        cases = {
            "1⌟2*0.3◢": "[DISP]0.15",
            "1⌟2/0.3◢": "[DISP]1.666666667",
            "1⌟2+0.3◢": "[DISP]0.8",
            "1⌟2-0.3◢": "[DISP]0.2",
            "1⌟2+1◢": "[DISP]1⌟1⌟2",
            "sqrt(1⌟4)◢": "[DISP]1⌟2",
            "sqrt(1⌟2)◢": "[DISP]0.7071067812",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                _, output = self.run_standalone_expression(expression)
                self.assertEqual(output[-1], expected)

    def test_standalone_interpreter_keeps_fifteen_significant_digits(self) -> None:
        interpreter, _ = self.run_standalone_expression("1/3")

        self.assertEqual(interpreter.ans, Decimal("0.333333333333333"))

    def test_standalone_input_evaluates_expressions_from_queued_tokens(self) -> None:
        output: list[str] = []
        interpreter = StandaloneFX50Interpreter(stdout_sink=output.append)
        with patch("builtins.input", return_value="1⌟2 2 + 8 sqrt ( 4 )"):
            interpreter.run(
                parse_standalone_fx50("?->A:?->B:?->C:A+B+C◢")
            )

        self.assertIsInstance(interpreter.vars["A"], StandaloneFractionValue)
        self.assertEqual(interpreter.vars["B"], Decimal("10"))
        self.assertEqual(interpreter.vars["C"], Decimal("2"))
        self.assertEqual(output[-1], "[DISP]12⌟1⌟2")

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


if __name__ == "__main__":
    unittest.main()
