import os
import hashlib
import json
import subprocess
import sys

import imageio.v2 as imageio
import imageio.v3 as iio
import numpy as np
import pytest

os.environ.setdefault("QT_API", "pyside6")
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from PySide6 import QtCore, QtTest

from spin_visualization.gui_window import SpinWindow
from spin_visualization.export import ExportCancelled


@pytest.fixture(scope="session")
def app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield app


@pytest.fixture
def window(app, monkeypatch):
    errors = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *args: errors.append(args[2]))
    window = SpinWindow()
    window.show()
    app.processEvents()
    window.errors = errors
    yield window
    window.close()
    window.deleteLater()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
    app.processEvents()


def test_gui_controls_and_failed_load_preserve_scene(window, app, record, save_record, tmp_path):
    path = save_record(record)
    window.load_result(path)
    assert window.frame.maximum() == 2 and window.movie_stop.value() == 2
    window.slider.setValue(1)
    assert window.frame.value() == 1 and window.time_label.text() == "t = 2 ps"
    camera = window.plotter.camera_position
    window.color.setCurrentIndex(1)
    assert window.viewer.color == "sz" and window.plotter.camera_position == camera
    assert window.viewer.frame_index == 1
    window.species.setCurrentIndex(1)
    assert window.viewer.selected.size == 3
    window.stride.setValue(2)  # Only TM survives this spatial stride: reject and restore.
    assert window.stride.value() == 1 and window.viewer.selected.size == 3
    assert window.errors and "no sites" in window.errors[-1].lower()
    window.camera.setCurrentIndex(1)
    assert window.viewer.view == "top"
    window.arrow_scale.setValue(1.2)
    assert window.viewer.settings.arrow_scale == 1.2
    old = window.result
    old_viewer = window.viewer
    with pytest.raises(OSError):
        window.load_result(tmp_path / "missing.mat")
    assert window.result is old and window.viewer is old_viewer
    np.testing.assert_array_equal(old.frame(1), -old.frame(0))
    QtTest.QTest.mouseClick(window.next_button, QtCore.Qt.MouseButton.LeftButton)
    assert window.frame.value() == 2 and window.slider.value() == 2
    window.fps.setValue(120)
    QtTest.QTest.mouseClick(window.play_button, QtCore.Qt.MouseButton.LeftButton)
    assert window.frame.value() == 0 and window.timer.isActive()
    QtTest.QTest.qWait(300)
    assert window.frame.value() == 2 and not window.timer.isActive()
    assert window.time_label.text() == "t = 7 ps"
    window.load_result(path)
    assert window.result is not old and window.frame.value() == 0
    with pytest.raises(ValueError, match="closed"):
        old.frame(0)


def test_gui_corrupt_frame_preserves_display(window, record, save_record):
    record["trajectory"]["mx"][0, 0, 1] = 2
    window.load_result(save_record(record))
    before = window.viewer._mesh.points.copy()
    window.frame.setValue(1)
    assert window.frame.value() == 0 and window.slider.value() == 0
    np.testing.assert_array_equal(before, window.viewer._mesh.points)
    assert window.errors and not window.timer.isActive()


def test_gui_load_rolls_back_after_renderer_failure(window, monkeypatch, record, save_record):
    import spin_visualization.gui_window as gui
    window.load_result(save_record(record))
    window.seek(1)
    window.plotter.camera.azimuth += 15
    old_result = window.result
    camera = window.plotter.camera_position
    points = window.viewer._mesh.points.copy()
    label = window.source_label.text()
    candidate_path = save_record(record, name="candidate.mat")
    candidates = []
    reader_class, viewer_class = gui.AstroResult, gui.SpinViewer

    def reader(path):
        result = reader_class(path)
        candidates.append(result)
        return result

    def fail_candidate(result, *args, **kwargs):
        if result.path == candidate_path:
            raise RuntimeError("Injected render failure after scene clear")
        return viewer_class(result, *args, **kwargs)

    monkeypatch.setattr(gui, "AstroResult", reader)
    monkeypatch.setattr(gui, "SpinViewer", fail_candidate)
    with pytest.raises(RuntimeError, match="Injected render failure"):
        window.load_result(candidate_path)
    assert window.result is old_result and window.viewer.result is old_result
    assert window.viewer.frame_index == window.frame.value() == window.slider.value() == 1
    assert window.time_label.text() == "t = 2 ps" and window.source_label.text() == label
    assert window.plotter.camera_position == camera
    np.testing.assert_array_equal(window.viewer._mesh.points, points)
    assert old_result.frame(1).shape == (2, 3, 3)
    with pytest.raises(ValueError, match="closed"):
        candidates[0].frame(0)


