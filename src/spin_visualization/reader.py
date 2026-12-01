"""Read only the documented ASTRO fields; leave simulation files untouched."""

from pathlib import Path

import h5py
import numpy as np
from scipy.io import loadmat
from scipy.io.matlab import MatReadError


class ResultError(ValueError):
    """A file does not satisfy a supported ASTRO result contract."""


def _unwrap(value):
    if isinstance(value, np.ndarray) and value.dtype == object and value.size == 1:
        return value.item()
    if isinstance(value, h5py.Dataset) and h5py.check_dtype(ref=value.dtype):
        if value.size != 1:
            raise ResultError("Expected a scalar MATLAB struct field.")
        return value.file[value[()].item()]
    return value


def _field(parent, name):
    parent = _unwrap(parent)
    try:
        value = parent[name] if isinstance(parent, (dict, h5py.Group)) else getattr(parent, name)
    except (KeyError, AttributeError) as exc:
        raise ResultError(f"Missing ASTRO field: {name}") from exc
    return _unwrap(value)


def _array(value):
    value = _unwrap(value)
    # MATLAB writes its dimensions in reverse order in the HDF5 container.
    return np.asarray(value[()]).T if isinstance(value, h5py.Dataset) else np.asarray(value)


def _text(value):
    data = _array(value)
    if data.dtype.kind in "US":
        return "".join(data.astype(str).ravel())
    if data.dtype.kind in "iu":
        return "".join(chr(int(c)) for c in data.ravel())
    raise ResultError("Expected MATLAB character text.")


def _number(parent, name, *, integer=False, positive=False):
    data = _array(_field(parent, name))
    if data.size != 1 or data.dtype.kind not in "biuf" or not np.isfinite(data).all():
        raise ResultError(f"{name} must be a finite real scalar.")
    value = float(data.item())
    if positive and value <= 0:
        raise ResultError(f"{name} must be positive.")
    if integer and value != int(value):
        raise ResultError(f"{name} must be an integer.")
    return int(value) if integer else value


def _clock(value):
    data = _array(value)
    if data.dtype.kind not in "fiu" or data.ndim > 2 or (data.ndim == 2 and min(data.shape) != 1):
        raise ResultError("Saved times must be a real vector.")
    data = data.ravel().astype(float)
    if not data.size or not np.isfinite(data).all() or data[0] < 0 or np.any(np.diff(data) <= 0):
        raise ResultError("Saved times must be finite, nonnegative and strictly increasing.")
    data.setflags(write=False)
    return data


