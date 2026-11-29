-- Conversion layer: every LaTeX → Unicode conversion in the plugin goes
-- through here, so one Python process per batch and one cache for the session.

local M = {}

-- plugin root, resolved from this file: lua/latex_comments/converter.lua
local function plugin_root()
	local src = debug.getinfo(1, "S").source:sub(2)
	return vim.fn.fnamemodify(src, ":h:h:h")
end

M.root = plugin_root()
M.cli = M.root .. "/python/latex_comments_cli.py"

M.config = {
	-- python executable used to run the converter
	python = "python3",
	-- "lean" | { "lean", "markdown" } | ... filetypes getting the source renderer
	filetypes = { "lean" },
	-- render `$...$`, `\(...\)` inside LSP hover popups
	hover = true,
	-- refuse to spawn python if the stdlib import check fails once
	check_python = true,
}

local batch_sep = "\31"

-- text -> rendered text; identical inputs hit the cache (docstrings are
-- re-rendered on every keystroke, so this keeps typing cheap)
local cache = {}
local cache_size = 0
local cache_limit = 2000

local function cli_available()
	return vim.fn.filereadable(M.cli) == 1
end

local function python_ok()
	if not M.config.check_python then
		return true
	end
	M.config.check_python = false
	local ok = vim.fn.executable(M.config.python) == 1
	if not ok then
		vim.notify("latex-comments.nvim: cannot execute " .. M.config.python, vim.log.levels.WARN)
	end
	return ok
end

--- Convert one LaTeX snippet (no delimiters).
---@param text string
---@return string
function M.convert(text)
	if not text or text == "" then
		return text or ""
	end
	local hit = cache[text]
	if hit ~= nil then
		return hit
	end
	local out = M.convert_batch({ text })[1]
	cache[text] = out
	cache_size = cache_size + 1
	if cache_size > cache_limit then
		cache = {}
		cache_size = 1
		cache[text] = out
	end
	return out
end

--- Convert many snippets with a single process. Falls back to the input on
--- any failure so the buffer always shows something sensible.
---@param texts string[]
---@return string[]
function M.convert_batch(texts)
	if #texts == 0 then
		return {}
	end
	if not cli_available() or not python_ok() then
		return texts
	end
	local out = vim.fn.system({ M.config.python, M.cli }, table.concat(texts, batch_sep))
	if vim.v.shell_error ~= 0 then
		vim.notify("latex-comments.nvim: converter failed", vim.log.levels.WARN)
		return texts
	end
	local parts = vim.split(out, batch_sep, { plain = true })
	if #parts ~= #texts then
		return texts
	end
	return parts
end

--- Render every math span of a markdown-ish string (hover docs, notify).
---@param text string
---@param opts? { inline_dollars?: boolean }
---@return string
local BACKSLASH = string.char(92)

function M.render_markdown(text, opts)
	opts = opts or {}
	if opts.unescape ~= false then
		-- leanls sends docstring math with doubled backslashes ("$\\nu$"),
		-- the same escaping the source renderer undoes. Halving them here keeps
		-- "\\mathbf" from being read as an escaped backslash plus "mathbf".
		text = text:gsub("\\\\", "\\")
	end
	-- one capture per pattern: the formula body, without its delimiters
	local patterns = {
		"%$%$(.-)%$%$",
		"\\%[(.-)\\%]",
		-- a backslash is ordinary in a Lua pattern: one "\\" in source is
		-- one literal backslash, which is what "\(" is made of
		BACKSLASH .. "%((.-)" .. BACKSLASH .. "%)",
	}
	if opts.inline_dollars ~= false then
		table.insert(patterns, 2, "%$([^$\n]-)%$")
	end

	local spans = {}
	for _, pat in ipairs(patterns) do
		local init = 1
		while true do
			local a, b, body = text:find(pat, init)
			if not a then
				break
			end
			local overlap = false
			for _, sp in ipairs(spans) do
				if a <= sp.b and b >= sp.a then
					overlap = true
					break
				end
			end
			if not overlap then
				spans[#spans + 1] = { a = a, b = b, body = body }
			end
			init = b + 1
		end
	end
	if #spans == 0 then
		return text
	end

	table.sort(spans, function(x, y)
		return x.a < y.a
	end)
	local inner = {}
	for _, sp in ipairs(spans) do
		inner[#inner + 1] = sp.body
	end
	local rendered = M.convert_batch(inner)
	local out, pos = {}, 1
	for i, sp in ipairs(spans) do
		out[#out + 1] = text:sub(pos, sp.a - 1)
		out[#out + 1] = rendered[i] or sp.body
		pos = sp.b + 1
	end
	out[#out + 1] = text:sub(pos)
	return table.concat(out)
end

return M
