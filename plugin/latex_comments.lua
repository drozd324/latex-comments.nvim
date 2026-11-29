-- Guard so the plugin works even when the user never calls setup():
-- the converters themselves are lazy (nothing runs until a math span exists).
if vim.g.loaded_latex_comments == 1 or vim.g.latex_comments_no_setup then
	return
end
vim.g.loaded_latex_comments = 1

require("latex_comments").setup()
