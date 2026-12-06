# Fix a regression in Click

`/app` contains the [Click](https://github.com/pallets/click) command-line library for Python (release 8.5.1). A recent change to the library source introduced a bug, and these tests from Click's own test suite now fail:

- `tests/test_arguments.py::test_argument_metavar_marks_optional[kwargs3-[FOO]]`
  - Error: `AssertionError: assert 'Usage: cli [OPTIONS] FOO' == 'Usage: cli [OPTIONS] [FOO]'`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[12-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[7.9-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[False-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[True-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[Yo-Error: Invalid value for '[A]...': Value must be an iterable.]`
  - Error: `assert "Error: Invalid value for '[A]...': Value must be an iterable." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Value must be an iterable.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[default10-Error: Invalid value for '[A]...': Takes 2 values but 3 were given.]`
  - Error: `assert "Error: Invalid value for '[A]...': Takes 2 values but 3 were given." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Takes 2 values but 3 were given.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[default11-Error: Invalid value for '[A]...': Takes 2 values but 0 were given.]`
  - Error: `assert "Error: Invalid value for '[A]...': Takes 2 values but 0 were given." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Takes 2 values but 0 were given.\n"`
- `tests/test_arguments.py::test_bad_defaults_for_nargs[default12-Error: Invalid value for '[A]...': Takes 2 values but 1 was given.]`
  - Error: `assert "Error: Invalid value for '[A]...': Takes 2 values but 1 was given." in "Usage: cmd [OPTIONS] A...\nTry 'cmd --help' for help.\n\nError: Invalid value for 'A...': Takes 2 values but 1 was given.\n"`
- …and 15 more test(s) with the same root cause.

Find and fix the bug in the library source under `/app/src/click/`.

Requirements:

- Make the failing tests pass without breaking any other test in the suite.
- Fix the library itself. Do not change, add or delete files under `/app/tests/`; the original tests are restored before grading.
- Keep the fix minimal and in the spirit of the existing code.

Run the tests with: `cd /app && python -m pytest tests -q`
