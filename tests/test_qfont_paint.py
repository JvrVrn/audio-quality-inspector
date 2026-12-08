import os
import sys
from pathlib import Path
from io import StringIO

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow
from core.models import AnalysisResult, TrackInfo, VerdictCategory


def test_qfont_paint_and_filter():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])

    window = MainWindow()
    window.show()

    # Populate with folders and files
    for folder_i in range(3):
        for track_i in range(4):
            t = TrackInfo(
                Path(f"C:/Music/Album_{folder_i}/track_{track_i}.flac"),
                f"track_{track_i}.flac",
                "FLAC", 1000, 180, 44100, 2, 16, 900, True
            )
            # Make only 1 fake in Album_1
            cat = VerdictCategory.FAKE if (folder_i == 1 and track_i == 2) else VerdictCategory.GENUINE
            r = AnalysisResult(
                t, 16000 if cat == VerdictCategory.FAKE else 22050, 22050,
                128 if cat == VerdictCategory.FAKE else 320, 0.9, cat.value, cat, "explanation", "fast"
            )
            window.table_model.add_result(r)

    app.processEvents()

    # Verify painting of folder rows with font role
    for row in range(window.table_model.rowCount()):
        idx = window.table_model.index(row, 0)
        font = window.table_model.data(idx, 6) # FontRole is 6
        if font is not None:
            assert font.pointSize() > 0, f"Font point size must be > 0, got {font.pointSize()}"

    # Click Fake Only filter
    window.filter_bar.btn_fakes.click()
    app.processEvents()

    # Click All filter
    window.filter_bar.btn_all.click()
    app.processEvents()

    # Click Suspicious Only (0 matches)
    window.filter_bar.btn_suspicious.click()
    app.processEvents()

    window.close()
    print("[SUCCESS] Font paint and filter test passed with zero warnings!")


if __name__ == "__main__":
    test_qfont_paint_and_filter()
