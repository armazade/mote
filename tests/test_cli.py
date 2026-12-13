import pytest

import mote_film


def test_main_prints_the_version(capsys):
    mote_film.main([])

    assert capsys.readouterr().out == f"mote {mote_film.__version__}\n"


def test_data_commands_run_from_the_project_root(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    for folder, name in [("film/lab_a", "a"), ("film/lab_b", "b"), ("digital/cam_a", "c")]:
        (tmp_path / "data" / folder).mkdir(parents=True)
        (tmp_path / "data" / folder / f"{name}.jpg").write_bytes(name.encode())
        mote_film.main(["data", "add", f"data/{folder}", "--licence", "own photos"])
    (tmp_path / "data/digital/cam_b").mkdir()
    (tmp_path / "data/digital/cam_b/d.jpg").write_bytes(b"d")
    mote_film.main(["data", "add", "data/digital/cam_b", "--licence", "own photos"])

    mote_film.main(["data", "split", "lab_b", "cam_b"])
    mote_film.main(["data", "stats"])

    out = capsys.readouterr().out
    assert "wrote 2 exam photos to splits/exam.csv" in out
    assert "film            1      1      2" in out
    assert "total           2      2      4" in out


def test_a_data_problem_is_printed_and_exits_with_1(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as stop:
        mote_film.main(["data", "stats"])

    assert stop.value.code == 1
    assert "manifest.csv is empty" in capsys.readouterr().err