class AstroResult:
    """Context-managed ASTRO reader. v7.3 trajectories are read one frame at a time.

    ``frame(k)`` returns W-by-L-by-3 raw Cartesian unit spins. ``positions_nm``
    and flattened frames/species all use C order, with length varying fastest.
    """

    def __init__(self, filename):
        self.path = Path(filename).expanduser().resolve(strict=True)
        self._file = None
        self._closed = False
        try:
            if h5py.is_hdf5(self.path):
                self._file = h5py.File(self.path, "r")
                root = self._file
                self.container = "MAT v7.3 / HDF5"
            else:
                try:
                    root = loadmat(self.path, struct_as_record=False, squeeze_me=False,
                                   variable_names=["astro_result", "benchmark_version", "mmx", "mmy", "mmz",
                                                   "t", "atomtype_", "natomW", "natomL", "d", "bc"])
                except MatReadError as exc:
                    raise ResultError(f"Cannot read MATLAB result: {exc}") from exc
                self.container = "MAT v5-v7"
            self._read_contract(root)
            self._validate_layout()
            first = self.frame(0)
            if self._initial is not None:
                initial = np.stack([_array(_field(self._initial, c)) for c in ("mx", "my", "mz")], axis=-1)
                if not np.array_equal(initial, first):
                    raise ResultError("Initial state differs from the first saved frame.")
        except Exception:
            self.close()
            raise

    def _read_contract(self, root):
        self._initial = None
        if "astro_result" in root:
            record = _field(root, "astro_result")
            if _text(_field(record, "schema_name")) != "ASTRO production result":
                raise ResultError("Unsupported production schema name.")
            if _text(_field(record, "schema_version")) != "2.0":
                raise ResultError("Only ASTRO production schema 2.0 is supported.")
            self.schema = "ASTRO production 2.0"
            config = _field(record, "configuration")
            distribution = _field(record, "atom_distribution")
            trajectory = _field(record, "trajectory")
            units = _field(record, "units")
            for name, expected in (("spin", "dimensionless"), ("time", "s"), ("length", "m")):
                if _text(_field(units, name)) != expected:
                    raise ResultError(f"Unsupported {name} unit; expected {expected}.")
            if _text(_field(trajectory, "time_unit")) != "s":
                raise ResultError("Trajectory time unit must be s.")
            if _text(_field(trajectory, "array_order")) != "(W,L,time)":
                raise ResultError("Trajectory array_order must be (W,L,time).")
            self.time_s = _clock(_field(trajectory, "t"))
            recorded = _clock(_field(_field(record, "timestamps"), "trajectory_time_s"))
            if not np.array_equal(self.time_s, recorded):
                raise ResultError("Duplicated trajectory timestamps disagree.")
            if self.time_s[0] != 0:
                raise ResultError("Production trajectories must include t=0.")
            self._components = [_field(trajectory, c) for c in ("mx", "my", "mz")]
            species = _array(_field(distribution, "atomtype_"))
            self._initial = _field(record, "initial_state")
            effective = _field(record, "effective_configuration")
            for name in ("natomW", "natomL", "d", "bc"):
                if _number(config, name) != _number(effective, name):
                    raise ResultError(f"configuration and effective_configuration disagree on {name}.")
            for name in ("natomW", "natomL"):
                if _number(config, name) != _number(distribution, name):
                    raise ResultError(f"Configuration and atom distribution disagree on {name}.")
        elif "benchmark_version" in root:
            if _text(_field(root, "benchmark_version")) != "1.0":
                raise ResultError("Only ASTRO benchmark version 1.0 is supported.")
            self.schema = "ASTRO benchmark 1.0"
            config = root
            self.time_s = _clock(_field(root, "t"))
            if self.time_s[0] != 0:
                raise ResultError("Benchmark trajectories must include t=0.")
            self._components = [_field(root, c) for c in ("mmx", "mmy", "mmz")]
            species = _array(_field(root, "atomtype_"))
        else:
            raise ResultError("Expected astro_result schema 2.0 or benchmark_version 1.0. "
                              "Unversioned MATLAB workspace dumps are not supported.")

        self.width = _number(config, "natomW", integer=True, positive=True)
        self.length = _number(config, "natomL", integer=True, positive=True)
        self.spacing_m = _number(config, "d", positive=True)
        self.boundary = _number(config, "bc", integer=True)
        if self.boundary not in (0, 1):
            raise ResultError("bc must be 0 (periodic) or 1 (open).")
        if species.shape != (self.width, self.length) or species.dtype.kind not in "biuf":
            raise ResultError("atomtype_ must be a real W-by-L matrix.")
        if not np.isin(species, [0, 1]).all():
            raise ResultError("atomtype_ codes must be 0=TM/FeCo or 1=RE/Gd.")
        self.species = species.astype(np.uint8)
        self.species.setflags(write=False)

    def _validate_layout(self):
        expected = (self.width, self.length, self.n_frames)
        for component in self._components:
            if not isinstance(component, (np.ndarray, h5py.Dataset)):
                raise ResultError("Spin components must be numeric arrays.")
            shape = component.shape[::-1] if isinstance(component, h5py.Dataset) else component.shape
            if self.n_frames == 1 and shape == expected[:2]:
                shape = (*shape, 1)
            if shape != expected or component.dtype.kind not in "fiu":
                raise ResultError(f"Spin arrays must be real (W,L,time)={expected}; found {shape}.")

    @property
    def n_frames(self):
        return self.time_s.size

    @property
    def positions_nm(self):
        w, l = np.indices((self.width, self.length))
        return np.column_stack((l.ravel(), (self.width - 1 - w).ravel(), np.zeros(w.size))) * self.spacing_m * 1e9

    def frame(self, index):
        if self._closed:
            raise ResultError("This result reader is closed.")
        if isinstance(index, bool) or not isinstance(index, (int, np.integer)) or not 0 <= index < self.n_frames:
            raise ResultError(f"Frame must be an integer from 0 to {self.n_frames - 1}.")
        arrays = []
        for component in self._components:
            if isinstance(component, h5py.Dataset):
                arrays.append(component[()].T if component.ndim == 2 else component[index, :, :].T)
            else:
                arrays.append(component if component.ndim == 2 else component[:, :, index])
        spins = np.stack(arrays, axis=-1).astype(float)
        if not np.isfinite(spins).all():
            raise ResultError(f"Nonfinite spin components in frame {index}.")
        error = np.max(np.abs(np.linalg.norm(spins, axis=-1) - 1))
        if error > 1e-8:
            raise ResultError(f"Frame {index} has spin-norm error {error:.3g}, exceeding 1e-8; no normalization applied.")
        return spins

    def selection(self, stride=1, species="all"):
        if isinstance(stride, bool) or not isinstance(stride, (int, np.integer)) or stride < 1:
            raise ResultError("Spatial stride must be a positive integer.")
        if species not in ("all", "gd", "tm"):
            raise ResultError("Species must be all, gd or tm.")
        mask = np.zeros(self.species.shape, dtype=bool)
        mask[::stride, ::stride] = True
        if species != "all":
            mask &= self.species == (1 if species == "gd" else 0)
        selected = np.flatnonzero(mask.ravel())
        if not selected.size:
            raise ResultError("No sites match the species filter and spatial stride.")
        return selected

    def summary(self):
        return {"path": str(self.path), "schema": self.schema, "container": self.container,
                "shape_W_L_T": [self.width, self.length, int(self.n_frames)],
                "spacing_m": self.spacing_m, "boundary": "periodic" if self.boundary == 0 else "open",
                "gd_sites": int(np.count_nonzero(self.species)),
                "tm_sites": int(self.species.size - np.count_nonzero(self.species)),
                "first_time_s": float(self.time_s[0]), "last_time_s": float(self.time_s[-1])}

    def close(self):
        if self._file is not None:
            self._file.close()
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
