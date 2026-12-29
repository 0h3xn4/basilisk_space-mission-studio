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

"""DataTable (UI overhaul M6b): a QTableView over a model with the table
rules -- numbers right-aligned in the numeric font, TSV copy, a column
menu, group rows across the table, a row filter, sorting by value and an
empty state with its action."""

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QGuiApplication

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def table(qtbot):
    from spacemissionstudio.gui.data_table import DataTable, Row

    view = DataTable("No rows yet.", action="Run")
    qtbot.addWidget(view)
    view.set_table(["Quantity", "Before\n0 s", "After\n1 h"], [
        Row(["Semi-major axis [km]", "6,928.1", "6,930.4"], tooltips={0: "sat-1.sma"}),
        Row(["Mean elements"], group=True),
        Row(["Inclination [deg]", "97.6", "97.6"], tooltips={0: "sat-1.inc"}),
    ], numeric=[1, 2])
    return view


def test_numbers_are_right_aligned_in_the_numeric_font(table):
    from spacemissionstudio.gui.theme import numeric_font

    model = table.model
    right = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    assert model.data(model.index(0, 1), Qt.ItemDataRole.TextAlignmentRole) == right
    assert model.data(model.index(0, 1), Qt.ItemDataRole.FontRole).family() == numeric_font().family()
    assert model.data(model.index(0, 0), Qt.ItemDataRole.TextAlignmentRole) is None
    assert model.headerData(1, Qt.Orientation.Horizontal, Qt.ItemDataRole.TextAlignmentRole) == right


def test_a_group_row_spans_the_table_and_follows_the_filter(table):
    assert table.view.columnSpan(1, 0) == 3
    table.set_row_filter(lambda row: row != 0)
    assert table.row_count() == 2 and table.view.columnSpan(0, 0) == 3  # the heading moved up a row
    assert table.cell(1, 0) == "Inclination [deg]" and table.cell_tooltip(1, 0) == "sat-1.inc"


def test_the_text_and_the_copy_are_tab_separated_with_the_header(table, qtbot):
    assert table.text().splitlines() == ["Quantity\tBefore 0 s\tAfter 1 h", "Semi-major axis [km]\t6,928.1\t6,930.4",
                                         "Mean elements", "Inclination [deg]\t97.6\t97.6"]
    table.view.selectRow(2)
    table.view.setFocus()
    qtbot.keyClick(table.view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QGuiApplication.clipboard().text() == "Quantity\tBefore 0 s\tAfter 1 h\nInclination [deg]\t97.6\t97.6"


def test_the_header_menu_hides_a_column_but_not_the_first(table):
    header = table.view.horizontalHeader()
    header.customContextMenuRequested.emit(header.rect().center())  # a right-click on the header
    actions = table.column_menu.actions()
    assert not actions[0].isEnabled()
    actions[1].setChecked(False)
    assert table.view.isColumnHidden(1) and table.text().splitlines()[0] == "Quantity\tAfter 1 h"
    table.column_menu.close()


def test_a_sortable_table_sorts_by_value(qtbot):
    from spacemissionstudio.gui.data_table import DataTable, Row

    view = DataTable()
    qtbot.addWidget(view)
    view.set_table(["Run", "Cd [-]"], [Row([str(run), f"{cd:g}"], keys=[run, cd])
                                      for run, cd in ((0, 2.0), (1, 10.0), (2, 9.5))], numeric=[0, 1])
    view.set_sortable(0)
    assert [view.cell(r, 0) for r in range(3)] == ["0", "1", "2"]
    view.sort_by(1, Qt.SortOrder.DescendingOrder)
    assert [view.cell(r, 1) for r in range(3)] == ["10", "9.5", "2"]  # not "9.5" > "2" > "10" as text


def test_an_empty_table_shows_its_text_and_action(qtbot):
    from spacemissionstudio.gui.data_table import DataTable

    view = DataTable("No rows yet.", action="Run")
    qtbot.addWidget(view)
    assert view.stack.currentWidget() is view.empty and view.empty_label.text() == "No rows yet."
    with qtbot.waitSignal(view.action_requested, timeout=1000):
        view.empty_button.click()
    view.clear("Nothing ran.")
    assert view.empty_label.text() == "Nothing ran." and view.model.rowCount(QModelIndex()) == 0


def test_a_fitted_table_too_narrow_for_its_headings_scrolls_and_keeps_its_stretching_column(app_look, qtbot):
    """When even the headings of a fitted table do not fit its width, the
    table scrolls sideways and its stretching column keeps its heading
    whole: Qt's Stretch mode squeezed it below its heading (2.13.1, Budgets
    › Power's items beside the Inspector on Windows). With room again, the
    column stretches as before."""
    from PySide6.QtWidgets import QHeaderView

    from spacemissionstudio.gui.data_table import DataTable, Row

    view = DataTable()
    qtbot.addWidget(view)
    view.set_fit_width()
    headers = ["Equipment item"] + [f"Quantity {n}\n[W]" for n in range(8)]
    view.set_table(headers, [Row(["camera", *("12.5",) * 8])], numeric=range(1, 9), stretch=0)
    view.resize(300, 200)
    view.show()
    qtbot.waitExposed(view)
    header = view.view.horizontalHeader()
    qtbot.waitUntil(lambda: view.view.horizontalScrollBar().maximum() > 0, timeout=3000)
    qtbot.waitUntil(lambda: header.sectionSize(0) >= header.sectionSizeHint(0), timeout=3000)
    assert header.sectionResizeMode(0) == QHeaderView.ResizeMode.Interactive
    view.resize(2000, 200)
    qtbot.waitUntil(lambda: header.sectionResizeMode(0) == QHeaderView.ResizeMode.Stretch, timeout=3000)
    qtbot.waitUntil(lambda: view.view.horizontalScrollBar().maximum() == 0, timeout=3000)


def test_a_table_that_follows_a_run_keeps_the_row_chosen_and_the_widths(table):
    """update_table changes the texts only, while there are as many rows."""
    from spacemissionstudio.gui.data_table import Row

    headers = ["Packet", "Sent"]
    table.update_table(headers, [Row(["WHEELS", "1"]), Row(["POWER", "1"])], numeric=(1,))
    table.view.selectRow(1)
    table.view.setColumnWidth(1, 123)
    table.update_table(headers, [Row(["WHEELS", "20"]), Row(["POWER", "21"])], numeric=(1,))
    assert table.model.index(1, 1).data() == "21"
    assert table.view.currentIndex().row() == 1 and table.view.columnWidth(1) == 123
    table.update_table(headers, [Row(["WHEELS", "20"])], numeric=(1,))
    assert table.row_count() == 1
