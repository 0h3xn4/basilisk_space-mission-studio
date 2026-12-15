import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
app = QApplication([])
from spacemissionstudio.gui.widgets import precise_spin
b = precise_spin(0.001, 1000.0, 0.03, decimals=3, step=0.1, suffix=" m")
b.show()
print("loaded 0.0254 ->", end=" "); b.setValue(0.0254); print(b.value(), repr(b.text()))
b.lineEdit().selectAll(); QTest.keyClicks(b.lineEdit(), "0.0125"); QTest.keyClick(b.lineEdit(), Qt.Key_Return)
print("typed 0.0125 ->", b.value(), repr(b.text()))
b.lineEdit().selectAll(); QTest.keyClicks(b.lineEdit(), "0.0005"); QTest.keyClick(b.lineEdit(), Qt.Key_Return)
print("typed 0.0005 ->", b.value(), repr(b.text()))
b.lineEdit().selectAll(); QTest.keyClicks(b.lineEdit(), "12 mm"); QTest.keyClick(b.lineEdit(), Qt.Key_Return)
print("typed '12 mm' ->", b.value(), repr(b.text()))
