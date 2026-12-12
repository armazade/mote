import mote_film


def test_main_prints_the_version(capsys):
    mote_film.main()

    assert capsys.readouterr().out == f"mote {mote_film.__version__}\n"
