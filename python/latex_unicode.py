#!/usr/bin/env python3
"""latex-unicode MCP stdio server for Vibe.

Port of the OpenCode latex-unicode.ts plugin: exposes a `render_maths` tool
that renders LaTeX math to Unicode plain text for terminal display.
Stdlib only; implements the MCP stdio transport (newline-delimited JSON-RPC).
"""
import json
import re
import sys

GREEK = {
    "\\alpha": "α", "\\beta": "β", "\\gamma": "γ", "\\delta": "δ",
    "\\epsilon": "ε", "\\varepsilon": "ε", "\\zeta": "ζ", "\\eta": "η",
    "\\theta": "θ", "\\vartheta": "ϑ", "\\iota": "ι", "\\kappa": "κ",
    "\\lambda": "λ", "\\mu": "μ", "\\nu": "ν", "\\xi": "ξ", "\\pi": "π",
    "\\rho": "ρ", "\\sigma": "σ", "\\tau": "τ", "\\upsilon": "υ",
    "\\phi": "φ", "\\varphi": "ϕ", "\\chi": "χ", "\\psi": "ψ",
    "\\omega": "ω", "\\Gamma": "Γ", "\\Delta": "Δ", "\\Theta": "Θ",
    "\\Lambda": "Λ", "\\Xi": "Ξ", "\\Pi": "Π", "\\Sigma": "Σ",
    "\\Phi": "Φ", "\\Psi": "Ψ", "\\Omega": "Ω",
}

SUP_MAP = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵",
    "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻",
    "=": "⁼", "(": "⁽", ")": "⁾", "n": "ⁿ", "i": "ⁱ", " ": "",
}
SUB_MAP = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅",
    "6": "₆", "7": "₇", "8": "₈", "9": "₉", "+": "₊", "-": "₋",
    "=": "₌", "(": "₍", ")": "₎", " ": "", "a": "ₐ", "e": "ₑ", "i": "ᵢ",
    "o": "ₒ", "u": "ᵤ", "n": "ₙ", "x": "ₓ",
}

# Full letter super/subscripts (resolved by Unicode name, not hand-typed codepoints)
import unicodedata as _ud

def _lookup_letters(prefixes, letters):
    m = {}
    for c in letters:
        for pre in prefixes:
            try:
                m[c] = _ud.lookup(pre + c)
                break
            except KeyError:
                continue
    return m

