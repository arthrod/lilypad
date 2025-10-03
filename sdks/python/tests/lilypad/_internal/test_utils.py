"""Test utilities for lilypad._internal.utils"""

from unittest.mock import Mock, patch

import orjson

from lilypad._internal.utils import get_qualified_name, json_dumps


@patch("orjson.dumps")
def test_json_dumps_uses_correct_orjson_options(mock_dumps: Mock) -> None:
    """Test that json_dumps uses the correct orjson options and returns a UTF-8 string."""
    test_data = {"key": "value", "number": 42}

    expected_options = (
        orjson.OPT_NON_STR_KEYS
        | orjson.OPT_NAIVE_UTC
        | orjson.OPT_SERIALIZE_NUMPY
        | orjson.OPT_SERIALIZE_DATACLASS
        | orjson.OPT_SERIALIZE_UUID
    )

    mock_dumps.return_value = b'{"key":"value","number":42}'

    result = json_dumps(test_data)

    mock_dumps.assert_called_once_with(test_data, option=expected_options)

    assert isinstance(result, str)
    assert result == '{"key":"value","number":42}'


def _create_inner_function():
    def inner_function() -> str:
        return "ok"

    return inner_function


def test_get_qualified_name_for_local_function() -> None:
    """Return name of inner function without module prefixes."""
    inner = _create_inner_function()
    assert get_qualified_name(inner) == "inner_function"


def test_get_qualified_name_for_module_function() -> None:
    """Resolve module-level functions."""
    assert get_qualified_name(_create_inner_function) == "_create_inner_function"
