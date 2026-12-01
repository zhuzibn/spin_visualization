# ASTRO desktop GUI implementation and verification

Completed 2026-11-30 under approved plan v2. The user first approved the desktop
GUI and project-local Qt packages, then separately approved the missing Ubuntu
X11 libraries. Repository: `D:\Git_control\spin_dynamics\spin_visualization`
(WSL: `/mnt/d/Git_control/spin_dynamics/spin_visualization`). No commits, pushes,
solver changes, source-result changes or numerical simulations were made.

## Delivered behavior and decisions

- `spin-gui [result.mat]` opens the optional PySide6 application. `gui.py` keeps
  Qt imports out of the existing reader and CLI paths; `gui_window.py` owns the
  window, dialogs, controls, Qt event loop and playback timer.
- The left panel controls file loading, color, species selection, spatial
  stride, arrow scale, camera presets, image size and movie range/step. The
  bottom timeline provides seeking, exact recorded time, playback and FPS.
- A `QtInteractor` hosts the existing `SpinViewer`; the viewer closes only
  plotters it creates. The host uses Qt controls exclusively and never adds
  the standalone viewer's VTK keyboard/slider/timer controls.
- Inputs and selections are validated before clearing the working scene.
  Renderer-construction failure restores the previous reader, frame and camera;
  rejected candidate readers close. File loading and display changes pause
  playback. Changing filters/arrow scale/color preserves the camera; choosing
  a camera preset or reset intentionally resets its framing.
- PNG and MP4 export use an independent offscreen `SpinViewer`, copying the
  current camera and parallel scale. Export does not resize or seek the embedded
  view. The aspect ratio may change horizontal framing at fixed parallel scale.
- Movie progress/cancellation callbacks run on the caller's thread. Qt processes
  events between frames while the panel, timeline and viewport are disabled.
  File loading, seeking, timer advancement and nested export also have explicit
  guards. Closing the main window requests cancellation and defers teardown.
  The encoder closes before partial files created by that invocation are removed.
- The renderer heading is right-aligned so it fits smaller embedded viewports.
  Existing CLI behavior, protected destinations and source/setting JSON sidecars
  are retained. The package remains the uncommitted 0.1.0 development tree;
  the GUI change is recorded as Unreleased in the changelog.

## Scientific boundary and evidence

This remains a Class 3 simplified atomistic RE/Gd–TM/FeCo result consumer. It
adds no dynamical equations, Hamiltonian, field, torque, material parameters,
stochastic convention, integrator or crystal construction. The displayed
geometry is a simulation grid, not a validated crystal structure.

Unchanged contracts: `(W,L,time)`, `1=RE/Gd`, `0=TM/FeCo`, display coordinates
`(l*d,(W-1-w)*d,0)`, unmodified Cartesian spin components, and exact saved times.
Positions are shown in nm, physical time in ps, and spins remain dimensionless.
FPS affects presentation only. Invalid spins are never normalized silently.

