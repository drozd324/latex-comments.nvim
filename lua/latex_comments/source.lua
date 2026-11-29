-- Display-only rendering of LaTeX in buffer text, using extmark virt_text.
-- The buffer content is never modified: `:w` always writes the original ASCII.

local converter = require("latex_comments.converter")

local M = {}

local ns = vim.api.nvim_create_namespace("latex_comments_src")
local timers = {}

-- Delimited math is always rendered. Bare LaTeX (Lean docstrings write math
-- without any delimiter) only inside a doc comment, so code stays readable.
local DELIMITED = {
	"%$%$(.-)%$%$",
	"%$([^$\n]-)%$",
	"%[%[.-%]%]",
	"\\%([^%]\n]-\\%)",
	"\\\\%([^\\\n]-\\\\)",
}
local DOC_OPEN = "^%s*/%-%-"
local COMMENT = "^%s*%-%-"

local MATH_TOKEN = "^[%w\\_^{}%[%]%(%)|%=%+%-%*/<>,;:.' ]+$"

local function unescape_lean(text)
	return (text:gsub("\\\\", "\\"))
end

-- The LaTeX-ish run of a docstring line starting at the first backslash, e.g.
-- "/-- `\min(q, \\nu)`: dimension" -> "\min(q, \\nu)". Every token must look
-- like math: the first prose word ends the run, so "\nu without dollars"
-- renders only "\nu".
local function bare_span(line, from)
	local s = line:find("\\", from, true)
	if not s then
		return nil
	end
	local i = s
	while i < #line do
		local c = line:sub(i + 1, i + 1)
		if c:match("[%w\\_^{}%[%]%(%)|%=%+%-%*/<>,;:.' ]") then
			i = i + 1
		else
			break
		end
	end
	local run = line:sub(s, i)
	local cut = #run
	local pos = 1
	while pos <= #run do
		local ws, we = run:find("%S+", pos)
		if not ws then
			break
		end
		if not run:sub(ws, we):match(MATH_TOKEN) then
			cut = ws - 1
			break
		end
		pos = we + 1
	end
	local text = run:sub(1, cut):gsub("[%s,;:.]+$", "")
	i = s + #text - 1
	if not text:find("\\%a") then
		return nil
	end
	return s, i, text
end

--- Spans of one line: delimited math anywhere, bare LaTeX only in a doc comment.
---@param line string
---@return { a: integer, b: integer, text: string }[]
function M.spans(line)
	local spans = {}
	local function add(a, b, text)
		if text == "" then
			return
		end
		for _, sp in ipairs(spans) do
			if a <= sp.b and b >= sp.a then
				return
			end
		end
		spans[#spans + 1] = { a = a, b = b, text = text }
	end
	for _, pat in ipairs(DELIMITED) do
		local init = 1
		while true do
			local a, b, whole = line:find(pat, init)
			if not a then
				break
			end
			local inner = whole or ""
			inner = inner:gsub("^%$+", ""):gsub("%$+$", "")
			inner = inner:gsub("^\\\\[%(%)%[%]]", ""):gsub("\\\\[%(%)%[%]]$", "")
			add(a, b, inner)
			init = b + 1
		end
	end
	if line:find(DOC_OPEN) or line:find(COMMENT) then
		local doc_end = line:find("%-/")
		local limit = doc_end and (doc_end - 1) or #line
		local a, b, text = bare_span(line, 1)
		if a and a <= limit then
			if b > limit then
				b = limit
				text = line:sub(a, b)
			end
			add(a, b, text)
		end
	end
	table.sort(spans, function(x, y)
		return x.a < y.a
	end)
	return spans
end

--- Render math in lines [first, last] (0-based, inclusive) of buf.
---@param buf integer
---@param first? integer
---@param last? integer
function M.render(buf, first, last)
	if vim.g.latex_comments_src == false then
		return
	end
	if not vim.api.nvim_buf_is_valid(buf) then
		return
	end
	local nlines = vim.api.nvim_buf_line_count(buf)
	first = math.max(first or 0, 0)
	last = math.min(last or nlines - 1, nlines - 1)
	if last < first then
		return
	end
	local found, texts = {}, {}
	for i, line in ipairs(vim.api.nvim_buf_get_lines(buf, first, last + 1, false)) do
		for _, sp in ipairs(M.spans(line)) do
			local text = unescape_lean(sp.text)
			-- no command left after unescaping: prose, not math
			if text:find("\\%a") then
				found[#found + 1] = { l = first + i - 1, a = sp.a - 1, b = sp.b }
				texts[#texts + 1] = text
			end
		end
	end
	vim.api.nvim_buf_clear_namespace(buf, ns, first, last + 1)
	if #found == 0 then
		return
	end
	local rendered = converter.convert_batch(texts)
	for i, f in ipairs(found) do
		local r = rendered[i]
		if r and r ~= "" and not r:find("$", 1, true) then
			-- extmark conceal only replaces with a single char, so hide the
			-- source and draw the rendered text inline after it
			pcall(vim.api.nvim_buf_set_extmark, buf, ns, f.l, f.a, {
				end_col = f.b,
				conceal = "",
				virt_text = { { r, "Special" } },
				virt_text_pos = "inline",
			})
		end
	end
end

--- Render the visible part of buf in every window showing it.
function M.render_visible(buf)
	for _, w in ipairs(vim.fn.win_findbuf(buf)) do
		M.render(buf, vim.fn.line("w0", w) - 1, vim.fn.line("w$", w) - 1)
	end
end

--- LAZY: paint the visible range on the next tick so the file shows up
--- immediately, then the whole buffer after a short debounce (also on typing).
function M.schedule(buf)
	if vim.g.latex_comments_src == false then
		return
	end
	vim.defer_fn(function()
		if vim.api.nvim_buf_is_valid(buf) then
			M.render_visible(buf)
		end
	end, 0)
	local t = timers[buf]
	if t then
		vim.fn.timer_stop(t)
	end
	timers[buf] = vim.fn.timer_start(300, function()
		timers[buf] = nil
		vim.schedule(function()
			if vim.api.nvim_buf_is_valid(buf) then
				M.render(buf)
			end
		end)
	end)
end

function M.stop(buf)
	local t = timers[buf]
	if t then
		vim.fn.timer_stop(t)
		timers[buf] = nil
	end
end

function M.clear(buf)
	M.stop(buf)
	if vim.api.nvim_buf_is_valid(buf) then
		vim.api.nvim_buf_clear_namespace(buf, ns, 0, -1)
	end
end

--- conceallevel is what makes the extmark conceal take effect
function M.set_conceal(buf)
	if vim.g.latex_comments_src == false or not M.enabled(buf) then
		return
	end
	for _, w in ipairs(vim.fn.win_findbuf(buf)) do
		vim.wo[w].conceallevel = math.max(vim.wo[w].conceallevel, 2)
	end
end

--- Does this buffer get the source renderer?
function M.enabled(buf)
	local fts = converter.config.filetypes or {}
	if fts == "all" then
		return true
	end
	if fts == "*" then
		return true
	end
	return vim.tbl_contains(fts, vim.bo[buf].filetype)
end

return M