_SUP_LOWER = _lookup_letters(
    ("MODIFIER LETTER SMALL ", "SUPERSCRIPT LATIN SMALL LETTER "),
    "abcdefghijklmnopqrstuvwxyz",
)
_SUP_UPPER = _lookup_letters(("MODIFIER LETTER CAPITAL ",), "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_SUB_LOWER = _lookup_letters(
    ("SUBSCRIPT LATIN SMALL LETTER ", "LATIN SUBSCRIPT SMALL LETTER "),
    "aehijklmnoprtuvx",
)
_SUB_UPPER = _lookup_letters(("SUBSCRIPT CAPITAL ",), "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
SUP_MAP.update(_SUP_LOWER)
SUP_MAP.update(_SUP_UPPER)
SUB_MAP.update(_SUB_LOWER)
SUB_MAP.update(_SUB_UPPER)
SUB_MAP.update({"β": "ᵦ", "γ": "ᵧ", "ρ": "ᵨ", "φ": "ᵩ", "χ": "ᵪ"})
SUP_MAP["|"] = "|"
SUB_MAP["|"] = "|"
# operators have no superscript form: keep them as-is (R^{n \times n} -> ℝⁿ×ⁿ)
for _c in "×·±∓≤≥≠≈→←⇒⇔∈∉⊆⊂∪∩⊗⊕∘∗":
    SUP_MAP[_c] = _c
    SUB_MAP[_c] = _c

# Unary / binary operators, functions and spacing commands. Longest names are
# applied first so \min never leaks out as "min" and \in never eats \int.
OPS = {
    # functions with an upright (not italic) name
    "\\arccos": "arccos", "\\arcsin": "arcsin", "\\arctan": "arctan",
    "\\argmax": "argmax", "\\argmin": "argmin", "\\sinh": "sinh",
    "\\cosh": "cosh", "\\tanh": "tanh", "\\coth": "coth", "\\sin": "sin",
    "\\cos": "cos", "\\tan": "tan", "\\cot": "cot", "\\sec": "sec",
    "\\csc": "csc", "\\exp": "exp", "\\log": "log", "\\ln": "ln", "\\lg": "lg",
    "\\limsup": "lim sup", "\\liminf": "lim inf", "\\lim": "lim",
    "\\sup": "sup", "\\inf": "inf", "\\max": "max", "\\min": "min",
    "\\dim": "dim", "\\ker": "ker", "\\det": "det", "\\gcd": "gcd",
    "\\deg": "deg", "\\hom": "hom", "\\End": "End", "\\Aut": "Aut",
    "\\rank": "rank", "\\tr": "tr", "\\Var": "Var", "\\Cov": "Cov",
    "\\Pr": "Pr", "\\sgn": "sgn", "\\arg": "arg", "\\mod": "mod", "\\bmod": "mod",
    # calligraphic / blackboard capitals (`\R`, `\N`, `\C`)
    "\\R": "ℝ", "\\N": "ℕ", "\\Z": "ℤ", "\\Q": "ℚ", "\\C": "ℂ", "\\PP": "ℙ",
    # operators and relations
    "\\leqslant": "≤", "\\geqslant": "≥", "\\subseteq": "⊆", "\\supseteq": "⊇",
    "\\nsubseteq": "⊈", "\\nsupseteq": "⊉", "\\sqsubseteq": "⊑",
    "\\sqsupseteq": "⊒", "\\subset": "⊂", "\\supset": "⊃", "\\notin": "∉",
    "\\sqcup": "⊔", "\\sqcap": "⊓", "\\uplus": "⊎",
    "\\xrightarrow": "→", "\\xleftarrow": "←", "\\longrightarrow": "⟶",
    "\\longleftarrow": "⟵", "\\Longrightarrow": "⟹", "\\Longleftarrow": "⟸",
    "\\Rightarrow": "⇒", "\\Leftarrow": "⇐", "\\leftrightarrow": "↔",
    "\\Leftrightarrow": "⇔", "\\implies": "⇒", "\\impliedby": "⇐",
    "\\iff": "⇔", "\\longrightarrow": "⟶", "\\hookrightarrow": "↪",
    "\\nearrow": "↗", "\\searrow": "↘", "\\uparrow": "↑", "\\downarrow": "↓",
    "\\forall": "∀", "\\exists": "∃", "\\nexists": "∄", "\\emptyset": "∅",
    "\\varnothing": "∅", "\\langle": "⟨", "\\rangle": "⟩", "\\lvert": "|",
    "\\rvert": "|", "\\lVert": "‖", "\\rVert": "‖", "\\vert": "|",
    "\\Vert": "‖", "\\lfloor": "⌊", "\\rfloor": "⌋", "\\lceil": "⌈",
    "\\rceil": "⌉", "\\top": "⊤", "\\bot": "⊥", "\\aleph": "ℵ",
    "\\ocomplement": "ᶜ", "\\ell": "ℓ", "\\hbar": "ℏ", "\\Re": "ℜ", "\\Im": "ℑ",
    # big operators
    "\\bigsqcup": "⨆", "\\bigsqcap": "⨅", "\\coprod": "∐", "\\iint": "∬",
    "\\iiint": "∭", "\\bigcap": "⋂", "\\bigcup": "⋃", "\\bigoplus": "⨁",
    "\\bigotimes": "⨂", "\\bigodot": "⨀", "\\prod": "∏", "\\sum": "Σ",
    "\\oint": "∮", "\\int": "∫",
    # arrows / symbols that clash with the relation pass
    "\\mapsto": "↦", "\\longmapsto": "⟼", "\\to": "→", "\\rightarrow": "→",
    "\\leftarrow": "←", "\\otimes": "⊗", "\\oplus": "⊕", "\\ominus": "⊖",
    "\\odot": "⊙", "\\partial": "∂", "\\nabla": "∇", "\\infty": "∞",
    "\\pm": "±", "\\mp": "∓", "\\times": "×", "\\div": "÷", "\\cdot": "·",
    "\\cdots": "⋯", "\\ldots": "…", "\\dots": "…", "\\vdots": "⋮", "\\ddots": "⋱",
    "\\approx": "≈", "\\simeq": "≃", "\\sim": "∼", "\\cong": "≅", "\\equiv": "≡",
    "\\propto": "∝", "\\perp": "⟂", "\\parallel": "∥", "\\mid": "∣",
    "\\not=": "≠", "\\neq": "≠", "\\ne": "≠", "\\le": "≤", "\\ge": "≥",
    "\\leq": "≤", "\\geq": "≥", "\\ll": "≪", "\\gg": "≫", "\\circ": "∘",
    "\\bullet": "∙", "\\ast": "∗", "\\star": "⋆", "\\dagger": "†",
    "\\ddagger": "‡", "\\neg": "¬", "\\lnot": "¬", "\\land": "∧", "\\lor": "∨",
    "\\wedge": "∧", "\\vee": "∨", "\\models": "⊨", "\\vdash": "⊢", "\\dashv": "⊣",
    "\\doteq": "≐", "\\setminus": "∖", "\\cup": "∪", "\\cap": "∩",
    "\\in": "∈", "\\ni": "∋", "\\cong": "≅",
    # delimiters that carry their own name (no \\left/\\right needed)
    "\\lVert": "‖", "\\rVert": "‖", "\\lvert": "|", "\\rvert": "|",
    "\\lfloor": "⌊", "\\rfloor": "⌋", "\\lceil": "⌈", "\\rceil": "⌉",
    "\\lgroup": "⟮", "\\rgroup": "⟯", "\\lmoustache": "⎰", "\\rmoustache": "⎱",
    "\\ulcorner": "⌜", "\\urcorner": "⌝", "\\llcorner": "⌞", "\\lrcorner": "⌟",
    "\\ulcorner": "⌜",
    # more relations / arrows
    "\\nrightarrow": "↛", "\\nleftarrow": "↚", "\\nRightarrow": "⇏",
    "\\nLeftarrow": "⇍", "\\nleftrightarrow": "↮", "\\leftrightarrows": "⇆",
    "\\rightleftarrows": "⇄", "\\rightrightarrows": "⇉", "\\leftleftarrows": "⇇",
    "\\hookleftarrow": "↩", "\\hookrightarrow": "↪", "\\twoheadrightarrow": "↠",
    "\\twoheadleftarrow": "↞", "\\rightsquigarrow": "⇝", "\\leadsto": "⇝",
    "\\upharpoonright": "↾", "\\upharpoonleft": "↿",
    "\\downharpoonright": "⇂", "\\downharpoonleft": "⇃",
    "\\rightharpoonup": "⇀", "\\rightharpoondown": "⇁",
    "\\leftharpoonup": "↼", "\\leftharpoondown": "↽",
    "\\curvearrowright": "↷", "\\curvearrowleft": "↶",
    "\\circlearrowright": "↻", "\\circlearrowleft": "↺",
    "\\rightrightarrows": "⇉", "\\shortmid": "∣", "\\shortparallel": "∥",
    "\\nmid": "∤", "\\nparallel": "∦", "\\nleq": "≰", "\\ngeq": "≱",
    "\\ncong": "≇", "\\nsim": "≁", "\\napprox": "≉",
    "\\prec": "≺", "\\succ": "≻", "\\preceq": "≼", "\\succeq": "≽",
    "\\precsim": "≾", "\\succsim": "≿", "\\asymp": "≍", "\\bowtie": "⋈",
    "\\smile": "⌣", "\\frown": "⌢", "\\triangleq": "≜", "\\eqsim": "≂",
    "\\lll": "⋘", "\\ggg": "⋙", "\\subsetneq": "⊊", "\\supsetneq": "⊋",
    "\\sqsubset": "⊏", "\\sqsupset": "⊐", "\\lesssim": "≲", "\\gtrsim": "≳",
    "\\lessapprox": "⪅", "\\gtrapprox": "⪆", "\\curlyeqprec": "⋞",
    "\\smallsetminus": "∖", "\\backslash": "∖", "\\amalg": "⨿",
    "\\wr": "≀", "\\diamond": "⋄", "\\bigtriangleup": "△",
    "\\bigtriangledown": "▽", "\\triangleleft": "◁", "\\triangleright": "▷",
    "\\oplus": "⊕", "\\uplus": "⊎", "\\intercal": "⊺",
    "\\beth": "ℶ", "\\gimel": "ℷ", "\\daleth": "ℸ", "\\aleph": "ℵ",
    "\\hbar": "ℏ", "\\hslash": "ℏ", "\\imath": "ı", "\\jmath": "ȷ",
    "\\wp": "℘", "\\mho": "℧", "\\angle": "∠", "\\measuredangle": "∡",
    "\\sphericalangle": "∢", "\\nexists": "∄", "\\complement": "∁",
    "\\S": "§", "\\P": "¶", "\\copyright": "©", "\\pounds": "£",
    "\\dag": "†", "\\ddag": "‡", "\\textbackslash": "\\",
    "\\iint": "∬", "\\iiint": "∭", "\\idotsint": "∫⋯∫",
    "\\Box": "□", "\\blacksquare": "■", "\\lozenge": "◊",
    "\\bigstar": "★", "\\ast": "∗",
    # punctuation / misc
    "\\colon": ":", "\\coloneqq": ":=", "\\choose": " choose",
    "\\iff": "⇔", "\\therefore": "∴", "\\because": "∵", "\\square": "□",
    "\\checkmark": "✓", "\\cdotp": "·", "\\bullet": "∙",
    # spacing / line breaking
    "\\quad": "  ", "\\qquad": "    ", "\\enspace": " ", "\\thinspace": " ",
    "\\,": " ", "\\;": " ", "\\:": " ", "\\!": "", "\\ ": " ", "~": " ",
    "\\{": "{", "\\}": "}",
}

# Control symbols (backslash + one non-letter) that are just escaped literals:
# \{ \} \% \$ \# \& \_ must survive the brace/underscore cleanup.
_ESCAPES = {"\\{": "{", "\\}": "}", "\\%": "%", "\\$": "$", "\\#": "#",
            "\\&": "&", "\\_": "_", "\\|": "|"}

_WORDS = {}
_WORDS.update(GREEK)
_WORDS.update(OPS)
# Letter-named commands only: the control symbols (\,, \;, \{ ...) belong to
# the spacing / escape passes, and key "~" would add an empty alternative.
_words_re = re.compile(
    r"\\("
    + "|".join(
        re.escape(k[1:])
        for k in sorted(_WORDS, key=lambda k: -len(k))
        if k[1:].isalpha()
    )
    + r")(?![A-Za-z])"
)

_FENCES = re.compile(r"\\[()\[\]]")

# Script / double-struck / fraktur font maps (programmatic, with Unicode holes).
# `holes` is keyed by LETTER, not by the codepoint it would have occupied:
# \mathbb{R} must give ℝ and \mathbb{N} must give ℕ, not both ℝ.
def _font(base, holes, lower_base=None):
    m = {}
    for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        m[c] = holes.get(c) or chr(base + i)
    if lower_base is not None:
        for i, c in enumerate("abcdefghijklmnopqrstuvwxyz"):
            m[c] = chr(lower_base + i)
    return m

CAL = _font(0x1D49C, {"B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ",
                      "I": "ℐ", "L": "ℒ", "M": "ℳ", "R": "ℛ"}, 0x1D4B6)
BB = _font(0x1D538, {"C": "ℂ", "H": "ℍ", "N": "ℕ", "P": "ℙ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ"}, 0x1D552)
FRK = _font(0x1D504, {"C": "ℭ", "H": "ℌ", "I": "ℑ", "R": "ℜ", "Z": "ℨ"})
# Lowercase fraktur has holes too (𝔞..𝔷 is not contiguous), so resolve each
# letter by its Unicode name rather than adding an offset.
for _i, _c in enumerate("abcdefghijklmnopqrstuvwxyz"):
    try:
        FRK[_c] = _ud.lookup("MATHEMATICAL FRAKTUR SMALL " + _c.upper())
    except KeyError:
        pass


def latex_to_unicode(src: str) -> str:
    s = src

    # Escaped literals (\{ \% \$ \# \& \_) must not be touched by the
    # brace / subscript cleanup below, so hide them first.
    for k, v in _ESCAPES.items():
        s = s.replace(k, "\x01" + str(ord(v)) + "\x02")

    # Commands that only decorate their neighbour must go before the word
    # pass and before \mathrm protection, which would swallow their braces.
    s = re.sub(r"\\[nt]?o?limits(?![A-Za-z])", "", s)
    s = re.sub(r"\\pmod\s*\{([^{}]*)\}", r"(mod \1)", s)
    s = re.sub(r"\\pmod\s+([A-Za-z0-9]+)", r"(mod \1)", s)
    s = re.sub(r"\\bmod\b|\\mod\b", "mod", s)
    s = re.sub(r"\\(?:substack|boxed)\s*\{([^{}]*)\}", r"\1", s)

    # \mathrm{...} keeps letters upright: protect the words so a following
    # subscript is not swallowed (x_{\mathrm{e}}, \mathrm{d}^2x).
    s = re.sub(
        r"\\(?:mathrm|operatorname\*?|mathop|mathbf|mathit|mathsf|mathtt|text)\s*\{([^{}]*)\}",
        lambda m: "\x03" + m.group(1) + "\x04",
        s,
    )

    # Greek + operators / functions / relations: one boundary-aware pass,
    # longest name first, so \le never eats the start of \left / \leqslant
    # and \in never eats \int.
    # Structured commands first: the generic word pass below would strip
    # their backslash (\\begin{aligned} -> "beginaligned").
    s = re.sub(r"\\begin\{[^}]*\}|\\end\{[^}]*\}", "", s)
    s = re.sub(r"\\binom\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1 choose \2)", s)

    s = _words_re.sub(lambda m: _WORDS.get("\\" + m.group(1), m.group(1)), s)

    s = re.sub(r"\\(?:left|right|big[lrm]?|Big[lrm]?|bigg[lrm]?)\b", "", s)
    s = re.sub(r"\\left[.()\[\]|]", "", s)
    s = re.sub(r"\\right[.()\[\]|]", "", s)
    s = _FENCES.sub("", s)

    # Accents: the combining character is applied to the next single symbol.
    # \overline / \underline get their own Unicode span character.
    s = re.sub(r"\\overline\s*\{([^{}]*)\}", lambda m: "".join(c + "\u0305" for c in m.group(1)), s)
    s = re.sub(r"\\underline\s*\{([^{}]*)\}", lambda m: "".join(c + "\u0332" for c in m.group(1)), s)
    for cmd, comb in ((r"\hat", "\u0302"), (r"\widehat", "\u0302"), (r"\bar", "\u0304"),
                      (r"\tilde", "\u0303"), (r"\widetilde", "\u0303"),
                      (r"\vec", "\u20d7"), (r"\dot", "\u0307"), (r"\ddot", "\u0308"),
                      (r"\check", "\u030c"), (r"\breve", "\u0306"), (r"\acute", "\u0301"),
                      (r"\grave", "\u0300"), (r"\mathring", "\u030a")):
        s = re.sub(re.escape(cmd) + r"\s*\{([^{}])\}", lambda m, c=comb: m.group(1) + c, s)
        s = re.sub(re.escape(cmd) + r"\s*([A-Za-z])", lambda m, c=comb: m.group(1) + c, s)


    s = re.sub(r"\\mathbf\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\boldsymbol\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\mathcal\{([^}]*)\}", lambda m: "".join(CAL.get(c, c) for c in m.group(1)), s)
    s = re.sub(r"\\mathbb\{([^}]*)\}", lambda m: "".join(BB.get(c, c) for c in m.group(1)), s)
    s = re.sub(r"\\mathfrak\{([^}]*)\}", lambda m: "".join(FRK.get(c, c) for c in m.group(1)), s)
    # \mathbb{1} is the indicator, not a double-struck digit
    s = s.replace("\\mathbb{1}", "\x051\x06")
    s = re.sub(r"\\text\{([^}]*)\}", r"\1", s)

    s = s.replace("\x051\x06", "1")

    # \not<relation> negates the relation; unmapped relations become plain
    # words first so \not\equiv still finds "≡"
    s = re.sub(r"\\not\s*([^\s{])", lambda m: {
        "=": "≠", "<": "≮", ">": "≯", "≡": "≢", "≈": "≉", "∈": "∉",
        "∋": "∌", "⊂": "⊄", "⊃": "⊅", "⊆": "⊈", "⊇": "⊉", "∣": "∤",
        "∥": "∦", "∼": "≁", "≅": "≇", "≤": "≰", "≥": "≱",
    }.get(m.group(1), m.group(1)), s)

    # Fractions: \frac{a}{b} -> (a)/(b); run twice for nested fracs
    s = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
    s = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
    # Inline \frac12 -> 1/2 and \frac ab -> a/b (bare single tokens)
    s = re.sub(r"\\[dt]?frac(\d)(\d)", r"\1/\2", s)
    s = re.sub(r"\\[dt]?frac\s*([A-Za-z0-9])\s+([A-Za-z0-9])(?![A-Za-z0-9])", r"\1/\2", s)
    s = re.sub(r"\\[dt]?frac\s*([A-Za-z0-9])(?![A-Za-z0-9{])", r"\1", s)

    # sqrt, boxed
    s = re.sub(r"\\sqrt\s*\[([^\]]*)\]\s*\{([^{}]*)\}", r"√[\1](\2)", s)
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", s)

    # Subscript / superscript. Mapped through the raiser/lowerer lambdas so
    # every Greek letter, operator and already-converted symbol also works
    # (ν², ℝⁿ, a_{i+1}, x^{\top}).
    def _up(chunk):
        out = []
        for c in chunk:
            r = SUP_MAP.get(c)
            if r is None:
                out.append("^(" + c + ")")
            else:
                out.append(r)
        return "".join(out)

    def _down(chunk):
        out = []
        for c in chunk:
            r = SUB_MAP.get(c)
            if r is None:
                out.append("_(" + c + ")")
            else:
                out.append(r)
        return "".join(out)

    def _script(chunk, pick, marker):
        """A chunk of one character that has no Unicode raise/lower form keeps
        the marker so the reader still sees the exponent (`x^\nu` -> `x^ν`,
        there is no superscript nu). Multi-character chunks drop it: those are
        usually words (S_{\\text{eff}} -> Sₑff) where the marker is noise."""
        chars = list(chunk)
        if not chars:
            return ""
        if len(chars) == 1:
            mapped = pick(chars[0])
            return mapped if mapped is not None else marker + chars[0]
        return "".join(pick(c) if pick(c) is not None else c for c in chars)

    # ^ and _ take one brace group, one already-converted symbol (x^\nu is
    # x^ν by now) or one ASCII character
    arg_syms = {c for c in list(SUP_MAP) + list(SUB_MAP)}
    # single symbols that only exist as converted output (\nu is "ν" by now)
    arg_syms |= {v for v in list(GREEK.values()) + list(OPS.values()) if len(v) == 1}
    sym = "|".join(sorted(map(re.escape, arg_syms), key=len, reverse=True))
    s = re.sub(r"\^\{([^{}]*)\}", lambda m: _script(m.group(1), SUP_MAP.get, "^"), s)
    s = re.sub(r"\^([A-Za-z0-9]|" + sym + r")",
               lambda m: _script(m.group(1), SUP_MAP.get, "^"), s)
    s = re.sub(r"_\{([^{}]*)\}", lambda m: _script(m.group(1), SUB_MAP.get, "_"), s)
    s = re.sub(r"_([A-Za-z0-9]|" + sym + r")",
               lambda m: _script(m.group(1), SUB_MAP.get, "_"), s)

    # Clean up braces, collapse whitespace
    s = re.sub(r"[{}]", "", s)
    s = re.sub(r"\\(?:quad|qquad)\b", " ", s)
    s = re.sub(r"\\[,;:]", " ", s)
    s = re.sub(r"\\!", "", s)
    s = s.replace("~", " ")
    s = re.sub(r"\s+", " ", s)

    # alignment, line breaks
    s = s.replace("&", "  ")
    s = s.replace("\\\\", "\n")
    s = "\n".join(line.strip() for line in s.split("\n"))

    # restore protected upright words / escaped literals
    s = s.replace("\x03", "").replace("\x04", "")
    s = re.sub(r"\x01(\d+)\x02", lambda m: chr(int(m.group(1))), s)

    return s.strip()


TOOLS = [
    {
        "name": "render_maths",
        "description": (
            "Render LaTeX math to Unicode for terminal display (like Lean "
            "pretty printer). Input is raw LaTeX without fences. Returns "
            "Unicode approximation. Use this when user asks to see math "
            "rendered."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "latex": {
                    "type": "string",
                    "description": "Raw LaTeX string, e.g. \\frac{a}{b} or S_{\\text{eff}} = ...",
                }
            },
            "required": ["latex"],
        },
    }
]


def handle(msg):
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "latex-unicode", "version": "1.0.0"},
            },
        }
    if method == "notifications/initialized" or method is None:
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name == "render_maths":
            latex = str(args.get("latex", ""))
            try:
                uni = latex_to_unicode(latex)
                text = "LaTeX: %s\nUnicode: %s" % (latex, uni)
            except Exception as exc:  # pragma: no cover
                return {
                    "jsonrpc": "2.0",
                    "id": mid,
                    "result": {
                        "content": [{"type": "text", "text": "render_maths error: %s" % exc}],
                        "isError": True,
                    },
                }
            return {
                "jsonrpc": "2.0",
                "id": mid,
                "result": {"content": [{"type": "text", "text": text}]},
            }
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32602, "message": "unknown tool: %s" % name},
        }
    if mid is not None:
        return {
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32601, "message": "method not found: %s" % method},
        }
    return None


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if not isinstance(msg, dict):
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
