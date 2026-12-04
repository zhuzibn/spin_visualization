# Project Guidelines & Documentation

All contributors (including AI Agents) must follow these protocols. Record meaningful changes concisely under the relevant sections.

---

## Section 1: Source Code Changes (Changelog)
Update `CHANGELOG.md` for meaningful behavior changes or significant fixes,
following the global changelog policy. Group related edits into one entry.

Include meaningful features, breaking changes, and setup or migration impacts.
Skip typo fixes, formatting, behavior-preserving internal refactors, test-only
changes, and routine documentation cleanup unless project conventions require them.

Append one concise entry per logical change to the bottom of this section.
Use the fields below where useful; omit inapplicable fields:

### [vX.X.X] | YYYY-MM-DD
- **Type:** (feat | fix | change)
- **Description:** Resulting behavior and user impact.
- **Motivation:** Why was this change necessary?
- **Reference:** Optional issue, commit, or detailed project documentation.
- **Test Strategy:** How was this verified?

### [v0.1.0] | 2026-11-30
- **Type:** feat
- **Description:** Read ASTRO production schema 2.0 and benchmark version 1.0 MAT files; view spin arrows with species/spin-z colors and frame controls; export fresh PNG/MP4 files with source and rendering metadata. Includes a reproducible project-local Python environment and setup examples.
- **Reference:** [Implementation and validation](docs/implementation.md).
- **Test Strategy:** 34 focused tests; all frames in real production and benchmark files; inspected renders; native GUI timer/key events; decoded 21-frame MP4; unchanged input hashes.

### [Unreleased] | 2026-11-30
- **Type:** feat
- **Description:** Add the optional `spin-gui` desktop application with file opening, display/camera controls, a playback timeline and PNG/MP4 export dialogs. Exports retain the selected camera and viewport, reject occupied paths, and support movie cancellation with partial-file cleanup. Install the `gui` extra; Ubuntu/WSL also needs the documented Qt X11 libraries.
- **Reference:** [GUI implementation and verification](docs/gui.md).
- **Test Strategy:** Qt control, failure-recovery, export and cancellation tests; real benchmark/production files; decoded 21-frame movie and inspected GUI/render diagnostics; unchanged source hashes.

### [Unreleased — GUI readability] | 2026-11-30
- **Type:** change
- **Description:** Enlarge GUI control, timeline and Qt file-dialog text to 12 points, enlarge the heading and help text, and widen the settings panel so labels and input fields remain readable. Apply the font as the application default so separate dialogs also inherit it.
- **Test Strategy:** Existing regression suite; visual inspection of the settings panel, timeline and actual file picker; runtime checks of file-list, header, filename-field and button fonts.

### [Unreleased — WSL viewport] | 2026-11-30
- **Type:** fix
- **Description:** Fix the black embedded viewport observed with Intel D3D12 under WSLg by defaulting the WSL GUI process to Mesa software OpenGL before graphics initialization. Explicit renderer environment settings are respected. Restart the GUI after updating; large scenes may play more slowly.
- **Motivation:** Earlier sandbox checks used llvmpipe and did not exercise the user's Intel graphics backend.
- **Reference:** [Native viewport verification](docs/gui.md#wslg-black-viewport-fix).
- **Test Strategy:** Reproduced black presentation on Intel D3D12; inspected a direct Windows capture of the fixed maximized window at frame 37; checked PNG and five-frame MP4 exports; 42 tests passed, including a WSL launcher regression.

### [Unreleased — larger grid] | 2026-12-04
- **Type:** change
- **Description:** Fit the spin grid closely to the viewport on open/reset, reaching about 93% width in the maximized benchmark view. Resizing preserves manual rotation, pan and relative zoom. Compact status text and edge legends leave more room for the grid; axis labels retain a fixed screen size.
- **Reference:** [Viewport framing verification](docs/framing.md).
- **Test Strategy:** Projected-arrow clipping/fill checks across top/oblique presets and landscape/portrait/wide sizes, resize regression, full suite, inspected benchmark images and a direct Windows capture of the WSLg GUI.

---

## Section 2: Error & Solution Log
For significant resolved errors, add a concise note here when useful. Skip
routine transient errors and avoid duplicating Section 1. Keep lengthy
investigations in issues or project documentation and link them here.

### [ERROR-ID] | Short Descriptive Title
- **Context:** Where/when did it happen?
- **Symptoms:** Brief description of the failure.
- **Root Cause:** Brief explanation of the cause.
- **Resolution:** Summary of the fix.
- **Prevention:** How to avoid recurrence, when useful.

---

## Section 3: Workflow for Agents
1. **Analyze** the task or error.
2. **Execute** code changes.
3. **Verify** with tests.
4. Update `CHANGELOG.md` for meaningful behavior changes or significant fixes,
   following the global changelog policy. Group related edits into one entry.
   Use Section 1 for changes and Section 2 for useful significant-error notes.
