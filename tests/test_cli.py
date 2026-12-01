import json

from spin_visualization.cli import main


def test_metadata_cli(record, save_record, capsys):
    result = save_record(record)
    assert main([str(result), "--check-all"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["shape_W_L_T"] == [2, 3, 3] and report["validated_frames"] == 3
    assert main([str(result), "--frame", "999", "--screenshot", str(result.parent / "bad.png")]) == 2
    assert "Frame" in capsys.readouterr().err
    assert not (result.parent / "bad.png").exists()


def test_missing_file_cli(tmp_path, capsys):
    assert main([str(tmp_path / "missing.mat"), "--info"]) == 2
    assert "spin-view:" in capsys.readouterr().err


def test_truncated_mat_cli(tmp_path, capsys):
    path = tmp_path / "truncated.mat"
    path.write_bytes(b"short")
    assert main([str(path), "--info"]) == 2
    assert "Cannot read MATLAB result" in capsys.readouterr().err
