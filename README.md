# Spin visualization

A Python + PyVista viewer for saved **ASTRO (`atomistic_v2`)** trajectories.
Inspect 3D spin arrows, color by species or spin z, navigate recorded frames,
and export reproducible PNG images and MP4 movies. Simulation files are read-only;
MATLAB and a simulation GPU are not required for viewing.

The displayed lattice is ASTRO's **simulation grid**, not a validated crystal
structure. Spin components remain unchanged. This viewer neither integrates
equations nor evaluates energies or magnetic-moment-weighted magnetization.

## Setup

Use Python 3.10 or newer and [uv](https://docs.astral.sh/uv/). From this repository:

```bash
uv sync --locked --python 3.10 --extra test
```

This creates `.venv` from `pyproject.toml` and `uv.lock`. Recreate it separately on
each computer; never copy or commit `.venv`. PyVista/VTK is the largest dependency.
For viewing only, omit `--extra test`. A working OpenGL display is needed for the
interactive window; offscreen rendering also needs a supported graphics backend.

For the desktop control panel, include the optional GUI packages:

```bash
uv sync --locked --python 3.10 --extra test --extra gui
```

On Ubuntu/WSL, Qt's X11 plugin also needs these system libraries (already
installed on the development machine with user approval):

```bash
sudo apt-get install --no-install-recommends libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
```

The GUI uses Qt's `xcb` platform on Linux because the embedded VTK window needs
X11. WSLg supplies that display; a Wayland-only Qt platform was not compatible
with the tested VTK build. Native Windows does not need these Ubuntu packages.

On WSL, `spin-gui` also defaults to Mesa software OpenGL to avoid a black
embedded viewport observed with Intel D3D12 graphics. This affects only the GUI
process and retains the same rendering settings; large scenes may play more
slowly. An explicitly set `LIBGL_ALWAYS_SOFTWARE` value is respected. Restart
an already-open GUI after updating so the graphics setting takes effect.

Commands below use WSL/Linux. On native Windows, replace `.venv/bin/spin-view`
with `.venv\Scripts\spin-view.exe`, `.venv/bin/spin-gui` with
`.venv\Scripts\spin-gui.exe`, and `.venv/bin/python` with
`.venv\Scripts\python.exe`. WSL needs a working graphical session such as WSLg.

In a restricted environment with a read-only default uv cache, use a writable
cache, for example `UV_CACHE_DIR=/tmp/spin-visualization-uv-cache uv sync --locked
--python /usr/bin/python3 --extra test`. This was the installation route tested
here; the ordinary environment does not need that override.

## Desktop GUI

Controls and Qt file dialogs use a 12-point font, with a wider settings panel
for readability.

From `D:\Git_control\spin_dynamics\spin_visualization` (WSL path below):

```bash
cd /mnt/d/Git_control/spin_dynamics/spin_visualization
.venv/bin/spin-gui
```

Use **Open MAT file…**, or open the existing benchmark directly:

```bash
.venv/bin/spin-gui ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat
```

| Panel | Controls |
| --- | --- |
| Display | Species/spin-z colors, site filter, spatial stride, arrow scale, top/oblique camera and reset |
| Viewport | Drag to rotate; wheel to zoom |
| Timeline | Previous/next, play/pause, frame slider and number, exact saved time and playback FPS |
| Export | Image width/height, Save PNG, movie first/last frame and frame step, Save MP4 |

Opening a file or choosing **Reset camera** fits the grid closely to the viewport,
with narrow margins for arrows and labels. The benchmark's oblique view spans
about 93% of a maximized viewport's width. This is a width/height fit, not 90% of
the total window area: the grid keeps its proportions, and controls remain
outside the viewport. Resizing or maximizing preserves manual rotation, pan and
relative zoom while adjusting the framing to the new aspect ratio.

All frame numbers start at zero. Playback stops at the final frame; pressing
Play there restarts from frame zero. FPS is a target playback rate and the
movie presentation rate, not a simulation timestep. Rendering a large scene
may make interactive playback slower; spatial stride reduces displayed sites.

Choose the current camera, color and frame, then **Save PNG…** for an image.
For a movie, choose the frame range and step, FPS and output dimensions, then
**Save MP4…**. The final selected frame is always included. MP4 requires even
dimensions. Exports preserve the camera, use a separate renderer at the requested
resolution, and contain the scene without the GUI panel. Changing the output
aspect ratio changes how much of the scene fits horizontally.

Existing output files or JSON sidecars are rejected. During movie export, use
**Cancel** to remove partial files; cancellation is checked between frames.
Closing the main window during export requests cancellation first; close it
again once the export has stopped. Controls are locked during export, and the
selected frame, viewport size and camera remain unchanged afterward.

Invalid files and empty site selections report an error and preserve the prior
working scene. Hover over the source summary to see the full input path. The
status bar shows source paths and export results.

## Open a result with the CLI

```bash
.venv/bin/spin-view /path/to/astro-result.mat
```

If this repository is next to `atomistic_v2`, its accepted benchmark is a ready
example. It is read without changing or copying the reference:

```bash
.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat
```

The viewer starts paused with the same close camera framing as the GUI. Mouse
drag rotates the scene; the wheel zooms. Resizing preserves relative zoom.

| Control | Action |
| --- | --- |
| Saved-frame slider | Seek to a saved frame |
| Space | Play/pause; restart from zero when already at the last frame |
| Left / Right | Pause and step one frame |
| C | Switch between species and spin-z colors |
| T | Switch top/oblique camera presets; reset framing |
| Q | Close the window |

