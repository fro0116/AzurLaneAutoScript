"""Tests for AppControl.app_is_running.

On a real device (Galaxy Tab S9 FE over adb) uiautomator2 kept answering
`com.YoStarJP.AzurLane` while the Android launcher was on screen and the game was closed, so
page detection exited with GamePageUnknownError instead of starting the game. The window
manager is asked as a second opinion; these tests cover the combinations.
"""
from types import SimpleNamespace

import pytest

from module.device.app_control import AppControl

GAME = 'com.YoStarJP.AzurLane'
LAUNCHER = 'com.sec.android.app.launcher'


def make_control(u2_package, adb_package=None, adb_error=None, method='MaaTouch'):
    control = object.__new__(AppControl)
    control.package = GAME
    control.config = SimpleNamespace(Emulator_ControlMethod=method)
    control.is_wsa = False
    control.app_current = lambda: u2_package
    calls = []

    def app_current_adb():
        calls.append(adb_package)
        if adb_error is not None:
            raise adb_error
        return adb_package

    control.app_current_adb = app_current_adb
    return control, calls


def test_running_when_both_agree():
    control, calls = make_control(GAME, GAME)

    assert control.app_is_running() is True
    assert calls == [GAME]


def test_not_running_when_the_launcher_has_focus():
    control, calls = make_control(GAME, LAUNCHER)

    assert control.app_is_running() is False
    assert calls == [LAUNCHER]


def test_not_running_when_uiautomator2_says_so():
    """No second opinion needed, and no adb call."""
    control, calls = make_control(LAUNCHER, GAME)

    assert control.app_is_running() is False
    assert calls == []


def test_trusts_uiautomator2_when_adb_cannot_answer():
    control, calls = make_control(GAME, adb_error=OSError("Couldn't get focused app"))

    assert control.app_is_running() is True


def test_adb_control_method_is_not_asked_twice():
    control, calls = make_control(GAME, LAUNCHER, method='ADB')

    assert control.app_is_running() is True
    assert calls == []
