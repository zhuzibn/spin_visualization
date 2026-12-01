"""Fresh-path image/movie exports with source and rendering provenance."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform

import imageio.v2 as imageio
import imageio.v3 as iio

from . import __version__


class ExportCancelled(RuntimeError):
    """A requested cancellation; incomplete files are removed after encoder close."""


def check_destination(filename, extension):
    path = Path(filename).expanduser().absolute()
    if path.suffix.lower() != extension:
        raise ValueError(f"Output filename must end with {extension}.")
    if not path.parent.is_dir():
        raise ValueError(f"Output directory does not exist: {path.parent}")
    sidecar = Path(str(path) + ".json")
    for candidate in (path, sidecar):
        if candidate.exists() or candidate.is_symlink():
            raise FileExistsError(f"Refusing to replace existing output: {candidate}")
    return path, sidecar


@contextmanager
def _reserve(filename, extension):
    path, sidecar = check_destination(filename, extension)
    owned = []
    try:
        for candidate in (path, sidecar):
            with candidate.open("xb"):
                pass
            owned.append(candidate)
        yield path, sidecar
    except BaseException:
        # Only files exclusively created by this invocation may be removed.
        for candidate in owned:
            candidate.unlink(missing_ok=True)
        raise


def _metadata(viewer, frames, *, fps=None):
    digest = hashlib.sha256()
    with viewer.result.path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return {"schema_version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
            "source": {**viewer.result.summary(), "sha256": digest.hexdigest()},
            "viewer_version": __version__, "python": platform.python_version(),
            "packages": {name: version(name) for name in ("pyvista", "vtk", "numpy", "h5py", "scipy", "imageio", "imageio-ffmpeg")},
            "renderer": viewer.plotter.render_window.GetClassName(),
            "settings": viewer.rendering_settings(), "frame_indices": frames,
            "times_s": [float(viewer.result.time_s[i]) for i in frames],
            "fps": fps, "sampling": "Saved frames only; constant movie FPS; physical time labels from source"}


def _save_metadata(sidecar, metadata):
    with sidecar.open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2, allow_nan=False)
        handle.write("\n")


def export_png(viewer, filename):
    """Export the current view, rejecting an existing image or sidecar."""
    with _reserve(filename, ".png") as (path, sidecar):
        metadata = _metadata(viewer, [viewer.frame_index])
        iio.imwrite(path, viewer.image())
        _save_metadata(sidecar, metadata)
    return path


def movie_frames(count, start=0, stop=None, step=1):
    stop = count - 1 if stop is None else stop
    for value in (count, start, stop, step):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Movie frame count, bounds and step must be integers.")
    if step < 1 or not 0 <= start <= stop < count:
        raise ValueError("Movie requires 0 <= start <= stop < frame count and a positive step.")
    frames = list(range(start, stop + 1, step))
    if frames[-1] != stop:
        frames.append(stop)
    return frames


def export_mp4(viewer, filename, *, start=0, stop=None, step=1,
               progress=None, cancelled=None):
    """Export saved frames and restore the view; optional callbacks run on the caller's thread.

    progress(completed, total) is called initially and after each encoded frame.
    cancelled() may request cleanup before the next frame or after the last one.
    """
    frames = movie_frames(int(viewer.result.n_frames), start, stop, step)
    width, height = viewer.plotter.window_size
    if width % 2 or height % 2:
        raise ValueError("MP4 requires even image width and height.")
    previous = viewer.frame_index
    def checkpoint(completed):
        if progress is not None:
            progress(completed, len(frames))
        if cancelled is not None and cancelled():
            raise ExportCancelled("Movie export cancelled; incomplete outputs were removed.")

    try:
        with _reserve(filename, ".mp4") as (path, sidecar):
            checkpoint(0)
            metadata = _metadata(viewer, frames, fps=viewer.settings.fps)
            writer = imageio.get_writer(path, format="FFMPEG", fps=viewer.settings.fps,
                                       codec="libx264", quality=8, macro_block_size=1,
                                       ffmpeg_log_level="error")
            try:
                for completed, index in enumerate(frames, 1):
                    viewer.set_frame(index)
                    writer.append_data(viewer.image())
                    checkpoint(completed)
            finally:
                # ImageIO's writer context manager skips close on exceptions.
                # Stop the encoder before removing any failed output it owns.
                writer.close()
            if path.stat().st_size == 0:
                raise RuntimeError("Movie encoder produced an empty output.")
            _save_metadata(sidecar, metadata)
    finally:
        if viewer.frame_index != previous:
            viewer.set_frame(previous)
    return path
