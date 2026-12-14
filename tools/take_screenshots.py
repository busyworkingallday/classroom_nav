"""不開視窗操作 GUI，存報告和投影片用的截圖到 screenshots/。用法：python tools/take_screenshots.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from src.gui import MainWindow
from src.loader import load_campus, load_shapes
from src.models import PERIODS
from src.service import Navigator

OUT = ROOT / "screenshots"


def main():
    """依序操作 F1、F2、F3、F4 並截圖。時間複雜度：同三個功能；空間複雜度：同三個功能"""
    OUT.mkdir(exist_ok=True)
    app = QApplication([])
    nav = Navigator(load_campus())
    w = MainWindow(nav, load_shapes())
    w.show()
    shot = lambda name: (app.processEvents(), w.grab().save(str(OUT / name)))
    q = w.query
    q.day.setCurrentIndex(1)                    # 星期二
    q.start.setCurrentIndex(PERIODS.index("3"))
    q.length.setValue(2)
    q.people.setValue(40)
    q.pick("BLD_ED")                            # 在地圖上點工程四館
    shot("f1_near.png")
    print(q.info.text())
    q.results.setCurrentRow(2)
    shot("f2_route_third.png")
    q.order.setCurrentIndex(1)                  # 可以用最久
    shot("f1_longest.png")
    w.tabs.setCurrentIndex(1)
    t = w.tour
    for code in ("BLD_AD", "BLD_EV", "BLD_HA", "BLD_MB"):  # 貪婪法多走約 37% 的一組
        t.pick(code)
    t.start.setCurrentIndex(t.start.findData("BLD_ED"))
    t.end.setCurrentIndex(t.end.findData("BLD_EE"))
    t.run()
    shot("f3_tour.png")
    w.tabs.setCurrentIndex(2)
    shot("f4_bench.png")
    print("截圖存在", OUT.name + "/")


if __name__ == "__main__":
    main()
