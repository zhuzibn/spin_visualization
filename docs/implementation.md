# ASTRO viewer implementation and verification

This is the historical report for the initial reader/CLI delivery. The later
desktop application and additional checks are documented in [GUI verification](gui.md).

Completed 2026-11-30 under the user-approved `plan.md` v1. The approval included
the separate local Git repository and its project-local dependency installation.
No commit, push, remote creation, solver change or simulation run was requested
or performed. The independent repository is on an unborn `main` branch.

## Delivered behavior and ownership

- `reader.py`: versioned production and benchmark MAT readers, schema/units/time
  checks, raw frame validation, species/site mapping, metadata summary and context
  management. HDF5 trajectory fields stay on disk until the selected frame is read.
- `viewer.py`: 3D arrow glyphs, fixed species/spin-z color modes, stable camera,
  frame slider, keyboard controls, playback and image capture. The viewer owns
  mesh normals explicitly so updating a frame updates the actor's actual mesh.
- `export.py`: PNG and H.264 MP4 export to fresh paths, matching JSON sidecars,
  movie endpoint inclusion and restoration of the prior frame. Encoders close
  before failed exports clean up their exclusively created files.
- `cli.py` / `__main__.py`: `spin-view`, metadata-only and whole-trajectory checks,
  interactive viewing and headless export commands with concise input errors.
- `pyproject.toml` / `uv.lock`: reproducible dependencies; `.venv` remains local.
- README/AGENTS/CHANGELOG: commands, Custom parameters example, ownership,
  validation requirements and resulting behavior. Workspace README/CHANGELOG
  register the new independent repository.

That initial delivery did not add a Qt application, web front end, generic MAT
deserializer, exchange visualization, new physics, other-model adapter or
physical crystal reconstruction.

## Data and scientific boundary

The source is Class 3, a simplified RE/Gd–TM/FeCo fixed-length LLG/LLGS model.
This project consumes its results; it does not implement an equation family.
Material/drive parameters, Hamiltonian terms, effective fields, torques, noise,
initialization and integration are unchanged and outside this task.

Both readers preserve Cartesian spin components and exact saved timestamps.
Source arrays are `(W,L,time)`, `1=RE/Gd`, `0=TM/FeCo`. With zero-based `(w,l)`,
the display position is `(l*d, (W-1-w)*d, 0)` in metres, converted to nm.
This reverses site positions along width without negating spin y. The common
flattening order is C, with length varying fastest. The coordinate origin is a
translation of ASTRO's existing display convention. No bonds or replicas are
inferred; periodic/open is reported as source metadata.

Spins must be finite and have norm error at most `1e-8`; no normalization is
applied. Production units, array order, initial frame, repeated timestamps and
effective display geometry are checked. Benchmarks retain their separate version
1.0 contract. Both require a zero initial timestamp and increasing saved times.
Metadata/initial-frame checks occur at open; subsequent raw frames are checked
when read, or all at once through `--check-all`.

The scene is labeled a simulation grid. ASTRO's exact material/crystal-source
attribution remains unresolved in its own result metadata. This does not block
rendering its existing arrays, but the result is not a validated atomic crystal
structure. Neighbor shells, crystallographic basis, magnetic moments and energy
observables are not introduced here.

## Environment

Verification used WSL/Linux, Python **3.10.12**, uv **0.10.0**, PyVista **0.49.3**,
VTK **9.7.2**, NumPy **2.2.6**, SciPy **1.15.3**, h5py **3.16.0**, ImageIO
**2.38.0**, imageio-ffmpeg **0.8.2**, and pytest **9.2.0**. The graphics window
reported `vtkXOpenGLRenderWindow`. These checks do not establish GPU acceleration
or performance at larger lattice sizes.

The default uv cache was read-only in the sandbox. Installation succeeded with:

```bash
UV_CACHE_DIR=/tmp/spin-visualization-uv-cache uv sync --python /usr/bin/python3 --extra test
```

The following repeat checks succeeded without downloading new packages:

```bash
UV_CACHE_DIR=/tmp/spin-visualization-uv-cache uv sync --locked --offline --python /usr/bin/python3 --extra test
UV_CACHE_DIR=/tmp/spin-visualization-uv-cache uv pip check --python .venv/bin/python
```

uv checked 42 installed packages and reported all compatible. The lockfile also
contains resolution alternatives for other supported Python versions; those
environments were not executed here.

## Verification results

Run from the new repository root:

```bash
MPLCONFIGDIR=/tmp/spin-vis-mpl MESA_SHADER_CACHE_DIR=/tmp/spin-vis-mesa \
  .venv/bin/python -m pytest -q
```

Result: **34 passed**. Checks include asymmetric non-square fixtures in both MAT
containers and both schemas; explicit site coordinates and component vectors;
single-frame handling; missing/bad versions, dimensions, species, spacing, units,
initial states and clocks; nonfinite/non-unit spins; truncated files; frame and
selection bounds; same-actor geometry/scalar updates; camera retention; slider
events and playback endpoints; actual-size sidecars after resizing; PNG/MP4
decode; output collisions; failed-movie cleanup and input preservation.

Independent read-only review covered the source contracts, mapping, rendering,
controls, CLI and export behavior. Its actionable findings were corrected and
covered by the tests above. Code review is supplementary to executed checks.

Final Git whitespace checks passed in both changed repositories. All 19 new
source/documentation/manifest files also passed a new-file whitespace check;
Python syntax and local documentation links passed. Staged lists are empty.
ASTRO remains clean, and the unrelated pre-existing quality-matrix edit in the
workspace repository is preserved byte-for-byte.

