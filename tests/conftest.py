"""Explicit, asymmetric fixtures; no source simulation or baseline is modified."""

import h5py
import numpy as np
import pytest
from scipy.io import savemat


@pytest.fixture
def record():
    # Six independently labeled sites on a 2-by-3 grid; frame 1 reverses spins.
    first = np.array([[[1., 0, 0], [0, 1, 0], [0, 0, 1]],
                      [[-1., 0, 0], [0, -1, 0], [0, 0, -1]]])
    frames = np.stack([first, -first, first], axis=2)
    cfg = {"natomW": 2, "natomL": 3, "d": 2e-9, "bc": 1}
    return {"schema_name": "ASTRO production result", "schema_version": "2.0",
            "configuration": cfg, "effective_configuration": cfg.copy(),
            "atom_distribution": {"atomtype_": np.array([[0, 1, 0], [1, 0, 1]]), "natomW": 2, "natomL": 3},
            "trajectory": {"mx": frames[..., 0], "my": frames[..., 1], "mz": frames[..., 2],
                           "t": np.array([0., 2e-12, 7e-12]), "time_unit": "s", "array_order": "(W,L,time)"},
            "timestamps": {"trajectory_time_s": np.array([0., 2e-12, 7e-12])},
            "units": {"spin": "dimensionless", "length": "m", "time": "s"},
            "initial_state": {"mx": first[..., 0], "my": first[..., 1], "mz": first[..., 2]}}


def write_hdf5(group, fields):
    for name, value in fields.items():
        if isinstance(value, dict):
            child = group.create_group(name)
            child.attrs["MATLAB_class"] = np.bytes_("struct")
            write_hdf5(child, value)
        elif isinstance(value, str):
            child = group.create_dataset(name, data=np.array([ord(c) for c in value], dtype=np.uint16)[:, None])
            child.attrs["MATLAB_class"] = np.bytes_("char")
        else:
            data = np.atleast_2d(value)
            child = group.create_dataset(name, data=data.T)
            child.attrs["MATLAB_class"] = np.bytes_("double")


@pytest.fixture
def save_record(tmp_path):
    def save(record, container="hdf5", schema="production", name="result.mat"):
        if schema == "production":
            fields = {"astro_result": record}
        else:
            fields = {"benchmark_version": "1.0", **record["configuration"],
                      "atomtype_": record["atom_distribution"]["atomtype_"],
                      "t": record["trajectory"]["t"]}
            fields.update({out: record["trajectory"][source] for out, source in (("mmx", "mx"), ("mmy", "my"), ("mmz", "mz"))})
        path = tmp_path / name
        if container == "hdf5":
            with h5py.File(path, "w") as handle:
                write_hdf5(handle, fields)
        else:
            savemat(path, fields)
        return path
    return save
