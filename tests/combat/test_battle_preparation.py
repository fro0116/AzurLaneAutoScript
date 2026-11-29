"""Tests for Combat.handle_battle_preparation.

The game refuses a sortie while a ship is at condition 30 or below and shows a toast instead
of confirming, which used to end in GameTooManyClickError from clicking BATTLE_PREPARATION.
"""
from types import SimpleNamespace

import pytest

from module.combat.assets import BATTLE_PREPARATION, SORTIE_LOW_CONDITION
from module.combat.combat import Combat
from module.exception import ScriptEnd


def make_combat(appearing, clicks=None):
    """
    Build a Combat instance whose matchers only match `appearing`.
    """
    combat = object.__new__(Combat)
    delays = []
    combat.config = SimpleNamespace(task_delay=lambda **kwargs: delays.append(kwargs))
    combat.appear = lambda button, **kwargs: button is appearing

    def appear_then_click(button, **kwargs):
        if button is not appearing:
            return False
        if clicks is not None:
            clicks.append(button)
        return True

    combat.appear_then_click = appear_then_click
    return combat, delays


def test_refused_sortie_delays_the_task():
    combat, delays = make_combat(SORTIE_LOW_CONDITION)

    with pytest.raises(ScriptEnd):
        combat.handle_battle_preparation()
    assert delays == [{'minute': 30}]


def test_battle_preparation_is_clicked_without_the_toast():
    clicks = []
    combat, delays = make_combat(BATTLE_PREPARATION, clicks=clicks)

    assert combat.handle_battle_preparation() is True
    assert clicks == [BATTLE_PREPARATION]
    assert delays == []