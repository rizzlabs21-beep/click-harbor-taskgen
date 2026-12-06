# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_shell_completion.py::test_command`
  - Error: `AssertionError: assert ['-t', '--test', '--help'] == ['--help']`
- `tests/test_shell_completion.py::test_group_command_same_option`
  - Error: `AssertionError: assert ['-a', '--help'] == ['--help']`
- `tests/test_shell_completion.py::test_option_count`
  - Error: `AssertionError: assert ['-c', '--help'] == ['--help']`
- `tests/test_shell_completion.py::test_option_multiple`
  - Error: `AssertionError: assert '-m' in ['-f', '--help']`
- `tests/test_shell_completion.py::test_option_optional`
  - Error: `AssertionError: assert ['--name', '--flag'] == ['--flag']`

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