The [initial implementation report](implementation.md#data-and-scientific-boundary)
preserves the source locators and model limitations. Its equation review used
`spintronic_methods.tex`, `sections/hamiltonian.tex` and
`sections/llg_equation.tex` under
`/mnt/c/Users/zzf-m/OneDrive/presentations/equations`. No new equation or material
claim was needed for this GUI change; these files were not modified. No new
paper, physical structure or exchange-topology evidence was introduced.

Software references: [PyVistaQt embedding](https://qt.pyvista.org/usage.html)
and [Qt for Python setup](https://doc.qt.io/qtforpython-6/gettingstarted.html).
Installed library source and runtime checks established the actual behavior.

## Environment and resolved display prerequisite

Python 3.10.12; PyVista 0.49.3; VTK 9.7.2; PySide6 6.12.0;
PyVistaQt 0.11.4; QtPy 2.4.3. Dependencies are defined in `pyproject.toml` and
locked in `uv.lock`; `.venv` remains machine-local and ignored.

Project setup used:

```bash
UV_CACHE_DIR=/tmp/spin-visualization-uv-cache uv sync --python /usr/bin/python3 --extra test --extra gui
```

The following install was separately approved:

```bash
sudo apt-get install --no-install-recommends libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
```

`sudo` was unavailable without a password, so the exact same package operation
was completed through the approved WSL root-user invocation:

```bash
/mnt/c/Windows/System32/wsl.exe -d Ubuntu-22.04 -u root -- apt-get install -y --no-install-recommends libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
```

Result: eight new packages (including `libxcb-util1` and `libxcb-xkb1`), zero
upgrades/removals; 111 kB downloaded and 502 kB additional installed size.
The native `xcb` smoke check then rendered 800×600 at benchmark frame 50 (1 ps).

Before installation, `ldd` identified the missing X11 libraries. A Wayland probe
gave a black embedded viewport and a VTK window-ID error. Qt-offscreen/X11 gave
`BadWindow`, and an EGL embedding probe crashed while rendering. These probes
are not supported GUI backends. Linux launch therefore defaults to Qt `xcb`;
the existing standalone offscreen CLI renderer remains separately supported.

## Verification gates

| Stage | Evidence | Result |
| --- | --- | --- |
| Shared renderer and dependencies | Borrowed plotter remains open; competing event loop rejected; native X11 Qt render | Passed |
| Controls and file loading | Real benchmark; Qt signals/buttons/timer; filters, camera, frame/time synchronization; failed input and injected renderer failure | Passed |
| Exports and cancellation | Requested dimensions/camera, decoded frames/timestamps, endpoint inclusion, occupied output, Cancel button and close-during-export cleanup | Passed |
| Integration and review | Full suite, real MAT v5 and HDF5 inputs, inspected images/layout diagnostics, source hashes, read-only review and repository checks | Passed |

Full suite command and result:

```bash
QT_API=pyside6 QT_QPA_PLATFORM=xcb MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python -m pytest -q
# 41 passed in 11.57s
```

The six GUI tests cover successful controls, corrupt-frame recovery, rollback
after an injected renderer failure, export/camera/time/reader lifetime,
single-frame data and file dialogs, and the actual progress dialog Cancel button.
Temporary fixture inputs are asymmetric and include nonuniform saved times.
Qt test cleanup explicitly deletes the window before the application, avoiding
a teardown crash observed during initial test development.

An independent read-only verifier found no definite implementation defect and
requested a renderer-failure rollback test; that test was added and passed.
No agent independently reimplemented or numerically validated the physics.

### Real files and inspected local artifacts

Both sources remained read-only, with these unchanged SHA-256 hashes:

| Source, relative to the workspace | SHA-256 |
| --- | --- |
| `atomistic_v2/benchmark/baseline/current/output/baseline_result.mat` | `69366c60e8deea7e330bb484e04732420f7bef547282baa2b4e4bee9a66d6c9c` |
| `atomistic_v2/benchmark/candidates/interface-56c04a94-d075-4d63-babb-56df65f81d48/result.mat` | `93fc5e761538ab58ca0bab66a8850307f11f8d23bad9202cdf5037d02d0e603e` |

A native Qt event-loop probe opened the 20×30×101 benchmark, changed frame/color,
and delivered mouse drag events that changed the camera. It exported frame 50
as a 1200×800 PNG and frames `0,5,…,100` as an 800×600, 10 FPS MP4. Decoding
confirmed 21 frames; sidecar timestamps matched the saved source values.
The selected GUI frame remained 50. The same window then opened the 4×8×13
production HDF5 result and exported frame 6 at `t = 0.0024 ps` in top view.

The local probe was run with:

```bash
QT_API=pyside6 QT_QPA_PLATFORM=xcb MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python /tmp/spin-gui-real-check.py
```

Its script is preserved locally at `outputs/gui-demo-20261130/verify_gui.py`;
choose a fresh output directory before repeating it. The ignored output folder
also contains `verification.json`, `benchmark-frame50.png`,
`benchmark-dynamics.mp4`, `production-frame6.png`, media sidecars, decoded movie
frames and GUI layout diagnostics. These generated artifacts are local evidence,
not tracked source files. The panels, rendered scene, production PNG and decoded
middle movie frame were visually inspected.

WSLg screen capture returned a black image, and `QWidget.grab()` could not capture
the native VTK child correctly. The whole-window diagnostic images therefore
combine the actual Qt widget raster with the actual VTK framebuffer at its widget
position. They are labeled diagnostics, not direct desktop screenshots. Native
Qt mouse/button/timer events were tested programmatically; no human desktop
usability session or native-Windows run is claimed.

## Control-font readability update

On 2026-11-30, increased window control/timeline text from the tested system
default of 9 points to 12 points, the title to 15 points and help text to
11 points. Widened the initial settings-panel allocation from 310 to 400 pixels
with a 380-pixel minimum. A native Qt check confirmed 12-point fonts on the
inputs, selectors, buttons and timeline, a 398-pixel panel interior, and no
horizontal scrolling. The actual panel and timeline captures in
`outputs/gui-font-20261130/` were visually inspected. The full suite command
above passed again: **41 passed in 10.71s**. No new dependencies or physics
changes were needed.

The subsequent file-picker report revealed that separate Qt dialogs still used
the application's 9-point default. The launcher now applies the main window's
12-point font to the application before showing it. A probe through the actual
GUI entry point opened the real file picker and confirmed its file list, column
headers, sidebar, filename field, buttons and labels changed from 9 to 12 points.
The resulting `outputs/gui-font-20261130/file-dialog-after.png` was visually
inspected; the full regression suite passed again: **41 passed in 11.70s**.

## Limits and repository state

- A working graphics session is required for the GUI and its Qt tests. On this
  WSL setup use X11/WSLg; Wayland-only embedding was not successful.
- The WSL GUI defaults to software OpenGL for compatibility with the observed
  Intel D3D12 display failure. The viewport fix and native verification are
  documented below; large scenes may render more slowly on the CPU.
- Cancellation is handled between frames; it cannot interrupt a frame currently
  being rendered or the encoder's final close operation. An operating-system
  forced kill cannot guarantee cleanup.
- Large-dataset performance and all available output resolutions are unbenchmarked.
  HDF5 remains frame-lazy, but glyph geometry is rebuilt for displayed sites.
- Physics, crystal attribution and MATLAB execution were outside this UI task.
- The existing unrelated workspace quality-matrix edit was preserved with hash
  `fdda7a0ef4d2727cd152a2c296da50b4f3e5627e564e74758ebe30a89d30f3b4`.
- This independent repository remains uncommitted on unborn `main`; no staged
  files or remotes were added. Generated media and environments remain ignored.

Documentation impact: README setup/commands/controls/Custom parameters,
CHANGELOG feature entry, this report, the historical report's scope note, and
the completed-task link in `plan.md`.

## WSLg black viewport fix

The user reported a fully black viewport despite a loaded result and working
frame/time controls. Investigation on 2026-11-30 established an environment
difference missed by the original tests:

| Execution environment | OpenGL renderer | Visible viewport |
| --- | --- | --- |
| Restricted sandbox | llvmpipe (LLVM 15.0.7, 256 bits), Mesa OpenGL 4.5 | Visible |
| Normal WSL environment | D3D12 (Intel(R) Graphics), Microsoft/Mesa OpenGL 4.2 | Black |
| Normal WSL using the fixed launcher | llvmpipe (LLVM 15.0.7, 256 bits), Mesa OpenGL 4.5 | Visible |

Both used Mesa `23.2.1-1ubuntu3.1~22.04.4` and `vtkXOpenGLRenderWindow`.
The sandbox hid `/dev/dxg`, so its successful renders did not validate the
hardware-backed WSL application. Normal-WSL diagnostic execution was separately
approved after requesting device access inside the sandbox failed. Disabling
anti-aliasing and using FXAA both left the Intel viewport black, so neither was
adopted. The exact lower-level driver/presentation defect was not established.

`gui.py` now defaults `LIBGL_ALWAYS_SOFTWARE=1` when running on Linux with
`WSL_DISTRO_NAME`, before creating any Qt/VTK graphics context. This setting is
local to the launched GUI process; explicit environment overrides are respected.
The scene, anti-aliasing, image/movie settings and source data are unchanged.
The compatibility tradeoff is CPU rendering performance on large scenes.

The new regression launches the actual GUI entry point in a subprocess with the
renderer variable initially absent, checks that the real OpenGL backend is a
software renderer, seeks a fixture frame and checks the rendered image. Suite:

```bash
QT_API=pyside6 QT_QPA_PLATFORM=xcb MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python -m pytest -q
# 42 passed in 17.40s
```

Normal-WSL verification used these commands outside the restricted sandbox:

```bash
MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python /tmp/spin-graphics-backend.py
QT_API=pyside6 QT_QPA_PLATFORM=xcb MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python /tmp/spin-screen-variants.py baseline-max
QT_API=pyside6 QT_QPA_PLATFORM=xcb MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa .venv/bin/python /tmp/spin-fixed-native-probe.py
python3 /tmp/capture-spin-window.py no-aa
```

The capture helper found only the named probe window using Windows APIs and
captured its visible screen rectangle. Its final image is a **direct Windows
capture**, not the composed Qt/VTK diagnostic used in the original delivery.
The fixed maximized window visibly displays the benchmark spins at frame 37,
`t = 0.74 ps`. The checked viewport region had zero black pixels, compared with
an entirely black region in the Intel FXAA/no-AA probes. The fixed GUI also
exported an 800×600 PNG at frame 37 and a decoded five-frame, 800×600 MP4 covering
frames 35–39, retaining the selected frame afterward.

Local ignored evidence is in `outputs/black-screen-check/`: the direct
`fixed-native-window.png`, `fixed-frame37.png`, `fixed-frames35-39.mp4`, JSON
sidecars and diagnostic captures. The fixed-launch probe script is copied there
as `verify_fixed_gui.py`; use fresh output paths before repeating its exports.
The original source hashes remain unchanged. No dependency, system-driver,
solver or model change was made for this fix. Project `AGENTS.md` now requires
viewport verification to distinguish sandbox and user graphics backends.
