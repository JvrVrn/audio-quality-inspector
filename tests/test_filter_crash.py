import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow
from core.models import AnalysisResult, TrackInfo, VerdictCategory


def test_filtering_stability():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])

    window = MainWindow()

    # Add tracks across 3 folders:
    # Folder 1: all genuine
    # Folder 2: 1 fake, 2 genuine
    # Folder 3: all error
    sample_records = [
        ("Album_1", "01.flac", VerdictCategory.GENUINE, 22050),
        ("Album_1", "02.flac", VerdictCategory.GENUINE, 21500),
        ("Album_2", "03.flac", VerdictCategory.FAKE, 16000),
        ("Album_2", "04.flac", VerdictCategory.GENUINE, 22050),
        ("Album_3", "05.flac", VerdictCategory.ERROR, 0),
        ("Album_3", "06.flac", VerdictCategory.ERROR, 0),
    ]

    for album, fname, cat, cutoff in sample_records:
        t = TrackInfo(Path(f"C:/Music/{album}/{fname}"), fname, "FLAC", 1000, 180, 44100, 2, 16, 900, True)
        r = AnalysisResult(t, cutoff, 22050, 320 if cat == VerdictCategory.GENUINE else 128, 0.9, cat.value, cat, "explanation", "fast")
        window.table_model.add_result(r)
        window.summary_bar.increment(cat.value)

    assert window.table_model.grouped_by_folder is True
    print(f"Loaded {len(sample_records)} tracks across 3 folders.")

    # 1. Select a row that will be filtered out
    window.tree_view.setCurrentIndex(window.proxy_model.index(0, 0))
    assert window.tree_view.currentIndex().isValid()

    # 2. Filter by FAKE ONLY (Album 1 and Album 3 disappear entirely)
    print("Testing: Filter by Fakes Only...")
    window.filter_bar.btn_fakes.click()
    assert window.proxy_model.category_filter == "fake"
    # In Album_2, only 1 track (03.flac) is fake, so only Album_2 should remain
    assert window.proxy_model.rowCount() == 1, f"Expected 1 folder containing fakes, got {window.proxy_model.rowCount()}"

    # 3. Filter by SUSPICIOUS ONLY (0 tracks match!)
    print("Testing: Filter by Suspicious Only (0 matches)...")
    window.filter_bar.btn_suspicious.click()
    assert window.proxy_model.rowCount() == 0, f"Expected 0 rows, got {window.proxy_model.rowCount()}"

    # 4. Filter by GENUINE ONLY
    print("Testing: Filter by Genuine Only...")
    window.filter_bar.btn_genuine.click()
    assert window.proxy_model.rowCount() == 2, f"Expected 2 folders containing genuine, got {window.proxy_model.rowCount()}"

    # 5. Return to ALL
    print("Testing: Reset to All...")
    window.filter_bar.btn_all.click()
    assert window.proxy_model.rowCount() == 3, f"Expected all 3 folders, got {window.proxy_model.rowCount()}"

    # 6. Test search filter
    print("Testing: Live search filter...")
    window.filter_bar.search_input.setText("03.flac")
    assert window.proxy_model.rowCount() == 1
    window.filter_bar.search_input.clear()
    assert window.proxy_model.rowCount() == 3

    # 7. Test batch updated signal and filter toggle without crash
    print("Testing: Batch updated data refresh and re-filtering...")
    window._on_batch_updated()
    window.filter_bar.btn_fakes.click()
    assert window.proxy_model.rowCount() == 1
    window.filter_bar.btn_all.click()
    assert window.proxy_model.rowCount() == 3

    print("\n[SUCCESS] Filtering stability test passed with zero crashes!")


if __name__ == "__main__":
    test_filtering_stability()