Frame indices are **zero-based**. The physical time label comes directly from
the file and is displayed in ps. Playback FPS controls presentation speed; no
interpolation or dynamics is performed between frames. Red/blue species colors
mean TM/FeCo and RE/Gd respectively. Spin-z coloring uses a fixed `[-1,1]` range.
In top view a spin parallel to z can appear as a dot; the oblique view reveals
its out-of-plane direction.

## Custom parameters

Show every second width/length site, use spin-z colors and larger arrows, and
start at frame 50. Arrow scale is a fraction of the model-grid spacing, not a
physical magnetic moment or atomic radius:

```bash
.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat \
  --frame 50 --color sz --stride 2 --arrow-scale 0.95 \
  --view oblique --size 1600 1000 --fps 15
```

Use `--species gd` or `--species tm` to filter sites. Stride applies to both array
dimensions before species filtering. Empty selections fail clearly. All options
are listed by `.venv/bin/spin-view --help`; options change display only.

In the GUI, the equivalent controls are **Color: Spin z**, **Spatial stride: 2**,
**Arrow scale: 0.95**, **Camera: Oblique**, **Frame: 50**, **FPS: 15**, and export
**Width/Height: 1600/1000**. Settings apply when selected; finish typing a numeric
value with Enter or by leaving its field.

The same reader and viewer are callable from Python:

```python
from spin_visualization.reader import AstroResult
from spin_visualization.viewer import SpinViewer, ViewSettings

with AstroResult("../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat") as result:
    print(result.summary())
    spins = result.frame(50)  # (W,L,3), raw dimensionless Cartesian components
    settings = ViewSettings(color="sz", stride=2, arrow_scale=0.95)
    with SpinViewer(result, settings, frame=50) as viewer:
        viewer.show()
```

Keep the reader open while its viewer is in use. `result.positions_nm`, flattened
species, and `result.frame(k).reshape(-1,3)` share C ordering (length varies
fastest). With zero-based array indices `(w,l)`, site coordinates are
`x=l*d`, `y=(W-1-w)*d`, `z=0`, converted from metres to nm. Width positions are
reversed; Cartesian spin y is **not** negated.

## Export images and movies

Create the output directory first. Each command below runs offscreen and writes
the requested media plus a `.json` sidecar. Choose a new filename each time:

```bash
mkdir -p outputs

.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat \
  --frame 50 --color species --screenshot outputs/astro-species.png

.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat \
  --frame 100 --color sz --view top --screenshot outputs/astro-top.png

.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat \
  --color sz --frame 0 --end-frame 100 --frame-step 5 --fps 10 \
  --movie outputs/astro-dynamics.mp4
```

The movie includes the requested end frame even when `--frame-step` would skip
it. FPS is constant, while physical timestamps retain their original spacing.
MP4 uses H.264 and requires even image dimensions. Screenshots and movies use
the same camera and color settings throughout. Existing media **or sidecars**
are rejected; there is no overwrite option. Interrupted/failed ordinary exports
clean up files created by that invocation. Concurrent external replacement of
an in-progress export is not supported.

Sidecars record source path/hash, schema, dimensions, species counts, selected
frame indices and times, package versions, actual image size, camera position,
parallel scale and rendering settings. In Python, `export_png(viewer, path)`
exports the current camera, including interactive adjustments; `export_mp4`
restores the previously selected frame after export. Reapply a sidecar camera
with `viewer.plotter.camera_position = metadata["settings"]["camera_position"]`
and `viewer.plotter.camera.parallel_scale = metadata["settings"]["parallel_scale"]`.

Generated images, movies and sidecars live in ignored `outputs/` by default in
these examples. Source MAT files are not included in this repository.

## Supported inputs and validation

| Input contract | Handling |
| --- | --- |
| `astro_result`, schema `2.0` | Current production structure; units, array order, effective geometry and duplicate timestamps checked |
| `benchmark_version='1.0'` | Documented top-level ASTRO benchmark fields |
| MATLAB v7.3 / HDF5 container | Metadata and individual frames read on demand |
| Older MAT v5–v7 container | Required variables loaded with SciPy; trajectory arrays reside in memory |
| Unversioned workspace dumps or other models | Rejected; no guessing of schema, axes or clocks |

Metadata and the initial frame are validated at open. Every subsequently read
frame must contain finite real vectors with maximum unit-norm error at most
`1e-8`, matching ASTRO's production result assertion. Invalid vectors are never
silently normalized. HDF5 on-demand loading avoids a full trajectory allocation;
rendering still builds glyph geometry for the displayed sites each frame. Use
`--stride` for dense scenes; no large-dataset performance claim has been made.

Inspect metadata or check every frame without starting a graphics window:

```bash
.venv/bin/spin-view /path/to/result.mat --info
.venv/bin/spin-view /path/to/result.mat --check-all
```

`--info` validates metadata and frame zero; `--check-all` validates the whole
trajectory. Passing these checks establishes data consistency, not material
validity or solver accuracy.

## Development and verification

```bash
.venv/bin/python -m pytest
git diff --check
git diff --cached --check
```

Tests create small asymmetric MAT fixtures in temporary directories; they do not
require sibling repositories or overwrite accepted data. Rendering tests need a
working offscreen backend. If a restricted sandbox cannot write default graphics
caches, set `MPLCONFIGDIR=/tmp/spin-vis-mpl` and
`MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa` for the test process.

Qt tests skip when the GUI extra is absent. With the extra installed they need
a working desktop/X11 session; they exercise actual Qt widgets and timers.

See [the reader/viewer implementation report](docs/implementation.md) and
[GUI verification report](docs/gui.md) for tested versions, real-data checks,
sample artifacts and limitations.
See [viewport framing verification](docs/framing.md) for camera-fit measurements
and the visible WSLg window check.
