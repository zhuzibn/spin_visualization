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


def projected_points(viewer):
    width, height = viewer.plotter.window_size
    transform = viewer.plotter.camera.GetCompositeProjectionTransformMatrix(width / height, 0, 1)
    matrix = np.array([[transform.GetElement(i, j) for j in range(4)] for i in range(4)])
    points = np.column_stack([viewer._mesh.points, np.ones(viewer._mesh.n_points)]) @ matrix.T
    return points[:, :3] / points[:, 3, None]


@pytest.mark.parametrize("view", ["top", "oblique"])
@pytest.mark.parametrize("size", [(1600, 1000), (1000, 1600), (2000, 600)])
def test_camera_fills_available_view_without_clipping(record, save_record, view, size):
    for config in (record["configuration"], record["effective_configuration"], record["atom_distribution"]):
        config.update(natomW=20, natomL=30)
    record["atom_distribution"]["atomtype_"] = np.tile(record["atom_distribution"]["atomtype_"], (10, 10))
    for component in ("mx", "my", "mz"):
        record["trajectory"][component] = np.tile(record["trajectory"][component], (10, 10, 1))
        record["initial_state"][component] = np.tile(record["initial_state"][component], (10, 10))
    with AstroResult(save_record(record)) as result:
        with SpinViewer(result, ViewSettings(width=size[0], height=size[1], view=view), off_screen=True) as viewer:
            scale = viewer.plotter.camera.parallel_scale
            for frame in (0, 1):
                viewer.set_frame(frame)
                points = projected_points(viewer)
                assert np.max(np.abs(points[:, 0])) < 1
                assert np.max(np.abs(points[:, 1])) < 0.88  # Header/footer remain clear.
                assert np.all((points[:, 2] >= 0) & (points[:, 2] <= 1))
                fill = np.ptp(points[:, :2], axis=0) / [2, 2 * 0.88]
                # The fixed envelope includes directions absent from a given
                # frame; this alternating fixture reaches 89.87% in top view.
                assert 0.89 < max(fill) < 0.98
                assert viewer.plotter.camera.parallel_scale == scale


def test_resize_preserves_relative_zoom_and_manual_camera(record, save_record):
    with AstroResult(save_record(record)) as result:
        with SpinViewer(result, ViewSettings(width=1600, height=600), off_screen=True) as viewer:
            viewer.plotter.camera.azimuth += 23
            viewer.plotter.camera.zoom(1.15)
            camera = viewer.plotter.camera_position
            scale = viewer.plotter.camera.parallel_scale
            viewer.plotter.window_size = (600, 1200)
            assert viewer.plotter.camera_position == camera
            assert viewer.plotter.camera.parallel_scale > scale
            viewer.plotter.window_size = (1600, 600)
            assert viewer.plotter.camera_position == camera
            assert viewer.plotter.camera.parallel_scale == pytest.approx(scale)
