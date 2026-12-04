"""PyVista scene and playback for ASTRO's simulation grid."""

from dataclasses import asdict, dataclass
import math
import warnings

import numpy as np
import pyvista as pv

from .reader import AstroResult, ResultError


@dataclass(frozen=True)
class ViewSettings:
    color: str = "species"
    species: str = "all"
    stride: int = 1
    arrow_scale: float = 0.85  # arrow length / model-grid spacing
    view: str = "oblique"
    width: int = 1440
    height: int = 1000
    fps: float = 20.0

    def __post_init__(self):
        if self.color not in ("species", "sz") or self.view not in ("oblique", "top"):
            raise ValueError("Color must be species/sz and view must be oblique/top.")
        if self.species not in ("all", "gd", "tm"):
            raise ValueError("Species must be all/gd/tm.")
        if isinstance(self.stride, bool) or not isinstance(self.stride, int) or self.stride < 1:
            raise ValueError("Stride must be a positive integer.")
        if not math.isfinite(self.arrow_scale) or self.arrow_scale <= 0:
            raise ValueError("Arrow scale must be positive and finite.")
        if not math.isfinite(self.fps) or not 0 < self.fps <= 120:
            raise ValueError("FPS must be positive and at most 120.")
        for size in (self.width, self.height):
            if isinstance(size, bool) or not isinstance(size, int) or size < 400:
                raise ValueError("Image width and height must be integers of at least 400 pixels.")


