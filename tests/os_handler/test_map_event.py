"""Tests for the OpSi map event handlers.

The reward dialogs are recognised by several assets at once, so the order of the checks in
handle_map_get_items matters: the TOTAL REWARDS dialog is also matched by GET_ITEMS_1, whose
handler clicks a safe area that leaves the dialog open.
"""
from types import SimpleNamespace

from module.combat.assets import GET_ITEMS_1
from module.os_handler.assets import AUTO_SEARCH_REWARD

from module.os_handler.map_event import MapEventHandler


def make_handler(appearing):
    """
    Build a MapEventHandler that is not in map and whose matchers only match `appearing`.
    """
    handler = object.__new__(MapEventHandler)
    handler.device = SimpleNamespace(clicks=[])
    handler.device.click = handler.device.clicks.append
    handler.is_in_map = lambda: False
    handler.appear = lambda button, **kwargs: button is appearing

    def appear_then_click(button, **kwargs):
        if button is not appearing:
            return False
        handler.device.click(button)
        return True

    handler.appear_then_click = appear_then_click
    return handler


def test_total_rewards_dialog_is_clicked_first():
    """GET_ITEMS_1 matches the same dialog but clicks CLICK_SAFE_AREA, which does nothing."""
    handler = make_handler(AUTO_SEARCH_REWARD)
    # GET_ITEMS_1 would match too, the dialog must be handled before it
    handler.appear = lambda button, **kwargs: button in (AUTO_SEARCH_REWARD, GET_ITEMS_1)

    assert handler.handle_map_get_items() is True
    assert handler.device.clicks == [AUTO_SEARCH_REWARD]


def test_get_items_band_is_still_clicked():
    from module.os_handler.assets import CLICK_SAFE_AREA

    handler = make_handler(GET_ITEMS_1)

    assert handler.handle_map_get_items() is True
    assert handler.device.clicks == [CLICK_SAFE_AREA]
