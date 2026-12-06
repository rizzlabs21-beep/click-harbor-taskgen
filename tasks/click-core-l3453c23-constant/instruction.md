# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_options.py::test_count_default_type_help`
  - Error: `AssertionError: assert {'default': '0'} == {}`
- `tests/test_options.py::test_show_default_precedence[None-None-extra_value0-False]`
  - Error: `AssertionError: assert {'default': '1'} == {}`

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
