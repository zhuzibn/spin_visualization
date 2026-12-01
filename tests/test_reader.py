import numpy as np
import pytest
from scipy.io import savemat

from spin_visualization.reader import AstroResult, ResultError


@pytest.mark.parametrize("container", ["hdf5", "mat5"])
@pytest.mark.parametrize("schema", ["production", "benchmark"])
def test_asymmetric_mapping(record, save_record, container, schema):
    with AstroResult(save_record(record, container, schema)) as result:
        np.testing.assert_allclose(result.positions_nm,
                                   [[0, 2, 0], [2, 2, 0], [4, 2, 0], [0, 0, 0], [2, 0, 0], [4, 0, 0]])
        np.testing.assert_array_equal(result.frame(1).reshape(-1, 3),
                                      [[-1, 0, 0], [0, -1, 0], [0, 0, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        np.testing.assert_array_equal(result.species.ravel(), [0, 1, 0, 1, 0, 1])
        np.testing.assert_array_equal(result.selection(species="gd"), [1, 3, 5])
        np.testing.assert_array_equal(result.selection(stride=2), [0, 2])
        np.testing.assert_array_equal(result.time_s, [0, 2e-12, 7e-12])
    with pytest.raises(ResultError, match="closed"):
        result.frame(0)


@pytest.mark.parametrize("container", ["hdf5", "mat5"])
def test_single_frame(record, save_record, container):
    for name in ("mx", "my", "mz"):
        record["trajectory"][name] = record["trajectory"][name][..., 0]
    record["trajectory"]["t"] = np.array([0.])
    record["timestamps"]["trajectory_time_s"] = np.array([0.])
    with AstroResult(save_record(record, container)) as result:
        assert result.n_frames == 1
        assert result.frame(0).shape == (2, 3, 3)


@pytest.mark.parametrize("failure", ["schema", "shape", "species", "spacing", "clock", "duplicate_clock", "units", "initial", "config"])
def test_invalid_metadata(record, save_record, failure):
    if failure == "schema":
        record["schema_version"] = "9.0"
    elif failure == "shape":
        record["trajectory"]["mx"] = np.zeros((3, 2, 3))
    elif failure == "species":
        record["atom_distribution"]["atomtype_"][0, 0] = 2
    elif failure == "spacing":
        record["configuration"]["d"] = -1
        record["effective_configuration"]["d"] = -1
    elif failure == "clock":
        record["trajectory"]["t"][1] = 0
    elif failure == "duplicate_clock":
        record["timestamps"]["trajectory_time_s"][1] = 3e-12
    elif failure == "units":
        record["units"]["time"] = "ps"
    elif failure == "initial":
        record["initial_state"]["mx"][0, 0] = -1
    else:
        record["effective_configuration"]["d"] = 1e-9
    with pytest.raises(ResultError):
        AstroResult(save_record(record))


@pytest.mark.parametrize("value", [np.nan, 2., 1j])
def test_corrupt_frame_is_not_normalized(record, save_record, value):
    if isinstance(value, complex):
        record["trajectory"]["mx"] = record["trajectory"]["mx"].astype(complex)
    record["trajectory"]["mx"][0, 0, 1] = value
    with pytest.raises(ResultError):
        with AstroResult(save_record(record)) as result:
            result.frame(1)


def test_missing_and_legacy_files(record, save_record, tmp_path):
    del record["trajectory"]["t"]
    with pytest.raises(ResultError, match="Missing ASTRO field"):
        AstroResult(save_record(record))
    legacy = tmp_path / "legacy.mat"
    savemat(legacy, {"mmx": [1., 0.]})
    with pytest.raises(ResultError, match="Unversioned"):
        AstroResult(legacy)


def test_frame_and_selection_bounds(record, save_record):
    with AstroResult(save_record(record)) as result:
        for index in (-1, 3, .5, True):
            with pytest.raises(ResultError):
                result.frame(index)
        for stride in (0, -1, .5):
            with pytest.raises(ResultError):
                result.selection(stride)
        with pytest.raises(ResultError, match="No sites"):
            result.selection(2, "gd")


@pytest.mark.parametrize("container", ["hdf5", "mat5"])
def test_benchmark_clock_must_start_at_zero(record, save_record, container):
    record["trajectory"]["t"] += 1e-12
    with pytest.raises(ResultError, match="t=0"):
        AstroResult(save_record(record, container, "benchmark"))
