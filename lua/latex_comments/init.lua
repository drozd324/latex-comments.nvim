-- Public surface: setup() + commands, and the wiring of the two renderers.

local converter = require("latex_comments.converter")
local source = require("latex_comments.source")

local M = {}

-- convert a LaTeX string to Unicode (no delimiters), e.g. from a mapping
---@param latex string
---@return string
M.convert = converter.convert

-- convert many strings at once (one process)
---@param texts string[]
---@return string[]
M.convert_batch = converter.convert_batch

-- render the math spans of a markdown string
---@param text string
---@return string
M.render_markdown = converter.render_markdown

local function render_current_buffer()
	local buf = vim.api.nvim_get_current_buf()
	source.render(buf)
end

local function setup_commands()
	vim.api.nvim_create_user_command("LatexCommentsRender", render_current_buffer, {
		desc = "Render LaTeX math in the current buffer (display only)",
	})
	vim.api.nvim_create_user_command("LatexCommentsToggle", function()
		vim.g.latex_comments_src = not vim.g.latex_comments_src
		if vim.g.latex_comments_src then
			render_current_buffer()
		else
			source.clear(vim.api.nvim_get_current_buf())
		end
		vim.notify("latex_comments_src = " .. tostring(vim.g.latex_comments_src))
	end, { desc = "Toggle LaTeX rendering in the current buffer" })
	vim.api.nvim_create_user_command("LatexComments", function(args)
		local out = converter.convert(args.args)
		vim.notify(out)
		vim.fn.setreg(vim.v.register, out)
	end, { nargs = 1, desc = "Convert LaTeX to Unicode (result to register)" })
	vim.api.nvim_create_user_command("LatexCommentsInsert", function(args)
		local out = converter.convert(args.args)
		vim.api.nvim_put({ out }, "c", true, true)
	end, { nargs = 1, desc = "Insert LaTeX converted to Unicode" })
end

local function setup_buffer(buf)
	if not source.enabled(buf) then
		return
	end
	source.set_conceal(buf)
	source.schedule(buf)
end

local function setup_autocmds(group)
	vim.api.nvim_create_autocmd({ "FileType", "BufWinEnter", "LspAttach", "WinNew" }, {
		group = group,
		callback = function(args)
			local buf = args.buf == 0 and vim.api.nvim_get_current_buf() or args.buf
			if not vim.api.nvim_buf_is_valid(buf) then
				return
			end
			if source.enabled(buf) then
				source.set_conceal(buf)
			end
			if args.event == "FileType" or args.event == "LspAttach" then
				require("latex_comments.hover").attach(buf)
				setup_buffer(buf)
			end
		end,
	})
	vim.api.nvim_create_autocmd({ "TextChanged", "TextChangedI", "InsertLeave", "BufReadPost" }, {
		group = group,
		callback = function(args)
			local buf = args.buf == 0 and vim.api.nvim_get_current_buf() or args.buf
			if vim.api.nvim_buf_is_valid(buf) and source.enabled(buf) then
				source.set_conceal(buf)
				source.schedule(buf)
			end
		end,
	})
	vim.api.nvim_create_autocmd("BufWipeout", {
		group = group,
		callback = function(args)
			source.stop(args.buf)
		end,
	})
end

---@param opts? table merged into the converter defaults
function M.setup(opts)
	converter.config = vim.tbl_deep_extend("force", converter.config, opts or {})
	vim.g.latex_comments_src = vim.g.latex_comments_src ~= false

	local group = vim.api.nvim_create_augroup("latex_comments_nvim", { clear = true })
	setup_commands()
	setup_autocmds(group)

	-- render buffers that are already open at setup time (lazy loading)
	for _, buf in ipairs(vim.api.nvim_list_bufs()) do
		if vim.api.nvim_buf_is_loaded(buf) then
			setup_buffer(buf)
		end
	end
end

return M
