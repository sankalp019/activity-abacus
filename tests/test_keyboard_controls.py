"""Headless tests for the Abacus canvas keyboard controls."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import gi
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk

from abacus_window import Abacus, Bead, Rod, CURSOR


def make_bead(state, tristate=False):
    return SimpleNamespace(state=state, tristate=tristate, spr=object())


class KeyboardBeadTest(unittest.TestCase):
    def make_rod(self, lower, top=()):
        rod = Rod(list(top) + list(lower))
        rod._bead_count = 0
        rod.top_beads = len(top)
        rod.bot_beads = len(lower)
        return rod

    def test_single_lower_bead_up_and_down(self):
        upper = make_bead(0)
        active, first, second = [make_bead(n) for n in (1, 0, 0)]
        rod = self.make_rod([active, first, second], [upper])
        self.assertIs(rod.keyboard_bead(-1), first.spr)
        self.assertIs(rod.keyboard_bead(1), active.spr)

    def test_actual_rod_movement_changes_exactly_one_bead(self):
        beads = [Bead() for _ in range(3)]
        for bead in beads:
            bead.spr = Mock()
            bead.offset = 5
            bead.tristate = False
            bead.max_fade_level = 0
            bead.value = 1
        rod = self.make_rod(beads)
        rod.spr = Mock()
        rod.label = Mock()
        rod.fade = False
        rod.top_factor = 1
        for expected in (1, 2, 3):
            rod.move_bead(rod.keyboard_bead(-1), -1)
            self.assertEqual(sum(bead.state for bead in beads), expected)
        for expected in (2, 1, 0):
            rod.move_bead(rod.keyboard_bead(1), 1)
            self.assertEqual(sum(bead.state for bead in beads), expected)

    def test_at_limits_and_empty_rod(self):
        self.assertIsNone(self.make_rod([make_bead(1)]).keyboard_bead(-1))
        self.assertIsNone(self.make_rod([make_bead(0)]).keyboard_bead(1))
        self.assertIsNone(self.make_rod([]).keyboard_bead(-1))

    def test_tristate(self):
        neutral = make_bead(0, True)
        negative = make_bead(-1, True)
        rod = self.make_rod([neutral, negative])
        self.assertIs(rod.keyboard_bead(-1), neutral.spr)
        self.assertIs(rod.keyboard_bead(1), neutral.spr)
        rod = self.make_rod([negative])
        self.assertIs(rod.keyboard_bead(-1), negative.spr)
        self.assertIsNone(rod.keyboard_bead(1))

    def test_uses_rod_slice_not_shared_cache(self):
        before, lower, after = (make_bead(0) for _ in range(3))
        rod = Rod([before, lower, after])
        rod._bead_count = 1
        rod.top_beads = 0
        rod.bot_beads = 1
        self.assertIs(rod.keyboard_bead(-1), lower.spr)


class KeyboardCanvasTest(unittest.TestCase):
    def setUp(self):
        self.abacus = Abacus.__new__(Abacus)
        self.abacus.canvas = Mock()
        self.abacus.mode = Mock()
        self.abacus.mode.num_rods = 3
        self.abacus.mode.rods = [Mock() for _ in range(3)]
        self.abacus.mode.label_bar = SimpleNamespace(labels=[''])
        self.abacus.last = None
        self.abacus._keyboard_rod = None
        self.abacus.generate_label = Mock(return_value='2')
        self.abacus._process_numeric_input = Mock()

    def key(self, key, state=0):
        event = SimpleNamespace(keyval=Gdk.keyval_from_name(key),
                                state=state)
        return self.abacus._keypress_cb(self.abacus.canvas, event)

    def test_navigation_is_bounded(self):
        for _ in range(4):
            self.assertTrue(self.key('Left'))
        self.assertEqual(self.abacus._keyboard_rod, 0)
        for _ in range(4):
            self.assertTrue(self.key('Right'))
        self.assertEqual(self.abacus._keyboard_rod, 2)
        self.abacus.mode.move_bead.assert_not_called()

    def test_up_and_down_save_value_through_existing_handler(self):
        rod = self.abacus.mode.rods[2]
        sprite = object()
        rod.keyboard_bead.return_value = sprite
        self.assertTrue(self.key('Up'))
        self.assertEqual(self.abacus._keyboard_rod, 2)
        rod.keyboard_bead.assert_called_with(-1)
        self.abacus.mode.move_bead.assert_called_with(sprite, -1)
        self.abacus.mode.label.assert_called_with('2')
        self.assertTrue(self.key('Down'))
        rod.keyboard_bead.assert_called_with(1)
        self.abacus.mode.move_bead.assert_called_with(sprite, 1)

    def test_no_movement_at_limit(self):
        self.abacus.mode.rods[2].keyboard_bead.return_value = None
        self.assertTrue(self.key('Down'))
        self.abacus.mode.move_bead.assert_not_called()

    def test_number_edit_and_modifier_shortcuts_are_preserved(self):
        self.abacus.last = self.abacus.mode.label_bar
        self.abacus.last.labels[0] = '12' + CURSOR
        self.assertFalse(self.key('Up'))
        self.assertTrue(self.key('3'))
        self.abacus._process_numeric_input.assert_called_with(
            self.abacus.last, '3')
        self.abacus.last = None
        for modifier in (Gdk.ModifierType.CONTROL_MASK,
                         Gdk.ModifierType.SHIFT_MASK,
                         Gdk.ModifierType.MOD1_MASK):
            self.assertFalse(self.key('Left', modifier))
        self.assertFalse(self.key('Tab'))
        self.abacus.mode.move_bead.assert_not_called()
        self.assertIsNone(self.abacus._keyboard_rod)

    def test_selection_is_clamped_after_layout_shrinks(self):
        self.abacus._keyboard_rod = 2
        self.abacus.mode.num_rods = 1
        self.key('Right')
        self.assertEqual(self.abacus._keyboard_rod, 0)


if __name__ == '__main__':
    unittest.main()
