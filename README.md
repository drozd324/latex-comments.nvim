# latex-comments.nvim

Display LaTeX math as Unicode inside Neovim — in buffer text and in LSP hover
popups. Nothing is ever written to the file: the conversion is display-only,
via extmarks, so `:w` still saves your original LaTeX.

Designed around Lean 4 docstrings (which write math as `\min(q, \nu)`, escaped
as `\\nu` in the file, usually without `$` delimiters), but it renders ordinary
`$...$` / `$$...$$` math in any filetype you list.

```
/-- `\min(q, \\nu)`: the dimension is `\min(q, \nu)`. -/
```
is displayed as
```
/-- `min(q, ν)`: the dimension is `min(q, ν)`. -/
```

## Requirements

- Neovim ≥ 0.10
- `python3` on `PATH` (stdlib only, no packages to install)

## Installation

lazy.nvim:

```lua
{
  "drozd324/latex-comments.nvim",
  ft = { "lean" },      -- or lazy = false to render every configured filetype
  opts = {},
}
```

Without `opts` you still get the defaults from `plugin/latex_comments.lua`.
To pass options while staying lazy, use `opts = { ... }` (lazy.nvim calls
`setup()` for you) or `init`/`config` as usual.

## Configuration

```lua
require("latex_comments").setup({
  -- filetypes that get the in-buffer renderer
  filetypes = { "lean" },
  -- render `$...$` / `\(...\)` in LSP hover popups for these filetypes too
  hover = true,
  -- interpreter used for the converter
  python = "python3",
})
```

`filetypes = "all"` enables the source renderer everywhere.

## Commands

| Command | Effect |
| --- | --- |
| `:LatexCommentsRender` | (re)render the current buffer |
| `:LatexCommentsToggle` | turn the in-buffer renderer on/off |
| `:LatexComments {latex}` | convert a snippet, put it in the unnamed register |
| `:LatexCommentsInsert {latex}` | insert the converted snippet after the cursor |

`vim.g.latex_comments_src = false` disables the in-buffer renderer globally,
and `vim.g.latex_comments_no_setup = true` skips the automatic `setup()`.

## API

```lua
local lu = require("latex_comments")
lu.convert("\\frac{a}{b}")            -- "(a)/(b)"
lu.convert_batch({ "\\nu", "\\min" }) -- { "ν", "min" }, one python process
lu.render_markdown("see $\\nu$")      -- "see ν"
```

## How it works

- `python/latex_comments.py` is the converter (stdlib only). It is a small
  tokeniser/replacer for the common LaTeX math vocabulary: Greek letters,
  operators and relations, functions (`\min`, `\dim`, `\ker`, …), accents,
  `\frac` / `\sqrt` / `\binom`, sub/superscripts, fonts (`\mathbb`, `\mathcal`,
  `\mathfrak`), and spacing commands.
- `lua/latex_comments/source.lua` finds math spans on each line — delimited
  `$...$` anywhere, undelimited LaTeX inside doc comments — converts them in
  one batch per pass, and draws the result with `virt_text` + `conceal`.
- Conversion is debounced (300 ms) and cached, and the visible range is drawn
  on the next tick so opening a file stays fast.

## Limitations

Unicode is a single line of text, so a few things are approximations rather
than true typesetting: nested fractions flatten to `(a)/(b)`, stacked limits
become `Σᵢ₌₁ⁿ`, and letters without a Unicode sub/superscript form stay inline
(`S_{\text{eff}}` → `Sₑff`).

## License

MIT