class SpinViewer:
    """A standalone or embedded scene; the caller keeps its result open."""

    def __init__(self, result: AstroResult, settings=None, *, frame=0, off_screen=False,
                 plotter=None):
        self.result = result
        self.settings = settings or ViewSettings()
        self.selected = result.selection(self.settings.stride, self.settings.species)
        result.frame(frame)  # Fail before constructing graphics if this frame is invalid.
        self.frame_index = frame
        self.color = self.settings.color
        self.view = self.settings.view
        self.playing = False
        self._timer_id = None
        self._slider = None
        self._controls = False
        self._owns_plotter = plotter is None
        self.plotter = plotter if plotter is not None else pv.Plotter(
            off_screen=off_screen, window_size=(self.settings.width, self.settings.height))
        self.plotter.set_background("#f6f8fb")
        self.plotter.enable_anti_aliasing("ssaa")
        self.plotter.enable_parallel_projection()
        self._cloud = pv.PolyData(result.positions_nm[self.selected])
        self._arrow = pv.Arrow(tip_length=0.30, tip_radius=0.105, shaft_radius=0.033,
                               tip_resolution=24, shaft_resolution=16, scale=1.0)
        self._mesh = None
        self._actor = None
        self._text = None
        self._build_scene()
        self.set_frame(frame)
        self.set_view(self.view)
        self._window_size = tuple(self.plotter.window_size)
        self._resize_observer = self.plotter.render_window.AddObserver(
            "WindowResizeEvent", self._resize_camera)

    def _build_scene(self):
        p = self.plotter
        d = self.result.spacing_m * 1e9
        xmax, ymax = (self.result.length - 1) * d, (self.result.width - 1) * d
        pad = max(d, d * self.settings.arrow_scale)
        self.bounds = (-pad, xmax + pad, -pad, ymax + pad, -pad, pad)
        # Site markers anchor arrows; no bonds or physical atom radii are inferred.
        p.add_points(self._cloud, color="#adb8c8", point_size=5,
                     render_points_as_spheres=True, name="sites")
        grid = pv.Plane(center=(xmax / 2, ymax / 2, 0), direction=(0, 0, 1),
                        i_size=max(xmax, d), j_size=max(ymax, d),
                        i_resolution=max(1, self.result.length - 1),
                        j_resolution=max(1, self.result.width - 1))
        p.add_mesh(grid, style="wireframe", color="#dce2eb", line_width=1,
                   lighting=False, name="simulation-grid")
        p.show_bounds(bounds=(0, xmax, 0, ymax, -pad, pad),
                      xtitle="x (nm)", ytitle="y (nm)", ztitle=" ",
                      show_zaxis=False, show_zlabels=False, n_zlabels=0,
                      font_size=16, use_2d=True, color="#526174",
                      location="outer", ticks="outside", all_edges=False)
        p.add_axes(viewport=(0.02, 0.13, 0.15, 0.30), line_width=3,
                   color="#526174", labels_off=False)
        self._text = p.add_text("", position=(0.02, 0.98), viewport=True, font_size=10,
                                color="#192b43", font="arial", name="status")
        self._text.GetTextProperty().SetVerticalJustificationToTop()
        heading = p.add_text("ASTRO / SIMULATION GRID", position=(0.97, 0.98), viewport=True,
                             font_size=9, color="#68778b", name="heading")
        heading.GetTextProperty().SetJustificationToRight()
        heading.GetTextProperty().SetVerticalJustificationToTop()
        p.add_text("Arrow length is a display scale; coordinates in nm", position=(0.03, 0.02), viewport=True,
                   font_size=10, color="#68778b", name="units")

    @property
    def time_label(self):
        return f"t = {self.result.time_s[self.frame_index] * 1e12:.6g} ps"

    def _update_text(self):
        boundary = "periodic" if self.result.boundary == 0 else "open"
        status = "playing" if self.playing else "paused"
        text = (f"{self.result.path.name}" + (f"  |  {status}" if self._controls else "") +
                f"\n{self.time_label}  |  frame {self.frame_index} / {self.result.n_frames - 1}  |  "
                f"{self.result.width} x {self.result.length} sites  |  {self.selected.size} shown  |  {boundary}")
        self._text.SetInput(text)

    def set_frame(self, index):
        spins = self.result.frame(index).reshape(-1, 3)[self.selected]
        self._cloud["spin"] = spins
        self._cloud["s_z"] = spins[:, 2]
        self._cloud["species"] = self.result.species.ravel()[self.selected]
        mesh = self._cloud.glyph(orient="spin", scale=False,
                                 factor=self.result.spacing_m * 1e9 * self.settings.arrow_scale,
                                 geom=self._arrow)
        # Own the normals and mesh: add_mesh(smooth_shading=True) can copy its
        # input, leaving the rendered actor stale when the source mesh changes.
        mesh.compute_normals(point_normals=True, cell_normals=False, inplace=True)
        if self._mesh is None:
            self._mesh = mesh
            self._add_arrows()
        else:
            self._mesh.copy_from(mesh)
        self.frame_index = int(index)
        if self._slider is not None:
            self._slider.GetRepresentation().SetValue(index)
        self._update_text()
        self.plotter.reset_camera_clipping_range()
        self.plotter.render()

    def _add_arrows(self):
        p = self.plotter
        if self._actor is not None:
            p.remove_actor(self._actor, reset_camera=False, render=False)
        p.remove_actor("legend-tm", render=False)
        p.remove_actor("legend-gd", render=False)
        for title in list(p.scalar_bars.keys()):
            p.remove_scalar_bar(title, render=False)
        kwargs = dict(smooth_shading=False, copy_mesh=False, specular=0.25, specular_power=25,
                      ambient=0.25, diffuse=0.75, reset_camera=False, name="spins")
        if self.color == "species":
            self._actor = p.add_mesh(self._mesh, scalars="species", cmap=["#d85442", "#267bb6"],
                                     clim=(0, 1), n_colors=2, show_scalar_bar=False, **kwargs)
            p.add_text("TM / FeCo", position=(0.75, 0.02), viewport=True,
                       font_size=12, color="#d85442", name="legend-tm")
            p.add_text("RE / Gd", position=(0.88, 0.02), viewport=True,
                       font_size=12, color="#267bb6", name="legend-gd")
        else:
            self._actor = p.add_mesh(self._mesh, scalars="s_z", cmap="coolwarm", clim=(-1, 1),
                                     scalar_bar_args={"title": "Spin z", "vertical": False,
                                                      "position_x": 0.76, "position_y": 0.01,
                                                      "width": 0.22, "height": 0.08, "n_labels": 3,
                                                      "color": "#192b43", "fmt": "%.1f"}, **kwargs)
        self._actor.prop.interpolation = "phong"

    def set_color(self, color):
        if color not in ("species", "sz"):
            raise ValueError("Color must be species or sz.")
        self.color = color
        self._add_arrows()
        self.plotter.render()

    def set_view(self, view):
        if view not in ("top", "oblique"):
            raise ValueError("View must be top or oblique.")
        self.view = view
        if view == "top":
            self.plotter.view_xy()
        else:
            self.plotter.view_vector((1.0, -1.6, 1.4), viewup=(0, 0, 1))
        self.plotter.reset_camera(bounds=self.bounds)
        self.plotter.camera.parallel_scale = self._fit_scale(self.plotter.window_size)
        self.plotter.render()

    def _fit_scale(self, size):
        # Fit in camera coordinates instead of using VTK's bounding sphere.
        # Reserve an arrow-length envelope in every direction, independent of
        # the saved frame, so playback does not change the framing.
        camera = self.plotter.camera
        right = np.cross(camera.direction, camera.up)
        right /= np.linalg.norm(right)
        up = np.cross(right, camera.direction)
        d = self.result.spacing_m * 1e9
        grid_size = d * np.maximum([self.result.length - 1, self.result.width - 1], 1)
        span = np.abs([right[:2], up[:2]]) @ grid_size + 2 * d * self.settings.arrow_scale
        aspect = max(size[0], 1) / max(size[1], 1)
        # Leave narrow top/bottom strips for the status, axes and legend.
        return max(span[1] / 0.88, span[0] / aspect) / (2 * 0.97)

    def _resize_camera(self, *_):
        size = tuple(self.plotter.window_size)
        if size != self._window_size:
            # Retain manual rotation, pan and relative zoom through maximizes
            # and panel resizes; only compensate for the changed aspect ratio.
            self.plotter.camera.parallel_scale *= self._fit_scale(size) / self._fit_scale(self._window_size)
            self._window_size = size

    def _safe_frame(self, index):
        try:
            self.set_frame(index)
        except ResultError as exc:
            self.playing = False
            warnings.warn(str(exc), stacklevel=2)
            self._text.SetInput(f"Cannot display frame {index}\n{exc}")
            self.plotter.render()

    def toggle_play(self):
        if self.result.n_frames < 2:
            return
        if not self.playing and self.frame_index == self.result.n_frames - 1:
            self._safe_frame(0)
        self.playing = not self.playing
        self._update_text()
        self.plotter.render()

    def tick(self, *args):
        if self.playing:
            if self.frame_index >= self.result.n_frames - 1:
                self.playing = False
                self._update_text()
                self.plotter.render()
            else:
                self._safe_frame(self.frame_index + 1)

    def step(self, delta):
        self.playing = False
        self._safe_frame(min(max(0, self.frame_index + delta), self.result.n_frames - 1))

    def add_controls(self):
        if self._controls:
            return
        self._controls = True
        p = self.plotter
        if self.result.n_frames > 1:
            def seek(value):
                self.playing = False
                self._safe_frame(int(round(value)))
            self._slider = p.add_slider_widget(seek, (0, self.result.n_frames - 1),
                                               value=self.frame_index, title="Saved frame",
                                               pointa=(0.38, 0.035), pointb=(0.63, 0.035),
                                               color="#36526c", title_height=0.012, fmt="%.0f",
                                               slider_width=0.012, tube_width=0.004)
            slider_rep = self._slider.GetRepresentation()
            slider_rep.SetSliderLength(0.015)
            slider_rep.SetEndCapWidth(0.015)
            slider_rep.SetLabelHeight(0.012)
        p.add_text("Space: play/pause   |   Left/Right: step   |   C: color   |   T: camera   |   Q: close",
                   position=(0.19, 0.065), viewport=True, font_size=10, color="#526174", name="controls")
        p.add_key_event("space", self.toggle_play)
        p.add_key_event("Right", lambda: self.step(1))
        p.add_key_event("Left", lambda: self.step(-1))
        p.add_key_event("c", lambda: self.set_color("sz" if self.color == "species" else "species"))
        p.add_key_event("t", lambda: self.set_view("top" if self.view == "oblique" else "oblique"))
        p.iren.add_observer("TimerEvent", self.tick)
        self._update_text()

    def show(self):
        if not self._owns_plotter:
            raise RuntimeError("The embedding application owns the event loop.")
        self.add_controls()
        self.plotter.iren.initialize()
        self._timer_id = self.plotter.iren.create_timer(max(1, round(1000 / self.settings.fps)))
        self.plotter.show(title="ASTRO spin viewer", auto_close=False)

    def image(self):
        return self.plotter.screenshot(return_img=True)

    def rendering_settings(self):
        return {**asdict(self.settings), "color": self.color, "view": self.view,
                "width": self.plotter.window_size[0], "height": self.plotter.window_size[1],
                "controls_visible": self._controls,
                "camera_position": [list(v) for v in self.plotter.camera_position],
                "parallel_projection": bool(self.plotter.camera.parallel_projection),
                "parallel_scale": float(self.plotter.camera.parallel_scale),
                "spin_z_range": [-1, 1], "site_order": "C: length varies fastest",
                "coordinates": "x=l*d; y=(W-1-w)*d; z=0; displayed in nm"}

    def close(self):
        if self._resize_observer is not None:
            self.plotter.render_window.RemoveObserver(self._resize_observer)
            self._resize_observer = None
        if self._timer_id is not None and self.plotter.iren is not None:
            self.plotter.iren.destroy_timer(self._timer_id)
            self._timer_id = None
        if self._owns_plotter:
            self.plotter.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
