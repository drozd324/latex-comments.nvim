#!/usr/bin/env python3
"""CLI wrapper around latex_unicode.latex_to_unicode.

Reads LaTeX from stdin, writes Unicode plain text to stdout.
Batch mode: if the input contains the unit separator \x1f, each segment is
converted independently and results are joined with the same separator
(one process for many formulas — used by init.lua's deferred lean-docstring
renderer).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from latex_unicode import latex_to_unicode

SEP = "\x1f"
data = sys.stdin.read()
sys.stdout.write(SEP.join(latex_to_unicode(part) for part in data.split(SEP)))
