#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#

"""The 3D model editor's undo history (gui.model_undo, review ME-02):
steps, labels, joined typing, no step for no change, redo cleared by a new
edit, the step limit, and copies that the editor cannot change."""

from spacemissionstudio.gui.model_undo import SnapshotHistory


def test_undo_and_redo_walk_the_steps_with_their_labels():
    """Two edits give two steps; undo goes back one at a time and redo
    forward again; each says what it takes back or does again."""
    history = SnapshotHistory.start({"parts": []})
    assert history.record("Add box", {"parts": ["box"]})
    assert history.record("Add cone", {"parts": ["box", "cone"]})
    assert history.undo_label() == "Add cone" and not history.can_redo()
    assert history.undo().state == {"parts": ["box"]}
    assert history.redo_label() == "Add cone"
    assert history.undo().state == {"parts": []}
    assert not history.can_undo() and history.undo() is None
    assert history.redo().state == {"parts": ["box"]}
    assert history.undo_label() == "Add box"


def test_typing_joins_one_step_until_the_group_closes():
    """Edits with the same key join one step; close_group or another key
    starts a new one; a key of None never joins."""
    history = SnapshotHistory.start({"x": 0.5})
    assert history.record("Edit x", {"x": 1.0}, key="x")
    assert not history.record("Edit x", {"x": 1.2}, key="x")
    assert not history.record("Edit x", {"x": 1.25}, key="x")
    history.close_group()
    assert history.record("Edit x", {"x": 2.0}, key="x")
    assert history.record("Edit y", {"x": 2.0, "y": 1}, key="y")
    assert history.record("Other", {"x": 2.0, "y": 2})
    assert history.record("Other", {"x": 2.0, "y": 3})
    states = [history.undo().state for _ in range(5)]
    assert states == [{"x": 2.0, "y": 2}, {"x": 2.0, "y": 1}, {"x": 2.0}, {"x": 1.25}, {"x": 0.5}]


def test_no_change_is_no_step_and_a_new_edit_clears_redo():
    """Recording the state shown is not a step; an edit after an undo
    drops what could be redone."""
    history = SnapshotHistory.start([1])
    assert not history.record("Nothing", [1])
    assert not history.can_undo()
    history.record("Two", [1, 2])
    history.undo()
    assert history.can_redo()
    history.record("Three", [1, 3])
    assert not history.can_redo()


def test_the_history_keeps_copies_and_at_most_its_limit():
    """The states are copied in and out, so changing the editor's objects
    does not change the history; the oldest steps go past the limit."""
    state = {"parts": ["box"]}
    history = SnapshotHistory.start(state, limit=3)
    state["parts"].append("cone")
    history.record("Add cone", state)
    state["parts"].append("sphere")
    restored = history.undo()
    assert restored.state == {"parts": ["box"]}
    restored.state["parts"].append("changed")
    assert history.redo().state == {"parts": ["box", "cone"]}
    for k in range(5):
        history.record(f"Edit {k}", {"k": k})
    assert sum(1 for _ in iter(history.undo, None)) == 3


def test_extra_goes_with_the_state_but_is_not_compared():
    """The selection rides with each state: it comes back on undo, and a
    change of it alone is not a step."""
    history = SnapshotHistory.start([0], extra="bus")
    assert not history.record("Select", [0], extra="panel")
    history.record("Edit", [1], extra="panel")
    assert history.undo().extra == "panel"
