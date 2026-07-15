-- Lithos Cyberpunk Neovim Configuration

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

-- Cyberpunk color scheme
vim.cmd([[
  colorscheme retrobox
  
  " Custom highlights
  hi Normal guibg=#0a0a0a guifg=#e0e0e0
  hi Comment guifg=#6c7086
  hi Constant guifg=#00d9ff
  hi String guifg=#00ff88
  hi Number guifg=#ff00ff
  hi Boolean guifg=#ff0055
  hi Function guifg=#00d9ff
  hi Identifier guifg=#e0e0e0
  hi Keyword guifg=#ff00ff
  hi Statement guifg=#ff00ff
  hi PreProc guifg=#00d9ff
  hi Type guifg=#ffff00
  hi Special guifg=#00ffff
  hi Error guifg=#ff0055 guibg=#0a0a0a
  hi Todo guifg=#ffff00 guibg=#0a0a0a gui=bold
  
  " Line number colors
  hi LineNr guifg=#333333
  hi CursorLineNr guifg=#00d9ff gui=bold
  
  " Status line
  hi StatusLine guibg=#1a1a2e guifg=#00d9ff
  hi StatusLineNC guibg=#1a1a2e guifg=#6c7086
  
  " Tab line
  hi TabLine guibg=#1a1a2e guifg=#6c7086
  hi TabLineFill guibg=#1a1a2e
  hi TabLineSel guibg=#00d9ff guifg=#0a0a0a gui=bold
  
  " Sign column
  hi SignColumn guibg=#0a0a0a guifg=#333333
  
  " Visual selection
  hi Visual guibg=#00d9ff guifg=#0a0a0a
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
map("n", "<leader>", ":nohlsearch<CR>", opts)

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

-- Telescope (if installed)
map("n", "<leader>ff", ":Telescope find_files<CR>", opts)
map("n", "<leader>fg", ":Telescope live_grep<CR>", opts)
map("n", "<leader>fb", ":Telescope buffers<CR>", opts)
map("n", "<leader>fh", ":Telescope help_tags<CR>", opts)
