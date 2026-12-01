import hashlib
import json

import imageio.v2 as imageio
import imageio.v3 as iio
import numpy as np
import pytest

from spin_visualization.export import export_mp4, export_png, movie_frames
from spin_visualization.reader import AstroResult
from spin_visualization.viewer import SpinViewer, ViewSettings


def test_export_roundtrip_and_protection(record, save_record, tmp_path):
    source = save_record(record)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    with AstroResult(source) as result:
        with SpinViewer(result, ViewSettings(width=640, height=480, color="sz", fps=5), off_screen=True) as viewer:
            png = export_png(viewer, tmp_path / "frame.png")
            assert iio.imread(png).shape == (480, 640, 3)
            metadata = json.loads((tmp_path / "frame.png.json").read_text())
            assert metadata["source"]["sha256"] == before
            assert metadata["frame_indices"] == [0] and metadata["times_s"] == [0.]
            assert metadata["settings"]["spin_z_range"] == [-1, 1]
            preserved = png.read_bytes()
            with pytest.raises(FileExistsError):
                export_png(viewer, png)
            assert png.read_bytes() == preserved
            sidecar = tmp_path / "occupied.png.json"
            sidecar.write_text("existing")
            with pytest.raises(FileExistsError):
                export_png(viewer, tmp_path / "occupied.png")
            assert not (tmp_path / "occupied.png").exists() and sidecar.read_text() == "existing"
            viewer.plotter.window_size = (800, 600)
            export_png(viewer, tmp_path / "resized.png")
            resized = json.loads((tmp_path / "resized.png.json").read_text())
            assert (resized["settings"]["width"], resized["settings"]["height"]) == (800, 600)
            assert iio.imread(tmp_path / "resized.png").shape == (600, 800, 3)
            viewer.plotter.window_size = (640, 480)
            movie = export_mp4(viewer, tmp_path / "movie.mp4")
            assert viewer.frame_index == 0
            with imageio.get_reader(movie) as frames:
                assert frames.count_frames() == 3
                first, middle, last = [frames.get_data(i) for i in range(3)]
            assert first.shape == (480, 640, 3)
            # Compare scene pixels, excluding changing clock text.
            assert np.mean(np.abs(first[150:350].astype(float) - middle[150:350])) > 1
            assert np.mean(np.abs(first[150:350].astype(float) - last[150:350])) < 1
            meta = json.loads((tmp_path / "movie.mp4.json").read_text())
            assert meta["frame_indices"] == [0, 1, 2]
            assert meta["times_s"] == [0, 2e-12, 7e-12]
            assert meta["fps"] == 5
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before


def test_movie_endpoints():
    assert movie_frames(8, 1, 7, 4) == [1, 5, 7]
    assert movie_frames(1) == [0]
    for args in [(8, 0, 7, 0), (8, 2, 1, 1), (8, -1, 7, 1), (8, 0, 8, 1)]:
        with pytest.raises(ValueError):
            movie_frames(*args)


def test_failed_movie_removes_only_its_outputs(record, save_record, tmp_path):
    record["trajectory"]["mx"][0, 0, 1] = 2.
    with AstroResult(save_record(record)) as result:
        with SpinViewer(result, ViewSettings(width=640, height=480), off_screen=True) as viewer:
            with pytest.raises(ValueError, match="spin-norm"):
                export_mp4(viewer, tmp_path / "invalid.mp4")
            assert viewer.frame_index == 0
    assert not (tmp_path / "invalid.mp4").exists()
    assert not (tmp_path / "invalid.mp4.json").exists()
