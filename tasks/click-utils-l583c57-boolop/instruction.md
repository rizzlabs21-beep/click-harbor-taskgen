# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_utils/test__detect_program_name.py::test_detect_program_name[/foo/bar/example.py-None-example.py]`
  - Error: `AssertionError: assert 'python -m None.example' == 'example.py'`
- `tests/test_utils/test__detect_program_name.py::test_detect_program_name[example--example]`
  - Error: `AssertionError: assert 'python -m example' == 'example'`
- `tests/test_utils/test__detect_program_name.py::test_detect_program_name[example-None-example]`
  - Error: `AssertionError: assert 'python -m None.example' == 'example'`
- `tests/test_utils/test__detect_program_name.py::test_detect_program_name[example.py-None-example.py]`
  - Error: `AssertionError: assert 'python -m None.example' == 'example.py'`

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
