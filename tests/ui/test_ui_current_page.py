"""Tests for the page detection of UI.ui_get_current_page.

A game that is closed or killed while Alas waits for a page shows up either as a launcher
screen or as pure black screenshots. Both used to end in GamePageUnknownError, which stops
the scheduler instead of starting the game again, so the checks that end in
GameNotRunningError are covered here.
"""
from types import SimpleNamespace

import pytest

from module.exception import GameNotRunningError
from module.ui.ui import UI


def make_ui(monkeypatch, app_running_until=None, black_until=None):
    """
    Build a UI whose page detection never recognises a page.

    Args:
        app_running_until (int | None): Frames the game counts as running, None for always.
        black_until (int | None): Frames the screenshot is black, None for never.
    """
    state = SimpleNamespace(now=100.0, frame=0, wakes=0)
    monkeypatch.setattr('module.base.timer.time', lambda: state.now)
    ui = object.__new__(UI)

    def screenshot():
        state.now += 0.25
        state.frame += 1

    def app_is_running():
        return app_running_until is None or state.frame < app_running_until

    def is_screen_black():
        return black_until is not None and state.frame < black_until

    def wake():
        state.wakes += 1

    ui.device = SimpleNamespace(
        image=object(),
        has_cached_image=True,
        screenshot=screenshot,
        app_is_running=app_is_running,
        is_screen_black=is_screen_black,
        wake=wake,
        get_orientation=lambda: None,
    )
    ui.config = SimpleNamespace(
        Emulator_ControlMethod='ADB', Emulator_ScreenshotMethod='ADB', SERVER='jp')
    ui.ui_page_appear = lambda page, offset=(30, 30), interval=0: False
    ui.appear_then_click = lambda *args, **kwargs: False
    ui.ui_additional = lambda *args, **kwargs: False
    ui.interval_timer = {}
    return ui, state


def test_game_closed_while_waiting_raises_game_not_running(monkeypatch):
    # The game is the current app when the wait starts, then it gets closed
    ui, state = make_ui(monkeypatch, app_running_until=20)

    with pytest.raises(GameNotRunningError):
        ui.ui_get_current_page()
    assert state.frame >= 20


def test_game_running_on_unknown_page_raises_game_page_unknown(monkeypatch):
    from module.exception import GamePageUnknownError

    ui, state = make_ui(monkeypatch)

    with pytest.raises(GamePageUnknownError):
        ui.ui_get_current_page()


def test_black_screen_wakes_the_device(monkeypatch):
    from module.exception import GamePageUnknownError

    # Black for 2s, then the screen shows again but still no known page
    ui, state = make_ui(monkeypatch, black_until=8)

    with pytest.raises(GamePageUnknownError):
        ui.ui_get_current_page()
    assert state.wakes >= 1


def test_black_screen_that_does_not_clear_restarts_the_game(monkeypatch):
    ui, state = make_ui(monkeypatch, black_until=10 ** 9)

    with pytest.raises(GameNotRunningError):
        ui.ui_get_current_page()
    assert state.wakes >= 1


def make_popup_ui(appearing):
    """
    Build a UI whose ui_additional() popup matchers only match `appearing`.
    """
    ui = object.__new__(UI)
    ui._opsi_reset_fleet_preparation_click = 0
    ui.device = SimpleNamespace(clicks=[])
    ui.device.click = ui.device.clicks.append
    ui.appear_then_click = lambda *args, **kwargs: False
    ui.appear = lambda button, **kwargs: button is appearing
    return ui


def test_adaptability_optimization_is_clicked_away():
    """Shown when entering OpSi with pending adaptability upgrades, it blocks page_os."""
    from module.os_handler.assets import CLICK_SAFE_AREA, GET_ADAPTABILITY

    ui = make_popup_ui(GET_ADAPTABILITY)

    assert ui.ui_page_os_popups() is True
    assert ui.device.clicks == [CLICK_SAFE_AREA]


def test_os_popups_none_appearing():
    ui = make_popup_ui(None)

    assert ui.ui_page_os_popups() is False
    assert ui.device.clicks == []


