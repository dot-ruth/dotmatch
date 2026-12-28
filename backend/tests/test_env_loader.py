import os

from env_loader import load_env_file, parse_env_file


def test_parse_env_file_handles_quotes_comments_and_junk():
    content = "\n# comment\nKEY=\"quoted\"\nSINGLE='x'\nBARE=1\nNO_EQUALS\n=NO_KEY\nSPACED =  spaced value \n"
    parsed = parse_env_file(content)
    assert parsed == {
        "KEY": "quoted",
        "SINGLE": "x",
        "BARE": "1",
        "SPACED": "spaced value",
    }


def test_parse_env_file_keeps_inner_quotes():
    assert parse_env_file('TOKEN="ab"cd"') == {"TOKEN": 'ab"cd'}


def test_load_env_file_sets_missing_and_keeps_existing_env(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text('DOTMATCH_TEST_PRESENT="from-file"\nDOTMATCH_TEST_EXISTING="from-file"\n', encoding="utf-8")

    before_present = "DOTMATCH_TEST_PRESENT" in os.environ
    original = os.environ.get("DOTMATCH_TEST_EXISTING")
    os.environ["DOTMATCH_TEST_EXISTING"] = "from-env"
    try:
        loaded = load_env_file(env_file)
        assert loaded == 0 if before_present else loaded == 1
        assert os.environ["DOTMATCH_TEST_EXISTING"] == "from-env"
    finally:
        if original is None:
            os.environ.pop("DOTMATCH_TEST_EXISTING", None)
        else:
            os.environ["DOTMATCH_TEST_EXISTING"] = original
        os.environ.pop("DOTMATCH_TEST_PRESENT", None)


def test_load_env_file_missing_path_is_noop(tmp_path):
    assert load_env_file(tmp_path / "does-not-exist.env") == 0
