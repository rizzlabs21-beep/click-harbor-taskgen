# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_commands.py::test_unprocessed_options`
  - Error: `assert not TypeError("int() argument must be a string, a bytes-like object or a real number, not 'list'")`
- `tests/test_defaults.py::test_multiple_flag_default`
  - Error: `assert None == ((True, False), (True,), (1, -1))`
- `tests/test_options.py::test_counting`
  - Error: `assert not TypeError("int() argument must be a string, a bytes-like object or a real number, not 'list'")`
- `tests/test_options.py::test_multiple_option_with_optional_value`
  - Error: `ValueError: unknown action 'append'`
- `tests/test_options.py::test_multiple_required`
  - Error: `assert not ValueError("unknown action 'append'")`
- `tests/test_options.py::test_nargs_tup_composite_mult`
  - Error: `assert not ValueError("unknown action 'append'")`
- `tests/test_shell_completion.py::test_option_multiple`
  - Error: `ValueError: unknown action 'append'`

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
