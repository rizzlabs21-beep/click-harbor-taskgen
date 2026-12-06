# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[filename with R]`
  - Error: `assert True is None`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[filename with r]`
  - Error: `assert True is None`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[long option with r substring]`
  - Error: `assert True is None`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[long option with value]`
  - Error: `assert True is None`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[no flags: inject LESS=-R]`
  - Error: `KeyError: 'LESS'`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[option terminator shields filenames]`
  - Error: `assert True is None`
- `tests/test_termui.py::test_pipepager_less_raw_mode_detection[unrelated flag]`
  - Error: `assert True is None`

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
