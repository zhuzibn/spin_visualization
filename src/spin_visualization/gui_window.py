"""Qt controls around the shared ASTRO reader and PyVista scene."""

from dataclasses import replace
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from pyvistaqt import QtInteractor

from .export import ExportCancelled, check_destination, export_mp4, export_png, movie_frames
from .reader import AstroResult
from .viewer import SpinViewer, ViewSettings


class SpinWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        control_font = self.font()
        control_font.setPointSize(12)
        self.setFont(control_font)
        self.setWindowTitle("Spin visualization — ASTRO")
        self.resize(1320, 850)
        self.result = None
        self.viewer = None
        self._exporting = False
        self._cancel_export = False
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._tick)

        splitter = QtWidgets.QSplitter()
        self.setCentralWidget(splitter)
        self.panel = QtWidgets.QWidget()
        panel_layout = QtWidgets.QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(16, 16, 16, 16)
        title = QtWidgets.QLabel("SPIN VISUALIZATION")
        title.setStyleSheet("font-size: 15pt; font-weight: bold; color: #254d70")
        panel_layout.addWidget(title)
        open_button = QtWidgets.QPushButton("Open MAT file…")
        open_button.clicked.connect(self.open_dialog)
        panel_layout.addWidget(open_button)
        self.source_label = QtWidgets.QLabel("Open a saved ASTRO result to begin.")
        self.source_label.setWordWrap(True)
        self.source_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        panel_layout.addWidget(self.source_label)

        self.display_group = QtWidgets.QGroupBox("Display")
        form = QtWidgets.QFormLayout(self.display_group)
        self.color = self._combo([("Species", "species"), ("Spin z", "sz")])
        self.species = self._combo([("All sites", "all"), ("RE / Gd", "gd"), ("TM / FeCo", "tm")])
        self.stride = self._integer(1, 1000000, 1)
        self.stride.setToolTip("Sample every Nth site along both grid dimensions.")
        self.arrow_scale = QtWidgets.QDoubleSpinBox()
        self.arrow_scale.setRange(0.01, 100)
        self.arrow_scale.setSingleStep(0.05)
        self.arrow_scale.setValue(0.85)
        self.arrow_scale.setKeyboardTracking(False)
        self.arrow_scale.setToolTip("Arrow length / simulation grid spacing; display only.")
        self.camera = self._combo([("Oblique", "oblique"), ("Top", "top")])
        reset_button = QtWidgets.QPushButton("Reset camera")
        reset_button.clicked.connect(self.reset_camera)
        for label, widget in [("Color", self.color), ("Sites", self.species),
                              ("Spatial stride", self.stride), ("Arrow scale", self.arrow_scale),
                              ("Camera", self.camera), ("", reset_button)]:
            form.addRow(label, widget)
        panel_layout.addWidget(self.display_group)
        for combo in (self.color, self.species, self.camera):
            combo.currentIndexChanged.connect(self.apply_display)
        for spin in (self.stride, self.arrow_scale):
            spin.valueChanged.connect(self.apply_display)

        self.export_group = QtWidgets.QGroupBox("Export")
        export_layout = QtWidgets.QFormLayout(self.export_group)
        self.image_width = self._integer(400, 16384, 1440)
        self.image_height = self._integer(400, 16384, 1000)
        self.movie_start = self._integer(0, 0, 0)
        self.movie_stop = self._integer(0, 0, 0)
        self.movie_step = self._integer(1, 1000000, 1)
        self.png_button = QtWidgets.QPushButton("Save PNG…")
        self.movie_button = QtWidgets.QPushButton("Save MP4…")
        self.png_button.clicked.connect(lambda: self.export_dialog(movie=False))
        self.movie_button.clicked.connect(lambda: self.export_dialog(movie=True))
        for label, widget in [("Width (px)", self.image_width), ("Height (px)", self.image_height),
                              ("", self.png_button), ("First frame", self.movie_start),
                              ("Last frame", self.movie_stop), ("Frame step", self.movie_step),
                              ("", self.movie_button)]:
            export_layout.addRow(label, widget)
        panel_layout.addWidget(self.export_group)
        note = QtWidgets.QLabel("Simulation grid • saved frames only\nFrame numbers start at 0.\nFPS changes playback speed, not physical time.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #526174; font-size: 11pt")
        panel_layout.addWidget(note)
        panel_layout.addStretch()
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(self.panel)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(380)
        splitter.addWidget(scroll)

        right = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 8, 8)
        self.plotter = QtInteractor(right, auto_update=False)
        self.plotter.setAcceptDrops(False)
        self.plotter.iren.clear_key_event_callbacks()
        self.plotter.set_background("#f6f8fb")
        right_layout.addWidget(self.plotter, 1)
        self.timeline = QtWidgets.QWidget()
        timeline_layout = QtWidgets.QVBoxLayout(self.timeline)
        self.slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self.seek)
        timeline_layout.addWidget(self.slider)
        transport = QtWidgets.QHBoxLayout()
        self.previous_button = QtWidgets.QPushButton("Previous")
        self.play_button = QtWidgets.QPushButton("Play")
        self.next_button = QtWidgets.QPushButton("Next")
        self.previous_button.clicked.connect(lambda: self.seek(self.frame.value() - 1))
        self.next_button.clicked.connect(lambda: self.seek(self.frame.value() + 1))
        self.play_button.clicked.connect(self.toggle_play)
        self.frame = self._integer(0, 0, 0)
        self.frame.valueChanged.connect(self.seek)
        self.time_label = QtWidgets.QLabel("t = — ps")
        self.fps = QtWidgets.QDoubleSpinBox()
        self.fps.setRange(0.1, 120)
        self.fps.setValue(20)
        self.fps.setKeyboardTracking(False)
        self.fps.valueChanged.connect(self._change_fps)
        for widget in (self.previous_button, self.play_button, self.next_button,
                       QtWidgets.QLabel("Frame"), self.frame, self.time_label):
            transport.addWidget(widget)
        transport.addStretch()
        transport.addWidget(QtWidgets.QLabel("FPS"))
        transport.addWidget(self.fps)
        timeline_layout.addLayout(transport)
        right_layout.addWidget(self.timeline)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([400, 920])
        self._set_loaded(False)
        self.statusBar().showMessage("Open a result. Drag to rotate; scroll to zoom.")

    @staticmethod
    def _combo(items):
        widget = QtWidgets.QComboBox()
        for label, value in items:
            widget.addItem(label, value)
        return widget

    @staticmethod
    def _integer(low, high, value):
        widget = QtWidgets.QSpinBox()
        widget.setRange(low, high)
        widget.setValue(value)
        widget.setKeyboardTracking(False)
        return widget

    def _set_loaded(self, loaded):
        for widget in (self.display_group, self.export_group, self.timeline):
            widget.setEnabled(loaded)

    def run_action(self, action):
        try:
            action()
        except (OSError, ValueError, RuntimeError) as exc:
            self.pause()
            QtWidgets.QMessageBox.warning(self, "Spin visualization", str(exc))

    def display_settings(self):
        return ViewSettings(color=self.color.currentData(), species=self.species.currentData(),
                            stride=self.stride.value(), arrow_scale=self.arrow_scale.value(),
                            view=self.camera.currentData(), fps=self.fps.value(),
                            width=self.image_width.value(), height=self.image_height.value())

    def _replace_scene(self, result, settings, frame, preserve_camera=False):
        # Validate before disturbing the working scene or reader.
        result.selection(settings.stride, settings.species)
        result.frame(frame)
        old = self.viewer
        camera = self.plotter.camera.copy() if old else None
        self.plotter.clear()
        try:
            new = SpinViewer(result, settings, frame=frame, plotter=self.plotter)
        except Exception:
            self.plotter.clear()
            if old:
                old.close()
                self.viewer = SpinViewer(old.result, old.settings, frame=old.frame_index,
                                         plotter=self.plotter)
                self.plotter.camera = camera
                self.plotter.render()
            raise
        if old:
            old.close()
        self.viewer = new
        if preserve_camera and camera:
            self.plotter.camera = camera
            self.plotter.reset_camera_clipping_range()
            self.plotter.render()

    def load_result(self, filename):
        if self._exporting:
            raise RuntimeError("Wait for the export to finish or cancel it before opening a file.")
        self.pause()
        candidate = AstroResult(filename)
        try:
            self._replace_scene(candidate, self.display_settings(), 0)
        except Exception:
            candidate.close()
            raise
        if self.result:
            self.result.close()
        self.result = candidate
        for widget in (self.frame, self.slider, self.movie_start, self.movie_stop):
            with QtCore.QSignalBlocker(widget):
                widget.setRange(0, candidate.n_frames - 1)
                widget.setValue(0)
        self.movie_stop.setValue(candidate.n_frames - 1)
        boundary = "periodic" if candidate.boundary == 0 else "open"
        self.source_label.setText(f"{candidate.path.name}\n{candidate.width} × {candidate.length} sites · "
                                  f"{candidate.n_frames} frames\n{boundary} boundaries")
        self.source_label.setToolTip(str(candidate.path))
        self.setWindowTitle(f"{candidate.path.name} — Spin visualization")
        self._set_loaded(True)
        self._sync_frame()
        self.statusBar().showMessage(str(candidate.path))

    def open_dialog(self):
        if self._exporting:
            return
        self.pause()
        filename, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open ASTRO result", "", "MAT files (*.mat)")
        if filename:
            self.run_action(lambda: self.load_result(filename))

    def apply_display(self, *_):
        if self.viewer is None or self._exporting:
            return
        self.pause()
        old = self.viewer.settings
        try:
            settings = self.display_settings()
            self._replace_scene(self.result, settings, self.viewer.frame_index,
                                preserve_camera=settings.view == old.view)
        except (OSError, ValueError, RuntimeError) as exc:
            for widget, value in ((self.color, old.color), (self.species, old.species),
                                  (self.camera, old.view), (self.stride, old.stride),
                                  (self.arrow_scale, old.arrow_scale)):
                with QtCore.QSignalBlocker(widget):
                    if isinstance(widget, QtWidgets.QComboBox):
                        widget.setCurrentIndex(widget.findData(value))
                    else:
                        widget.setValue(value)
            QtWidgets.QMessageBox.warning(self, "Cannot apply display settings", str(exc))

    def reset_camera(self):
        if self.viewer and not self._exporting:
            self.viewer.set_view(self.camera.currentData())

    def _sync_frame(self):
        for widget in (self.frame, self.slider):
            with QtCore.QSignalBlocker(widget):
                widget.setValue(self.viewer.frame_index)
        self.time_label.setText(self.viewer.time_label)

    def pause(self):
        self.timer.stop()
        self.play_button.setText("Play")

    def seek(self, index):
        if self.viewer is None or self._exporting:
            return
        self.pause()
        self.run_action(lambda: self.viewer.set_frame(max(0, min(index, self.result.n_frames - 1))))
        self._sync_frame()

    def toggle_play(self):
        if self.viewer is None or self._exporting or self.result.n_frames < 2:
            return
        if self.timer.isActive():
            self.pause()
            return
        if self.viewer.frame_index == self.result.n_frames - 1:
            self.seek(0)
        self.play_button.setText("Pause")
        self.timer.start(round(1000 / self.fps.value()))

    def _tick(self):
        if self.viewer is None or self._exporting:
            return
        if self.viewer.frame_index >= self.result.n_frames - 1:
            self.pause()
        else:
            self.run_action(lambda: self.viewer.set_frame(self.viewer.frame_index + 1))
            self._sync_frame()
            if self.viewer.frame_index == self.result.n_frames - 1:
                self.pause()

    def _change_fps(self, value):
        if self.viewer and not self._exporting:
            self.viewer.settings = replace(self.viewer.settings, fps=value)
            self.timer.setInterval(round(1000 / value))

    def export_to(self, filename, *, movie=False, progress=None, cancelled=None):
        """Export the displayed settings/camera without resizing or seeking the GUI."""
        if self._exporting:
            raise RuntimeError("An export is already in progress.")
        if self.viewer is None:
            raise ValueError("Open a result before exporting.")
        settings = self.display_settings()
        check_destination(filename, ".mp4" if movie else ".png")
        if movie:
            movie_frames(self.result.n_frames, self.movie_start.value(),
                         self.movie_stop.value(), self.movie_step.value())
            if settings.width % 2 or settings.height % 2:
                raise ValueError("MP4 requires even image width and height.")
        self.pause()
        self._exporting = True
        self._cancel_export = False
        for widget in (self.panel, self.timeline, self.plotter):
            widget.setEnabled(False)
        try:
            with SpinViewer(self.result, settings, frame=self.viewer.frame_index,
                            off_screen=True) as export_viewer:
                export_viewer.plotter.camera = self.plotter.camera.copy()
                export_viewer.plotter.render()
                if movie:
                    return export_mp4(
                        export_viewer, filename, start=self.movie_start.value(),
                        stop=self.movie_stop.value(), step=self.movie_step.value(),
                        progress=progress,
                        cancelled=lambda: self._cancel_export or (cancelled is not None and cancelled()))
                return export_png(export_viewer, filename)
        finally:
            self._exporting = False
            for widget in (self.panel, self.timeline, self.plotter):
                widget.setEnabled(True)

    def export_dialog(self, *, movie):
        if self.viewer is None or self._exporting:
            return
        self.pause()
        extension = "mp4" if movie else "png"
        default = Path.cwd() / f"{self.result.path.stem}-frame{self.viewer.frame_index}.{extension}"
        filename, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, f"Save {extension.upper()}", str(default), f"{extension.upper()} (*.{extension})",
            options=QtWidgets.QFileDialog.Option.DontConfirmOverwrite)
        if not filename:
            return
        if not Path(filename).suffix:
            filename += f".{extension}"
        progress_dialog = None
        try:
            if movie:
                progress_dialog = QtWidgets.QProgressDialog("Preparing movie…", "Cancel", 0, 1, self)
                progress_dialog.setWindowTitle("Export MP4")
                progress_dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
                progress_dialog.setMinimumDuration(0)
                progress_dialog.setAutoClose(False)
                progress_dialog.setAutoReset(False)

            def progress(completed, total):
                progress_dialog.setMaximum(total)
                progress_dialog.setLabelText(f"Rendered {completed} / {total} frames")
                progress_dialog.setValue(completed)
                QtWidgets.QApplication.processEvents()

            output = self.export_to(filename, movie=movie,
                                    progress=progress if movie else None,
                                    cancelled=progress_dialog.wasCanceled if movie else None)
            self.statusBar().showMessage(f"Saved {output} and {output.name}.json")
        except ExportCancelled as exc:
            self.statusBar().showMessage(str(exc))
        except (OSError, ValueError, RuntimeError) as exc:
            QtWidgets.QMessageBox.warning(self, "Cannot export", str(exc))
        finally:
            if progress_dialog is not None:
                progress_dialog.close()
                progress_dialog.deleteLater()

    def closeEvent(self, event):
        if self._exporting:
            self._cancel_export = True
            self.statusBar().showMessage("Cancelling export. Close the window again after it finishes.")
            event.ignore()
            return
        self.pause()
        if self.viewer:
            self.viewer.close()
        self.plotter.close()
        if self.result:
            self.result.close()
        event.accept()
