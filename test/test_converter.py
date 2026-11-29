#!/usr/bin/env python3
"""Converter regression tests. Run: python3 test/test_converter.py"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "python"))

from latex_comments import latex_to_unicode  # noqa: E402


class Greek(unittest.TestCase):
    def test_nu(self):
        self.assertEqual(latex_to_unicode(r"\nu"), "ν")

    def test_all_common_greek(self):
        for cmd, want in [
            (r"\alpha", "α"), (r"\beta", "β"), (r"\Gamma", "Γ"),
            (r"\Lambda", "Λ"), (r"\Omega", "Ω"), (r"\varepsilon", "ε"),
        ]:
            self.assertEqual(latex_to_unicode(cmd), want)


class WordBoundaries(unittest.TestCase):
    def test_le_does_not_eat_left(self):
        self.assertEqual(latex_to_unicode(r"\left( x \right)"), "( x )")

    def test_in_does_not_eat_int(self):
        self.assertEqual(latex_to_unicode(r"\int_0^1"), "∫₀¹")

    def test_min_max_dim(self):
        self.assertEqual(latex_to_unicode(r"\min(q, \nu)"), "min(q, ν)")
        self.assertEqual(latex_to_unicode(r"\dim \ker A"), "dim ker A")
        self.assertEqual(latex_to_unicode(r"\max_{x}"), "maxₓ")


class Fonts(unittest.TestCase):
    def test_blackboard_holes(self):
        self.assertEqual(latex_to_unicode(r"\mathbb{R}"), "ℝ")
        self.assertEqual(latex_to_unicode(r"\mathbb{N}"), "ℕ")
        self.assertEqual(latex_to_unicode(r"\mathbb{H}"), "ℍ")
        self.assertEqual(latex_to_unicode(r"\mathbb{C}"), "ℂ")

    def test_cal_and_frak_holes(self):
        self.assertEqual(latex_to_unicode(r"\mathcal{R}"), "ℛ")
        self.assertEqual(latex_to_unicode(r"\mathfrak{g}"), "𝔤")

    def test_indicator_one(self):
        self.assertEqual(latex_to_unicode(r"\mathbb{1}_A"), "1_A")


class Fractions(unittest.TestCase):
    def test_braced(self):
        self.assertEqual(latex_to_unicode(r"\frac{a}{b}"), "(a)/(b)")
        self.assertEqual(latex_to_unicode(r"\dfrac{1}{n}"), "(1)/(n)")

    def test_inline(self):
        self.assertEqual(latex_to_unicode(r"\frac12"), "1/2")

    def test_binom_and_sqrt(self):
        self.assertEqual(latex_to_unicode(r"\binom{n}{k}"), "(n choose k)")
        self.assertEqual(latex_to_unicode(r"\sqrt{x}"), "√(x)")
        self.assertEqual(latex_to_unicode(r"\sqrt[3]{x}"), "√[3](x)")


class Scripts(unittest.TestCase):
    def test_sub_super(self):
        self.assertEqual(latex_to_unicode("x^2"), "x²")
        self.assertEqual(latex_to_unicode("a_{i+1}"), "aᵢ₊₁")
        self.assertEqual(latex_to_unicode("O_j^{(6)}"), "Oⱼ⁽⁶⁾")

    def test_greek_and_blackboard_scripts(self):
        # no superscript nu exists, so the marker is kept
        self.assertEqual(latex_to_unicode(r"x^\nu"), "x^ν")
        self.assertEqual(latex_to_unicode(r"\mathbb{R}^n"), "ℝⁿ")

    def test_multi_letter_subscript_stays_readable(self):
        self.assertEqual(latex_to_unicode(r"S_{\text{eff}}"), "Sₑff")

    def test_operator_in_superscript(self):
        self.assertEqual(latex_to_unicode(r"\mathbb{R}^{n \times n}"), "ℝⁿ×ⁿ")


class Accents(unittest.TestCase):
    def test_hat_bar_vec(self):
        self.assertEqual(latex_to_unicode(r"\hat{A}"), "A\u0302")
        self.assertEqual(latex_to_unicode(r"\vec{v}"), "v\u20d7")

    def test_overline_underline(self):
        self.assertEqual(latex_to_unicode(r"\overline{z}"), "z\u0305")


class Relations(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(latex_to_unicode(r"\le"), "≤")
        self.assertEqual(latex_to_unicode(r"\notin"), "∉")
        self.assertEqual(latex_to_unicode(r"\subseteq"), "⊆")

    def test_negated(self):
        self.assertEqual(latex_to_unicode(r"\not\equiv"), "≢")
        self.assertEqual(latex_to_unicode(r"\not\subset"), "⊄")

    def test_arrows(self):
        self.assertEqual(latex_to_unicode(r"\nrightarrow"), "↛")
        self.assertEqual(latex_to_unicode(r"\hookrightarrow"), "↪")


class Delimiters(unittest.TestCase):
    def test_vert(self):
        self.assertEqual(latex_to_unicode(r"\lVert x \rVert"), "‖ x ‖")
        self.assertEqual(latex_to_unicode(r"\|x\|"), "|x|")
        self.assertEqual(latex_to_unicode(r"\langle u, v \rangle"), "⟨ u, v ⟩")

    def test_floor_ceil(self):
        self.assertEqual(latex_to_unicode(r"\lfloor x \rfloor"), "⌊ x ⌋")


class Structural(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(latex_to_unicode(r"\int\limits_0^1"), "∫₀¹")

    def test_pmod(self):
        self.assertEqual(latex_to_unicode(r"a \pmod n"), "a (mod n)")
        self.assertEqual(latex_to_unicode(r"a \pmod{n}"), "a (mod n)")

    def test_spacing(self):
        self.assertEqual(latex_to_unicode(r"f(x)\,dx"), "f(x) dx")

    def test_escaped_braces(self):
        self.assertEqual(latex_to_unicode(r"\{x\}"), "{x}")

    def test_begin_end(self):
        self.assertEqual(
            latex_to_unicode(r"\begin{aligned} a &= b \\ c &= d \end{aligned}"),
            "a   = b\nc   = d",
        )


class Cli(unittest.TestCase):
    def test_batch_mode(self):
        cli = os.path.join(ROOT, "python", "latex_comments_cli.py")
        seps = "\x1f"
        out = subprocess.run(
            [sys.executable, cli],
            input=seps.join([r"\nu", r"\min(q, \nu)"]),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertEqual(out.split(seps), ["ν", "min(q, ν)"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
