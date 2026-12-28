-- Lithos Riven Crest Neovim Configuration

-- Set leader key
vim.g.mapleader = " "
vim.g.maplocalleader = " "

-- Set encoding
vim.o.encoding = "utf-8"
vim.o.fileencoding = "utf-8"

-- Line numbers
vim.wo.number = true
vim.wo.relativenumber = true

-- Tab settings
vim.o.tabstop = 4
vim.o.shiftwidth = 4
vim.o.expandtab = true
vim.o.smartindent = true

-- Search settings
vim.o.hlsearch = true
vim.o.incsearch = true
vim.o.ignorecase = true
vim.o.smartcase = true

-- UI settings
vim.wo.wrap = false
vim.wo.cursorline = true
vim.wo.signcolumn = "yes"
vim.wo.colorcolumn = "80"

-- Disable swap and backup
vim.o.swapfile = false
vim.o.backup = false
vim.o.writebackup = false

-- Undo settings
vim.o.undofile = true
vim.o.undodir = vim.fn.stdpath("data") .. "/undo"

-- Split settings
vim.o.splitbelow = true
vim.o.splitright = true

-- Scrolloff
vim.o.scrolloff = 8
vim.o.sidescrolloff = 8

-- Mouse support
vim.o.mouse = "a"

-- Clipboard
vim.o.clipboard = "unnamedplus"

-- Completion
vim.o.completeopt = "menu,menuone,noselect"

-- Riven Crest color scheme
vim.cmd([[
  colorscheme retrobox
  
  " Custom highlights
  hi Normal guibg=#1B2733 guifg=#F6F0E4
  hi Comment guifg=#A7B0B7
  hi Constant guifg=#D9BE8C
  hi String guifg=#98A88F
  hi Number guifg=#B5837A
  hi Boolean guifg=#C65A32
  hi Function guifg=#7FA6A8
  hi Identifier guifg=#F6F0E4
  hi Keyword guifg=#C65A32
  hi Statement guifg=#C65A32
  hi PreProc guifg=#7C95A8
  hi Type guifg=#D9BE8C
  hi Special guifg=#7FA6A8
  hi Error guifg=#E08A6A guibg=#1B2733
  hi Todo guifg=#D9BE8C guibg=#1B2733 gui=bold
  
  " Line number colors
  hi LineNr guifg=#5F6A73
  hi CursorLineNr guifg=#F6F0E4 gui=bold
  
  " Status line
  hi StatusLine guibg=#5F6A73 guifg=#F6F0E4
  hi StatusLineNC guibg=#141D26 guifg=#A7B0B7
  
  " Tab line
  hi TabLine guibg=#141D26 guifg=#A7B0B7
  hi TabLineFill guibg=#141D26
  hi TabLineSel guibg=#F6F0E4 guifg=#1B2733 gui=bold
  
  " Sign column
  hi SignColumn guibg=#1B2733 guifg=#5F6A73
  
  " Visual selection
  hi Visual guibg=#F6F0E4 guifg=#1B2733
]])

-- Key mappings
local map = vim.api.nvim_set_keymap
local opts = { noremap = true, silent = true }

-- Window navigation
map("n", "<C-h>", "<C-w>h", opts)
map("n", "<C-j>", "<C-w>j", opts)
map("n", "<C-k>", "<C-w>k", opts)
map("n", "<C-l>", "<C-w>l", opts)

-- Buffer navigation
map("n", "<S-l>", ":bnext<CR>", opts)
map("n", "<S-h>", ":bprevious<CR>", opts)

-- Clear search highlight
map("n", "<leader>h", ":nohlsearch<CR>", opts)

-- Save and quit
map("n", "<leader>w", ":w<CR>", opts)
map("n", "<leader>q", ":q<CR>", opts)

-- Move lines
map("v", "J", ":m '>+1<CR>gv=gv", opts)
map("v", "K", ":m '<-2<CR>gv=gv", opts)

-- Keep cursor centered when scrolling
map("n", "<C-d>", "<C-d>zz", opts)
map("n", "<C-u>", "<C-u>zz", opts)
map("n", "n", "nzzzv", opts)
map("n", "N", "Nzzzv", opts)

-- Better paste
map("x", "<leader>p", '"_dP', opts)

-- Telescope mappings are intentionally not defined: Telescope is not part of
-- the default Lithos package set. Add them in your own config when installed.
