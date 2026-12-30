"""Secretary command line: help lists commands; SEC commands refuse without SEC_USER_AGENT."""

import subprocess
import sys

import pytest

from suits_of_armor import config
from suits_of_armor.secretary.__main__ import main


def test_help_lists_planned_commands():
    out = subprocess.run([sys.executable, "-m", "suits_of_armor.secretary", "--help"],
                         capture_output=True, text=True, check=True).stdout
    for cmd in ("search", "fetch", "locate", "log-summary"):
        assert cmd in out


@pytest.mark.parametrize("argv", [
    ["search", "merger"],
    ["fetch", "0000000001-20-000001", "https://www.sec.gov/x"],
    ["locate", "1111111", "2020-12-20"],
])
def test_sec_commands_refuse_without_user_agent(monkeypatch, capsys, argv):
    monkeypatch.delenv(config.SEC_USER_AGENT_ENV, raising=False)
    assert main(argv) == 2
    assert "SEC_USER_AGENT" in capsys.readouterr().err
