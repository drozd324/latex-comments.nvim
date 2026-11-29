-- Guard so the plugin works even when the user never calls setup():
-- the converters themselves are lazy (nothing runs until a math span exists).
if vim.g.loaded_latex_unicode == 1 or vim.g.latex_unicode_no_setup then
	return
end
vim.g.loaded_latex_unicode = 1

require("latex_unicode").setup()
