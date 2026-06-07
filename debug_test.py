import pytest
import sys
sys.exit(pytest.main(["tests/unit/test_cli.py::test_report_command", "-v"]))
