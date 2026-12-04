import pytest

from envcheck import EnvParseError, parse_file, parse_string


def test_basic_pairs_comments_and_blank_lines():
    env = parse_string(
        """
        # a comment
        FOO=bar

        BAZ=qux
        """
    )
    assert env.values == {"FOO": "bar", "BAZ": "qux"}


def test_export_prefix():
    assert parse_string("export TOKEN=abc").values == {"TOKEN": "abc"}


def test_empty_value():
    assert parse_string("EMPTY=\nALSO_EMPTY=   ").values == {"EMPTY": "", "ALSO_EMPTY": ""}


def test_inline_comment_on_unquoted_value():
    assert parse_string("PORT=8080 # default port").values == {"PORT": "8080"}


def test_hash_without_space_is_part_of_value():
    assert parse_string("COLOR=#ff0000").values == {"COLOR": "#ff0000"}
    assert parse_string("URL=http://x/a#frag").values == {"URL": "http://x/a#frag"}


def test_double_quotes_with_escapes():
    env = parse_string(r'MSG="hello \"world\"\nbye" # trailing comment')
    assert env.values == {"MSG": 'hello "world"\nbye'}


def test_single_quotes_are_literal():
    assert parse_string(r"RAW='a\nb # not a comment'").values == {"RAW": r"a\nb # not a comment"}


def test_equals_sign_inside_value():
    assert parse_string("DSN=postgres://u:p@h/db?x=1").values == {"DSN": "postgres://u:p@h/db?x=1"}


def test_duplicates_are_reported_and_last_value_wins():
    env = parse_string("A=1\nA=2\nA=3\nB=1")
    assert env.values["A"] == "3"
    assert env.duplicates == ["A"]


@pytest.mark.parametrize(
    "line, message",
    [
        ("NOT_A_PAIR", "expected KEY=VALUE"),
        ("1BAD=x", "invalid variable name"),
        ("BAD KEY=x", "invalid variable name"),
        ('Q="unterminated', "unterminated"),
        ('Q="ok" junk', "unexpected text"),
    ],
)
def test_parse_errors_include_line_number(line, message):
    with pytest.raises(EnvParseError) as exc:
        parse_string("GOOD=1\n" + line, path=".env")
    assert exc.value.line_no == 2
    assert message in str(exc.value)
    assert str(exc.value).startswith(".env:2:")


def test_parse_file_handles_bom(tmp_path):
    path = tmp_path / ".env"
    path.write_bytes(b"\xef\xbb\xbfKEY=value\n")  # UTF-8 BOM + content
    assert parse_file(path).values == {"KEY": "value"}