def make_dialog_ui(appearing):
    """
    Build a UI whose matchers only see the 情報 INFORMATION dialog frame.

    Args:
        appearing (tuple): Buttons the dialog shows, its title bar and any of its popup buttons.
    """
    ui = object.__new__(UI)
    ui._opsi_reset_fleet_preparation_click = 0
    ui.device = SimpleNamespace(clicks=[])
    ui.device.click = ui.device.clicks.append
    ui.appear = lambda button, **kwargs: button in appearing

    def appear_then_click(button, **kwargs):
        if button not in appearing:
            return False
        ui.device.click(button)
        return True

    ui.appear_then_click = appear_then_click
    return ui


def test_op_si_information_dialog_is_closed():
    """Monthly reset notice, its message differs per variant but the title bar is the same."""
    from module.os_handler.assets import OS_INFO_POPUP

    ui = make_dialog_ui((OS_INFO_POPUP,))

    assert ui.ui_page_os_popups() is True
    assert ui.device.clicks == [OS_INFO_POPUP]


def test_information_dialog_that_asks_a_question_is_not_dismissed():
    """
    The campaign withdrawal confirmation is the same dialog with 戻る / 確定 buttons.

    Closing it with the X cancels the withdrawal, so the click that opened it is
    repeated until GameTooManyClickError. It must stay for handle_popup_confirm().
    """
    from module.handler.assets import POPUP_CANCEL, POPUP_CONFIRM
    from module.os_handler.assets import OS_INFO_POPUP

    for buttons in ((OS_INFO_POPUP, POPUP_CANCEL), (OS_INFO_POPUP, POPUP_CONFIRM)):
        ui = make_dialog_ui(buttons)

        assert ui.ui_page_os_popups() is False
        assert ui.device.clicks == []


def test_withdrawal_confirmation_is_confirmed():
    """ui_additional() reaches handle_popup_confirm() once the OS handler leaves the dialog."""
    from module.handler.assets import POPUP_CANCEL, POPUP_CONFIRM
    from module.os_handler.assets import OS_INFO_POPUP

    ui = make_dialog_ui((OS_INFO_POPUP, POPUP_CANCEL, POPUP_CONFIRM))

    assert ui.ui_additional() is True
    assert len(ui.device.clicks) == 1
    assert ui.device.clicks[0] is POPUP_CONFIRM


def make_ui_additional(appearing):
    """
    Build a UI whose ui_additional() only matches `appearing`.

    The battle result check runs before the other popups, so the later branches
    do not need to be stubbed.
    """
    ui = object.__new__(UI)
    ui._opsi_reset_fleet_preparation_click = 0
    ui.device = SimpleNamespace(clicks=[])
    ui.device.click = ui.device.clicks.append
    ui.ui_page_os_popups = lambda *args, **kwargs: False
    ui.ui_reconnect_popups = lambda *args, **kwargs: False

    def appear_then_click(button, **kwargs):
        if button is not appearing:
            return False
        ui.device.click(button)
        return True

    ui.appear_then_click = appear_then_click
    return ui


def test_battle_result_is_clicked_away():
    """A battle result left by a stopped task keeps page detection from starting."""
    from module.combat.assets import TOUCH_TO_CONTINUE

    ui = make_ui_additional(TOUCH_TO_CONTINUE)

    assert ui.ui_additional() is True
    assert ui.device.clicks == [TOUCH_TO_CONTINUE]


def make_reconnect_ui(appearing):
    """
    Build a UI whose asset matchers only match `appearing`.
    """
    ui = object.__new__(UI)
    ui.device = SimpleNamespace(clicks=[])
    ui.device.click = ui.device.clicks.append
    ui.appear = lambda button, **kwargs: button is appearing
    return ui


def test_reconnect_popup_is_clicked_away():
    """The game drops its connection on any page, not only inside the island."""
    from module.ui.assets import RECONNECT

    ui = make_reconnect_ui(RECONNECT)

    assert ui.ui_reconnect_popups() is True
    assert ui.device.clicks == [RECONNECT]


def test_reconnect_loading_is_waited_through():
    """The game reloads behind a LOADING screen after reconnecting."""
    from module.ui.assets import RECONNECT_LOADING

    ui = make_reconnect_ui(RECONNECT_LOADING)

    assert ui.ui_reconnect_popups() is True
    assert ui.device.clicks == []


def test_no_reconnect_popup():
    ui = make_reconnect_ui(None)

    assert ui.ui_reconnect_popups() is False
    assert ui.device.clicks == []
