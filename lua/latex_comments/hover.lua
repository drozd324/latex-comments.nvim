-- Render LaTeX math in LSP hover popups (`K`) for clients that put markdown
-- math in their docs. The float does not take focus, so any cursor movement
-- closes it, exactly like the built-in hover.

local converter = require("latex_comments.converter")

local M = {}

local function hover_text(result)
	local c = result and result.contents
	if not c then
		return nil
	end
	if type(c) == "string" then
		return c
	end
	if type(c) == "table" and c.value then
		return c.value
	end
	if type(c) == "table" then
		local parts = {}
		for _, item in ipairs(c) do
			parts[#parts + 1] = type(item) == "string" and item or (item.value or "")
		end
		return table.concat(parts, "\n\n")
	end
	return tostring(c)
end

local function find_client(buf)
	for _, c in ipairs(vim.lsp.get_clients({ bufnr = buf })) do
		if c:supports_method("textDocument/hover") then
			return c
		end
	end
	return nil
end

--- `K` for the current buffer: rendered hover, falling back to the plain
--- hover whenever there is nothing to convert.
function M.show()
	local buf = vim.api.nvim_get_current_buf()
	local client = find_client(buf)
	if not client then
		return vim.lsp.buf.hover()
	end
	local params = vim.lsp.util.make_position_params(0, client.offset_encoding)
	client:request("textDocument/hover", params, function(err, result)
		local value = (not err) and hover_text(result)
		if not value or not value:find("$", 1, true) then
			return vim.lsp.buf.hover()
		end
		local rendered = converter.render_markdown(value)
		local lines = vim.split(rendered, "\n", { plain = true })
		local width = 40
		for _, l in ipairs(lines) do
			width = math.max(width, vim.fn.strdisplaywidth(l))
		end
		width = math.min(width + 2, math.floor(vim.o.columns * 0.8))
		local height = math.min(#lines, math.floor(vim.o.lines * 0.6))
		local fbuf = vim.api.nvim_create_buf(false, true)
		vim.api.nvim_buf_set_lines(fbuf, 0, -1, false, lines)
		vim.bo[fbuf].modifiable = false
		vim.bo[fbuf].filetype = "markdown"
		-- enter = false: focus stays in the real buffer, so moving the cursor
		-- closes the float through the autocmd below
		local ok, win = pcall(vim.api.nvim_open_win, fbuf, false, {
			relative = "cursor",
			row = 1,
			col = 0,
			width = width,
			height = height,
			border = "rounded",
			style = "minimal",
		})
		if not ok then
			return vim.lsp.buf.hover()
		end
		vim.wo[win].wrap = true
		local close = function()
			pcall(vim.api.nvim_win_close, win, true)
		end
		vim.api.nvim_create_autocmd(
			{ "CursorMoved", "CursorMovedI", "InsertEnter", "BufLeave", "WinLeave" },
			{ buffer = buf, once = true, callback = close }
		)
		for _, key in ipairs({
			"q",
			"<Esc>",
			"j",
			"k",
			"h",
			"l",
			"<Up>",
			"<Down>",
			"<Left>",
			"<Right>",
			"<CR>",
			"gg",
			"G",
		}) do
			vim.keymap.set("n", key, close, { buffer = fbuf, desc = "Close hover" })
		end
	end, buf)
end

--- Attach the `K` mapping for the given buffer (idempotent).
function M.attach(buf)
	if converter.config.hover == false then
		return
	end
	vim.keymap.set("n", "K", M.show, {
		buffer = buf,
		desc = "Hover (LaTeX math rendered to Unicode)",
	})
end

return M
