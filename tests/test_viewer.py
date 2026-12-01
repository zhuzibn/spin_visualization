import numpy as np
import pyvista as pv
import pytest

from spin_visualization.reader import AstroResult
from spin_visualization.viewer import SpinViewer, ViewSettings


def test_frames_colors_camera_and_controls(record, save_record):
    with AstroResult(save_record(record)) as result:
        with SpinViewer(result, ViewSettings(width=640, height=480), off_screen=True) as viewer:
            camera = viewer.plotter.camera_position
            actor = viewer._actor
            before_points = actor.mapper.dataset.points.copy()
            before_z = actor.mapper.dataset["s_z"].copy()
            viewer.set_frame(1)
            assert viewer._actor is actor
            actor.mapper.Update()
            assert not np.array_equal(actor.mapper.dataset.points, before_points)
            np.testing.assert_array_equal(actor.mapper.dataset["s_z"], -before_z)
            np.testing.assert_array_equal(viewer._cloud["spin"],
                                          [[-1, 0, 0], [0, -1, 0], [0, 0, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
            assert viewer.time_label == "t = 2 ps"
            assert viewer.plotter.camera_position == camera
            viewer.set_color("sz")
            assert viewer._actor.mapper.scalar_range == (-1., 1.)
            viewer.set_color("species")
            viewer.set_view("top")
            image = viewer.image()
            assert image.shape == (480, 640, 3)
            assert np.std(image) > 10
            viewer.add_controls()
            viewer._slider.GetRepresentation().SetValue(2)
            viewer._slider.InvokeEvent("EndInteractionEvent")
            assert viewer.frame_index == 2
            viewer.toggle_play()
            assert viewer.frame_index == 0 and viewer.playing
            viewer.tick()
            assert viewer.frame_index == 1
            viewer.tick()
            viewer.tick()
            assert viewer.frame_index == 2 and not viewer.playing
            viewer.step(-1)
            assert viewer.frame_index == 1


@pytest.mark.parametrize("kwargs", [{"arrow_scale": float("nan")}, {"fps": 0}, {"width": 0}, {"stride": 0}, {"color": "wrong"}])
def test_settings_reject_bad_values(kwargs):
    with pytest.raises(ValueError):
        ViewSettings(**kwargs)


def test_embedded_plotter_remains_owned_by_application(record, save_record):
    with AstroResult(save_record(record)) as result:
        plotter = pv.Plotter(off_screen=True, window_size=(640, 480))
        try:
            with SpinViewer(result, plotter=plotter) as viewer:
                with pytest.raises(RuntimeError, match="event loop"):
                    viewer.show()
            assert not plotter._closed
            assert plotter.screenshot(return_img=True).shape == (480, 640, 3)
        finally:
            plotter.close()
