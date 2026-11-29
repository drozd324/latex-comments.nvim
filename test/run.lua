-- Headless tests for the Lua side. Run from the repo root:
--   nvim --headless -u NONE -l test/run.lua
local root = vim.fn.fnamemodify(debug.getinfo(1, "S").source:sub(2), ":h:h")
vim.opt.rtp:prepend(root)

local failures, checks = {}, 0

local function eq(actual, expected, what)
	checks = checks + 1
	if actual ~= expected then
		failures[#failures + 1] = string.format(
			"%s\n  expected: %q\n  actual:   %q",
			what,
			tostring(expected),
			tostring(actual)
		)
	end
end

local function ok(cond, what)
	checks = checks + 1
	if not cond then
		failures[#failures + 1] = what
	end
end

-- setup() runs from plugin/, which -l does not source
require("latex_comments").setup()

local lu = require("latex_comments")
local source = require("latex_comments.source")

-- ── converter ───────────────────────────────────────────────────────────────
eq(lu.convert("\\nu"), "ν", "convert \\nu")
eq(lu.convert("\\min(q, \\nu)"), "min(q, ν)", "convert \\min(q, \\nu)")
eq(lu.convert("\\frac{a}{b}"), "(a)/(b)", "convert \\frac")
eq(lu.convert(""), "", "convert empty")

local batch = lu.convert_batch({ "\\nu", "\\alpha", "\\dim" })
eq(#batch, 3, "convert_batch returns one result per input")
eq(batch[1], "ν", "convert_batch \\nu")
eq(batch[3], "dim", "convert_batch \\dim")

eq(lu.render_markdown("see $\\nu$ here"), "see ν here", "render_markdown inline")
eq(lu.render_markdown("$$\\frac{1}{2}$$"), "(1)/(2)", "render_markdown display")
eq(
	lu.render_markdown("no math at all"),
	"no math at all",
	"render_markdown leaves plain text alone"
)

-- leanls sends docstring math with every backslash doubled. Left alone that
-- turns "\\nu" into an escaped backslash plus "nu", which renders as a bare
-- "v" in the hover popup: Kreisteilung 6 (KrylovGrade.lean).
eq(lu.render_markdown("$\\\\nu$"), "ν", "render_markdown undoes leanls' doubled backslashes")
eq(
	lu.render_markdown("the grade $\\\\nu$ of $\\\\mathbf{b}$"),
	"the grade ν of b",
	"render_markdown handles several doubled spans on one line"
)
eq(
	lu.render_markdown("$\\\\nu$", { unescape = false }),
	"\\ν",
	"render_markdown can opt out of unescaping"
)
-- the \\(...\\) pattern used to carry a stray capture group, so any line with
-- more than one span raised "invalid pattern capture"
eq(lu.render_markdown("inline \\[\\nu\\] here"), "inline ν here", "render_markdown \\[...\\]")
eq(
	lu.render_markdown("a \\(\\nu\\) and \\(\\alpha\\)"),
	"a ν and α",
	"render_markdown two \\(...\\) spans"
)

-- ── span detection ──────────────────────────────────────────────────────────
local spans = source.spans("/-- `\\min(q, \\\\nu)`: dimension -/")
eq(#spans, 1, "one bare span in a docstring")
eq(spans[1].text, "\\min(q, \\\\nu)", "bare span keeps the escaped form")

eq(#source.spans("theorem foo : True := by"), 0, "no spans in code")

local dollar = source.spans("/-- If $\\nu > 0$ then -/")
eq(#dollar, 1, "delimited span inside a docstring")
eq(dollar[1].text, "\\nu > 0", "delimited span body")

-- prose after the formula must not be part of the span
local prose = source.spans("/-- `\\nu` is a letter -/")
eq(prose[1].text, "\\nu", "bare span stops at prose")

-- ── buffer rendering (extmarks, file untouched) ─────────────────────────────
local buf = vim.api.nvim_create_buf(false, true)
local lines = {
	"/-- `\\min(q, \\\\nu)`: dimension -/",
	"def f (n : Nat) : Nat := n",
}
vim.api.nvim_buf_set_lines(buf, 0, -1, false, lines)
vim.bo[buf].filetype = "lean"
source.render(buf, 0, #lines - 1)

local ns = vim.api.nvim_create_namespace("latex_comments_src")
local marks = vim.api.nvim_buf_get_extmarks(buf, ns, 0, -1, { details = true })
eq(#marks, 1, "one extmark per math span")
eq(marks[1][4].virt_text[1][1], "min(q, ν)", "extmark shows the rendered text")
eq(marks[1][4].conceal, "", "source is concealed")

local still = vim.api.nvim_buf_get_lines(buf, 0, -1, false)
eq(still[1], lines[1], "buffer text is never modified")

-- toggling off clears the namespace
vim.g.latex_comments_src = false
source.clear(buf)
eq(#vim.api.nvim_buf_get_extmarks(buf, ns, 0, -1, {}), 0, "clear removes extmarks")
vim.g.latex_comments_src = true

-- ── commands ────────────────────────────────────────────────────────────────
eq(vim.fn.exists(":LatexCommentsRender"), 2, ":LatexCommentsRender exists")
eq(vim.fn.exists(":LatexCommentsToggle"), 2, ":LatexCommentsToggle exists")
eq(vim.fn.exists(":LatexCommentsInsert"), 2, ":LatexCommentsInsert exists")

-- ── report ──────────────────────────────────────────────────────────────────
if #failures > 0 then
	print(string.format("FAILED %d/%d", #failures, checks))
	for _, f in ipairs(failures) do
		print("  - " .. f)
	end
	vim.cmd("cq")
end
print(string.format("OK %d checks", checks))
vim.cmd("qa!")
