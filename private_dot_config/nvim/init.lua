-- Edit
vim.opt.number = true
vim.opt.autoindent = true
-- Search
vim.opt.ignorecase = true
vim.opt.smartcase = true
vim.opt.wrapscan = true
vim.opt.hlsearch = true
-- Tab
vim.opt.expandtab = true
vim.opt.tabstop = 2
vim.opt.shiftwidth = 2

vim.g.mapleader = ' '
vim.g.maplocalleader = ','

-- IME switching via macism: leave insert mode in ABC, restore the
-- previous input source (e.g. Japanese) when re-entering insert mode.
if vim.fn.executable('macism') == 1 then
  local abc = 'com.apple.keylayout.ABC'
  local saved_input_source = nil
  local group = vim.api.nvim_create_augroup('MacismIME', { clear = true })
  vim.api.nvim_create_autocmd('InsertLeave', {
    group = group,
    callback = function()
      local current = vim.fn.trim(vim.fn.system('macism'))
      if current ~= '' and current ~= abc then
        saved_input_source = current
      end
      vim.fn.jobstart({ 'macism', abc })
    end,
  })
  vim.api.nvim_create_autocmd('InsertEnter', {
    group = group,
    callback = function()
      if saved_input_source then
        vim.fn.jobstart({ 'macism', saved_input_source })
      end
    end,
  })
end
