import pytest

from chances_created.cli import main


def test_help_names_the_program(capsys: pytest.CaptureFixture[str]) -> None:
    main([])
    captured = capsys.readouterr()
    assert "chances-created" in captured.out


def test_build_checks_the_competition_and_does_not_download(
    capsys: pytest.CaptureFixture[str],
) -> None:
    main(["build", "--competition", "pl2015"])
    captured = capsys.readouterr()
    assert "Premier League 2015/16" in captured.out
    assert "Phase 1" in captured.out
    assert "Nothing was downloaded" in captured.out


def test_unknown_competition_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["build", "--competition", "laliga"])
    assert exc.value.code == 2
    assert "laliga" in capsys.readouterr().err
