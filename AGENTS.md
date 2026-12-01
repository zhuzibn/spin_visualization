# Spin visualization

This independent repository consumes saved ASTRO results. It owns readers,
rendering, controls and exports; physics solvers and accepted results belong to
the sibling simulation repositories and must remain unchanged.

- Use this project's `.venv` and tracked `pyproject.toml`/`uv.lock`. Recreate the
  environment on each computer with `uv sync --locked --extra test`.
- Preserve ASTRO's `(W,L,time)` arrays, `1=RE/Gd`, `0=TM/FeCo`, Cartesian spin
  components and saved times. Reverse display width positions, never spin y.
- The displayed lattice is a simulation grid, not a validated crystal structure.
- Never normalize bad inputs silently, infer frames from runtime, or equate
  average unit spin with magnetic-moment-weighted magnetization.
- Open results read-only. Exports must reject existing files and use fresh paths.
  Keep generated media and source trajectories out of version control.
- Run `.venv/bin/python -m pytest` after reader, mapping, control or export changes.
  Inspect a real rendered image for rendering changes. Report desktop interaction
  separately from offscreen and callback checks.
- For viewport/rendering changes, record the actual OpenGL renderer and verify
  the visible window in the user's graphics environment. Sandbox rendering may
  use a different backend; framebuffer images alone do not verify presentation.
- Check `git diff --check`, `git diff --cached --check`, and the staged file list.
- Update `CHANGELOG.md` for meaningful behavior changes or significant fixes,
  following the global changelog policy. Group related edits into one entry.

Document user-facing commands and controls in README.md, including a complete
`Custom parameters` example. Record verification evidence and limitations in
`docs/`; keep `plan.md` for active work and links to completed reports.
