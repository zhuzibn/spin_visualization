# Viewport framing verification

2026-12-04. Display-only change requested to enlarge the circled simulation grid.
The reader, saved Cartesian components, coordinate mapping, source results and
physics repositories remain unchanged.

## Behavior

The old camera reset fitted a bounding sphere, leaving substantial empty space.
The new parallel-camera fit projects the simulation-grid extents onto the
camera's right/up directions, adds an arrow-length envelope, and accounts for
the viewport aspect ratio. The envelope stays fixed across saved frames to
avoid zoom changes during playback. It targets 97% of the limiting available
dimension, with 6% top and bottom strips reserved for annotations.

Opening a file, changing camera presets and resetting the camera use this fit.
Viewport resize scales the camera by the ratio of the new/old fits, retaining
manual rotation, pan and relative zoom. Resize observers are removed when a
scene closes, including replacement after a failed GUI load.

Status information uses two compact lines at the top. Species legends and the
horizontal spin-z bar sit along the bottom. Axis labels use a fixed screen
size. The CLI slider is smaller and sits in the footer, below its keyboard help.

The target concerns the projected extent within the viewport, not the total
window area. A tilted rectangular plane cannot fill both dimensions without
cropping or distortion. Controls occupy a separate panel. Actual arrow extent
varies with frame, arrow scale and grid dimensions; the conservative envelope
can leave extra space for small or sparse grids. Manual zoom can still crop a
scene. GUI exports continue to copy the selected camera; changing export aspect
ratio retains the documented possibility of horizontal cropping.

## Real benchmark and desktop evidence

Read-only input:
`../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat`,
20 × 30 sites, frame 100, saved time 2 ps.

At a 2136 × 1378 viewport, projecting every rendered arrow vertex gives:

| Camera | Width occupied | Height occupied |
| --- | ---: | ---: |
| Previous reset and 0.97 zoom | 58.42% | 50.40% |
| New fit | 93.38% | 80.57% |

New normalized display-coordinate ranges were x = [-0.9257, 0.9419],
y = [-0.8120, 0.7993], and depth = [0.2377, 0.6383]. All arrow vertices
therefore remained within the viewport and clipping planes.

The actual GUI entry point was launched with its existing WSL software-rendering
default. A maximized WSLg window was captured directly from Windows using
`CopyFromScreen` restricted to the named verification window. The capture was
visually inspected: the enlarged grid, controls, annotations and timeline were
visible. This is a desktop capture, not a composition of widget/framebuffer
images. The probe used Qt callbacks to maximize and seek; no human interaction
session or native-Windows Python/VTK run is claimed.

Actual backend: `vtkXOpenGLRenderWindow`, Mesa
`llvmpipe (LLVM 15.0.7, 256 bits)`, OpenGL
`4.5 (Core Profile) Mesa 23.2.1-1ubuntu3.1~22.04.4`. The probe was launched from
the sandbox into the user's WSLg desktop; no hardware-renderer verification is
claimed. The existing launcher uses this software fallback in normal WSL too.

Ignored local evidence under `outputs/framing-20261204/` includes
`desktop-window.png`, `desktop-framebuffer.png`, `desktop-metrics.json`,
`comparison.json`, `verify_gui.py`, `capture_window.ps1`, inspected top/oblique
and spin-z renders, and `cli-controls-final-v2.png`. These generated artifacts are
not tracked. The source SHA-256 remains
`69366c60e8deea7e330bb484e04732420f7bef547282baa2b4e4bee9a66d6c9c`, matching the
previous verification report.

## Automated checks

```bash
QT_API=pyside6 QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python -m pytest -q
git diff --check
git diff --cached --check
git diff --cached --name-only
```

Regression coverage includes all existing reader, controls and export checks,
plus full-mesh projection checks for top/oblique cameras at 1600 × 1000,
1000 × 1600 and 2000 × 600, reversed saved spins without camera movement,
and a resize round trip after manual rotation/zoom. The alternating synthetic
fixture occupies at least 89% of the available limiting dimension (89.87% in
top view); the fixed envelope also covers directions absent from that frame.
The real benchmark independently satisfies the requested greater-than-90%
width target. No new dependencies were needed.

Final suite: **49 passed**. Both diff whitespace checks passed; the staged file
list was empty. No commit or push was made.