def test_gui_export_resolution_camera_times_and_cancellation(window, record, save_record, tmp_path):
    source = save_record(record)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    window.load_result(source)
    window.color.setCurrentIndex(1)
    window.frame.setValue(1)
    window.image_width.setValue(640)
    window.image_height.setValue(480)
    window.fps.setValue(5)
    window.plotter.camera.azimuth += 25
    camera = window.plotter.camera_position
    scale = window.plotter.camera.parallel_scale
    size = window.plotter.window_size
    png = window.export_to(tmp_path / "gui.png")
    assert iio.imread(png).shape == (480, 640, 3)
    meta = json.loads((tmp_path / "gui.png.json").read_text())
    assert meta["frame_indices"] == [1] and meta["times_s"] == [2e-12]
    np.testing.assert_allclose(meta["settings"]["camera_position"], list(camera))
    assert meta["settings"]["parallel_scale"] == scale
    preserved = png.read_bytes()
    with pytest.raises(FileExistsError):
        window.export_to(png)
    assert png.read_bytes() == preserved
    window.movie_step.setValue(3)  # End frame must be included despite the step.
    progress = []
    movie = window.export_to(tmp_path / "gui.mp4", movie=True,
                             progress=lambda done, total: progress.append((done, total)))
    assert progress == [(0, 2), (1, 2), (2, 2)]
    with imageio.get_reader(movie) as reader:
        assert reader.count_frames() == 2
        assert reader.get_data(0).shape == (480, 640, 3)
    meta = json.loads((tmp_path / "gui.mp4.json").read_text())
    assert meta["frame_indices"] == [0, 2] and meta["times_s"] == [0, 7e-12]
    assert meta["fps"] == 5
    assert window.viewer.frame_index == 1 and window.frame.value() == 1
    assert window.plotter.window_size == size and window.plotter.camera_position == camera

    def close_during_export(done, total):
        assert window._exporting and not window.panel.isEnabled()
        with pytest.raises(RuntimeError, match="export"):
            window.load_result(source)
        with pytest.raises(RuntimeError, match="export"):
            window.export_to(tmp_path / "nested.png")
        window.seek(0)
        window._tick()
        assert window.viewer.frame_index == 1
        if done == 1:
            window.close()  # Cancels first, leaves the shared reader alive.
    with pytest.raises(ExportCancelled):
        window.export_to(tmp_path / "cancel.mp4", movie=True, progress=close_during_export)
    assert window.isVisible() and window.panel.isEnabled() and not window._exporting
    assert window.result.frame(1).shape == (2, 3, 3)
    assert not (tmp_path / "cancel.mp4").exists()
    assert not (tmp_path / "cancel.mp4.json").exists()
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest


def test_gui_export_dialogs_and_single_frame(window, monkeypatch, record, save_record, tmp_path):
    for component in ("mx", "my", "mz"):
        record["trajectory"][component] = record["trajectory"][component][:, :, :1]
    record["trajectory"]["t"] = np.array([0.])
    record["timestamps"]["trajectory_time_s"] = np.array([0.])
    window.load_result(save_record(record))
    window.toggle_play()
    assert not window.timer.isActive() and window.frame.maximum() == 0
    window.image_width.setValue(640)
    window.image_height.setValue(480)
    output = tmp_path / "dialog"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a, **k: (str(output), ""))
    window.png_button.click()
    assert (tmp_path / "dialog.png").exists()
    assert "Saved" in window.statusBar().currentMessage()
    window.png_button.click()
    assert "Refusing to replace" in window.errors[-1]
    window.movie_button.click()
    assert (tmp_path / "dialog.mp4").exists()
    assert not window._exporting


def test_gui_cancel_button_removes_partial_movie(window, monkeypatch, record, save_record, tmp_path):
    window.load_result(save_record(record))
    window.image_width.setValue(640)
    window.image_height.setValue(480)
    output = tmp_path / "button-cancel.mp4"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a, **k: (str(output), ""))
    # Click the actual dialog's Cancel button through the Qt event loop.
    def cancel():
        dialog = window.findChild(QtWidgets.QProgressDialog)
        if dialog:
            dialog.findChild(QtWidgets.QPushButton).click()
    QtCore.QTimer.singleShot(0, cancel)
    window.movie_button.click()
    assert "cancelled" in window.statusBar().currentMessage()
    assert not output.exists() and not (tmp_path / "button-cancel.mp4.json").exists()
    assert window.panel.isEnabled() and not window.errors


@pytest.mark.skipif(not os.environ.get("WSL_DISTRO_NAME"), reason="WSLg graphics compatibility check")
def test_wsl_entry_point_uses_working_software_renderer(record, save_record, tmp_path):
    source = save_record(record)
    probe = tmp_path / "launcher_probe.py"
    probe.write_text('''
import sys
from PySide6 import QtCore, QtWidgets
from spin_visualization import gui, gui_window

class ProbeWindow(gui_window.SpinWindow):
    def __init__(self):
        super().__init__()
        QtCore.QTimer.singleShot(300, self.check)

    def check(self):
        app = QtWidgets.QApplication.instance()
        code = 0
        try:
            capabilities = self.plotter.render_window.ReportCapabilities().lower()
            assert "llvmpipe" in capabilities or "softpipe" in capabilities, capabilities
            self.seek(1)
            pixels = self.viewer.image()
            assert self.viewer.frame_index == 1
            assert pixels.mean() > 100 and pixels.std() > 10
            print("SOFTWARE_RENDERER_OK", flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
            code = 1
        finally:
            self.close()
            app.exit(code)

gui_window.SpinWindow = ProbeWindow
raise SystemExit(gui.main([sys.argv[1]]))
''')
    env = os.environ.copy()
    env.pop("LIBGL_ALWAYS_SOFTWARE", None)
    result = subprocess.run([sys.executable, str(probe), str(source)], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SOFTWARE_RENDERER_OK" in result.stdout
