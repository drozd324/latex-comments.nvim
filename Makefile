NVIM ?= nvim
PYTHON ?= python3

.PHONY: test test-python test-lua lint fmt doc

test: test-python test-lua

test-python:
	$(PYTHON) test/test_converter.py

test-lua:
	$(NVIM) --headless -u NONE -l test/run.lua

lint:
	stylua --check lua/ plugin/ test/run.lua

fmt:
	stylua lua/ plugin/ test/run.lua

doc:
	$(NVIM) --headless -u NONE -c 'helptags doc' -c 'qa'