Two existing result files were then read and **every frame** validated:

| File relative to `atomistic_v2` | Shape `(W,L,T)` | Species counts Gd / TM | Saved times |
| --- | --- | --- | --- |
| `benchmark/baseline/current/output/baseline_result.mat` | 20 × 30 × 101 | 60 / 540 | 0 to 2e-12 s |
| `benchmark/candidates/interface-56c04a94-d075-4d63-babb-56df65f81d48/result.mat` | 4 × 8 × 13 | 3 / 29 | 0 to 4.8e-15 s |

The first is a MAT v5-container benchmark version 1.0; the second is a native
MATLAB v7.3-container production schema 2.0 file. Both record `d=4e-10 m` and
open boundaries. These are observations of existing files, not adopted new
material values. Reproduce the data checks with:

```bash
.venv/bin/spin-view ../atomistic_v2/benchmark/baseline/current/output/baseline_result.mat --check-all
.venv/bin/spin-view ../atomistic_v2/benchmark/candidates/interface-56c04a94-d075-4d63-babb-56df65f81d48/result.mat --check-all
```

SHA-256 values before and after visualization matched:

```text
benchmark:  69366c60e8deea7e330bb484e04732420f7bef547282baa2b4e4bee9a66d6c9c
production: 93fc5e761538ab58ca0bab66a8850307f11f8d23bad9202cdf5037d02d0e603e
```

## Images, movie and interactive checks

The README export commands were executed with fresh paths under
`outputs/demo-20261130/`. These are local ignored artifacts, not tracked assets:

- [Species view at 1 ps](../outputs/demo-20261130/astro-species.png).
- [Top spin-z view at 2 ps](../outputs/demo-20261130/astro-top-sz.png).
- [Spin-z movie](../outputs/demo-20261130/astro-dynamics.mp4).
- [Production view with controls](../outputs/demo-20261130/production-controls.png).

The movie used `--color sz --frame-step 5 --fps 10` and default image size
1440 × 1000. Decoding confirmed **21 frames at 10 FPS**, source indices
`0,5,...,100`, and physical timestamps from 0 to 2 ps. First/middle/last decoded
frames were inspected, along with the standalone images. Legends, component
colors, arrow orientation, physical time labels and camera framing were checked.
The generated JSON files record the exact rendering and source metadata.

Native GUI verification used `SpinViewer(..., off_screen=False)`, added controls,
and invoked VTK key events for C, T and Right. These changed color to spin z,
camera to top, and the frame to 1. `viewer.show()` ran the actual native event
loop with a repeating timer; an observer recorded frames **[2,3,4,5,6]**, captured
the view, and terminated the window. This completed without VTK errors. Slider
events, stopping/restarting and stepping are also covered by automated tests.
This verifies native event routing and timer operation; no claim is made about
manual user mouse testing or desktop environments on other computers.

## Limitations and source references

- Native MATLAB reloading/comparison was unavailable: the configured launcher
  points to a missing `D:/Program Files/MATLAB/R2024b/bin/matlab.exe`. Existing
  MATLAB-written files, source contracts and explicit synthetic expected values
  provided the reader evidence; no MATLAB test or solver run is claimed.
- Only ASTRO's two documented schemas are supported. Other simulation projects
  and unversioned full-workspace MAT files are intentionally rejected.
- Older MAT containers load selected full trajectories into memory. HDF5 frames
  are read on demand, but displayed arrows still require glyph geometry. Large
  3D/distributed performance is unmeasured. Spatial/frame strides only affect
  presentation, and can omit detail.
- ViewSettings plus sidecar camera values reproduce the recorded view; an
  automatic sidecar import command is not part of this release.

Authoritative implementation references (source checkout `2cd52c0`):

1. [ASTRO instructions](../../atomistic_v2/AGENTS.md), Numerical and Domain
   Conventions, and [README](../../atomistic_v2/README.md), Production output.
2. [Production builder](../../atomistic_v2/astro_build_production_result.m),
   schema/units/array order, raw norm assertion, initial frame and limitations.
3. [Serializer](../../atomistic_v2/astro_save_payload.m), v7.3 output.
4. [Benchmark runner](../../atomistic_v2/benchmark/run_baseline_benchmark.m),
   saved fields and `benchmark_matrix_figure` width reversal; [comparator](../../atomistic_v2/benchmark/compare_to_baseline.m), clock requirements.
5. The equations repository's
   [spintronic_methods.tex](/mnt/c/Users/zzf-m/OneDrive/presentations/equations/spintronic_methods.tex),
   `sections/hamiltonian.tex` and `sections/llg_equation.tex` were consulted for
   unit-spin versus magnetic-moment and field/torque conventions only. No
   scientific formula or crystallographic construction was implemented.
6. Official [PyVista glyph](https://docs.pyvista.org/api/core/_autosummary/pyvista.DataSetFilters.glyph.html),
   [slider](https://docs.pyvista.org/api/plotting/_autosummary/pyvista.Plotter.add_slider_widget.html)
   and [timer](https://docs.pyvista.org/api/plotting/_autosummary/pyvista.RenderWindowInteractor.create_timer.html)
   documentation, and [SciPy loadmat](https://docs.scipy.org/doc/scipy/reference/generated/scipy.io.loadmat.html).

No research-paper or presentation-library records were used: this was software
visualization of an existing result contract, not a new scientific model.
