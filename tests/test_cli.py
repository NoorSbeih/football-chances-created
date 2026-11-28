import pytest

from chances_created.cli import main


def test_help_names_the_program(capsys: pytest.CaptureFixture[str]) -> None:
    main([])
    captured = capsys.readouterr()
    assert "chances-created" in captured.out


def test_build_runs_the_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, str] = {}

    def fake_flow(competition: str) -> None:
        seen["competition"] = competition

    monkeypatch.setattr("chances_created.flows.build_flow", fake_flow)
    main(["build", "--competition", "wsl2020"])
    assert seen == {"competition": "wsl2020"}


def test_export_unknown_competition_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["export", "--competition", "laliga"])
    assert exc.value.code == 2
    assert "laliga" in capsys.readouterr().err


def test_unknown_competition_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["build", "--competition", "laliga"])
    assert exc.value.code == 2
    assert "laliga" in capsys.readouterr().err
