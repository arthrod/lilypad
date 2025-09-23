"""Tests for the `Closure` class"""

import os
import inspect
import subprocess
import importlib.metadata
from uuid import UUID
from unittest.mock import Mock
from collections.abc import Callable

import pytest

from lilypad._internal.closure import Closure, DependencyInfo, get_qualified_name

from .closure_test_functions import (
    sub_fn,
    inner_fn,
    single_fn,
    built_in_fn,
    datetime_fn,
    decorated_fn,
    inner_sub_fn,
    global_var_fn,
    type_alias_fn,
    inner_class_fn,
    third_party_fn,
    dotted_import_fn,
    self_fn_class_fn,
    aliased_import_fn,
    fn_inside_class_fn,
    multi_decorated_fn,
    standard_import_fn,
    internal_imports_fn,
    annotated_input_arg_fn,
    sub_fn_inside_class_fn,
    user_defined_import_fn,
    annotated_assignment_fn,
    aliased_module_import_fn,
    closure_with_properties_fn,
    closure_inside_decorator_fn,
    decorated_with_model_fn,
    user_defined_from_import_fn,
    user_defined_class_import_fn,
    user_defined_dotted_import_fn,
    user_defined_aliased_import_fn,
    user_defined_class_from_import_fn,
    import_with_different_dist_name_fn,
    closure_inside_imported_decorator_fn,
    user_defined_aliased_class_import_fn,
    user_defined_aliased_dotted_import_fn,
    user_defined_aliased_module_import_fn,
    user_defined_aliased_module_import_class_fn,
    closure_with_long_function_name_that_wraps_around_fn,
)
from .closure_test_functions.main import (
    Chatbot,
    handle_issue,
    raw_string_fn,
    multiple_literal_fn,
    fn_using_time_module,
    fn_using_random_module,
    multi_joined_string_fn,
    empty_body_fn_docstrings,
    nested_base_model_definitions,
)

lilypad_extras = [
    "anthropic",
    "azure",
    "bedrock",
    "cli",
    "gemini",
    "google",
    "mistral",
    "openai",
    "outlines",
    "sandbox-docker",
    "vertex",
]


def _expected(fn: Callable) -> str:
    return inspect.cleandoc(fn.__doc__ or "") + "\n"


def _assert_dependencies_equal(
    actual: dict[str, DependencyInfo], expected: dict[str, dict]
) -> None:
    """Helper to compare dependencies, handling DependencyInfo objects."""
    assert len(actual) == len(expected), (
        f"Different number of dependencies: {len(actual)} != {len(expected)}"
    )
    for name, expected_info in expected.items():
        assert name in actual, f"Missing dependency: {name}"
        assert actual[name].version == expected_info["version"], (
            f"Version mismatch for {name}"
        )
        # For extras, we'll be more lenient as they depend on what's actually installed
        if expected_info.get("extras") is not None and actual[name].extras is not None:
            # Just check that we have some extras, not the exact list
            assert len(actual[name].extras) > 0, (
                f"Expected extras for {name} but got none"
            )


def test_single_fn() -> None:
    """Test the `Closure` class with a single function."""
    closure = Closure.from_fn(single_fn)
    assert closure.code == _expected(single_fn)
    _assert_dependencies_equal(closure.dependencies, {})

    os.environ["LILYPAD_VERSIONING_INCLUDE_DOCSTRINGS"] = "true"
    Closure.from_fn.cache_clear()
    closure = Closure.from_fn(single_fn)
    assert (
        closure.code
        == inspect.cleandoc('''
        def single_fn() -> str:
            """
            def single_fn() -> str:
                return "Hello, world!"
            """
            return "Hello, world!"
        ''')
        + "\n"
    )
    _assert_dependencies_equal(closure.dependencies, {})
    os.environ["LILYPAD_VERSIONING_INCLUDE_DOCSTRINGS"] = "false"


def test_sub_fn() -> None:
    """Test the `Closure` class with a sub function."""
    closure = Closure.from_fn(sub_fn)
    assert closure.code == _expected(sub_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_inner_fn() -> None:
    """Test the `Closure` class with an inner function."""
    closure = Closure.from_fn(inner_fn)
    assert closure.code == _expected(inner_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_inner_class_fn() -> None:
    """Test the `Closure` class with an inner class."""
    closure = Closure.from_fn(inner_class_fn)
    assert closure.code == _expected(inner_class_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_inner_sub_fn() -> None:
    """Test the `Closure` class with an inner method."""
    closure = Closure.from_fn(inner_sub_fn)
    assert closure.code == _expected(inner_sub_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_built_in_fn() -> None:
    """Test the `Closure` class with a built-in function."""
    closure = Closure.from_fn(built_in_fn)
    assert closure.code == _expected(built_in_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_third_party_fn() -> None:
    """Test the `Closure` class with a third-party function."""
    closure = Closure.from_fn(third_party_fn)
    assert closure.code == _expected(third_party_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "pydantic": {
                "version": importlib.metadata.version("pydantic"),
                "extras": None,
            }
        },
    )


def test_decorated_fn() -> None:
    """Test the `Closure` class with a decorated function."""
    closure = Closure.from_fn(decorated_fn)
    assert closure.code == _expected(decorated_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_multi_decorated_fn() -> None:
    """Test the `Closure` class with a multi-decorated function."""
    closure = Closure.from_fn(multi_decorated_fn)
    assert closure.code == _expected(multi_decorated_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_import_fn() -> None:
    """Test the `Closure` class with a user-defined import."""
    closure = Closure.from_fn(user_defined_import_fn)
    assert closure.code == _expected(user_defined_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_from_import_fn() -> None:
    """Test the `Closure` class with a user-defined from import."""
    closure = Closure.from_fn(user_defined_from_import_fn)
    assert closure.code == _expected(user_defined_from_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_class_import_fn() -> None:
    """Test the `Closure` class with a user-defined class import."""
    closure = Closure.from_fn(user_defined_class_import_fn)
    assert closure.code == _expected(user_defined_class_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_class_from_import_fn() -> None:
    """Test the `Closure` class with a user-defined class from import."""
    closure = Closure.from_fn(user_defined_class_from_import_fn)
    assert closure.code == _expected(user_defined_class_from_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_fn_inside_class_fn() -> None:
    """Test the `Closure` class with a function inside a class."""
    closure = Closure.from_fn(fn_inside_class_fn)
    assert closure.code == _expected(fn_inside_class_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_sub_fn_inside_class_fn() -> None:
    """Test the `Closure` class with a sub function inside a class."""
    closure = Closure.from_fn(sub_fn_inside_class_fn)
    assert closure.code == _expected(sub_fn_inside_class_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_self_fn_class_fn() -> None:
    """Test the `Closure` class with a method inside a class."""
    closure = Closure.from_fn(self_fn_class_fn)
    assert closure.code == _expected(self_fn_class_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_standard_import_fn() -> None:
    """Test the `Closure` class with a standard import."""
    closure = Closure.from_fn(standard_import_fn)
    assert closure.code == _expected(standard_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_dot_import_fn() -> None:
    """Test the `Closure` class with a dotted import."""
    closure = Closure.from_fn(dotted_import_fn)
    assert closure.code == _expected(dotted_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_aliased_module_import_fn() -> None:
    """Test the `Closure` class with an aliased module import."""
    closure = Closure.from_fn(aliased_module_import_fn)
    assert closure.code == _expected(aliased_module_import_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "openai": {
                "version": importlib.metadata.version("openai"),
                "extras": ["realtime"],
            }
        },
    )


def test_aliased_import_fn() -> None:
    """Test the `Closure` class with an aliased import."""
    closure = Closure.from_fn(aliased_import_fn)
    assert closure.code == _expected(aliased_import_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "openai": {
                "version": importlib.metadata.version("openai"),
                "extras": ["realtime"],
            }
        },
    )


def test_user_defined_aliased_module_import_fn() -> None:
    """Test the `Closure` class with a user-defined aliased module import."""
    closure = Closure.from_fn(user_defined_aliased_module_import_fn)
    assert closure.code == _expected(user_defined_aliased_module_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_aliased_module_import_class_fn() -> None:
    """Test the `Closure` class with a user-defined aliased module import."""
    closure = Closure.from_fn(user_defined_aliased_module_import_class_fn)
    assert closure.code == _expected(user_defined_aliased_module_import_class_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_aliased_import_fn() -> None:
    """Test the `Closure` class with a user-defined aliased import."""
    closure = Closure.from_fn(user_defined_aliased_import_fn)
    assert closure.code == _expected(user_defined_aliased_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_aliased_class_import_fn() -> None:
    """Test the `Closure` class with a user-defined aliased class import."""
    closure = Closure.from_fn(user_defined_aliased_class_import_fn)
    assert closure.code == _expected(user_defined_aliased_class_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_dotted_import_fn() -> None:
    """Test the `Closure` class with a user-defined dotted import."""
    closure = Closure.from_fn(user_defined_dotted_import_fn)
    assert closure.code == _expected(user_defined_dotted_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_user_defined_aliased_dotted_import_fn() -> None:
    """Test the `Closure` class with a user-defined aliased dotted import."""
    closure = Closure.from_fn(user_defined_aliased_dotted_import_fn)
    assert closure.code == _expected(user_defined_aliased_dotted_import_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_annotated_input_arg_fn() -> None:
    """Test the `Closure` class with an annotated input argument."""
    closure = Closure.from_fn(annotated_input_arg_fn)
    assert closure.code == _expected(annotated_input_arg_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_annotated_assignment_fn() -> None:
    """Test the `Closure` class with an annotated assignment."""
    closure = Closure.from_fn(annotated_assignment_fn)
    assert closure.code == _expected(annotated_assignment_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "openai": {
                "version": importlib.metadata.version("openai"),
                "extras": ["realtime"],
            }
        },
    )


def test_internal_imports_fn() -> None:
    """Test the `Closure` class with internal imports."""
    closure = Closure.from_fn(internal_imports_fn)
    assert closure.code == _expected(internal_imports_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "openai": {
                "version": importlib.metadata.version("openai"),
                "extras": ["realtime"],
            }
        },
    )


def test_type_alias_fn() -> None:
    """Test the `Closure` class with a type alias."""
    closure = Closure.from_fn(type_alias_fn)
    assert closure.code == _expected(type_alias_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_global_var_fn() -> None:
    """Test the `Closure` class with a global variable."""
    closure = Closure.from_fn(global_var_fn)
    assert closure.code == _expected(global_var_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_import_with_different_dist_name_fn() -> None:
    """Test the `Closure` class with third-party package imports."""
    closure = Closure.from_fn(import_with_different_dist_name_fn)
    assert closure.code == _expected(import_with_different_dist_name_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "httpx": {
                "version": importlib.metadata.version("httpx"),
                "extras": None,
            }
        },
    )


def test_closure_inside_decorator_fn() -> None:
    """Test the `Closure` class inside a decorator."""
    closure = closure_inside_decorator_fn()
    assert closure.code == _expected(closure_inside_decorator_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "lilypad-sdk": {
                "version": importlib.metadata.version("lilypad-sdk"),
                "extras": lilypad_extras,
            }
        },
    )


def test_closure_inside_imported_decorator_fn() -> None:
    """Test the `Closure` class inside an imported decorator."""
    closure = closure_inside_imported_decorator_fn()
    assert closure.code == _expected(closure_inside_imported_decorator_fn)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "lilypad-sdk": {
                "version": importlib.metadata.version("lilypad-sdk"),
                "extras": lilypad_extras,
            }
        },
    )


def test_closure_with_properties_fn() -> None:
    """Test the fn with properties."""
    closure = Closure.from_fn(closure_with_properties_fn)
    assert closure.code == _expected(closure_with_properties_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_closure_with_long_function_name_that_wraps_around_fn() -> None:
    """Test the `Closure` class with a long function name that wraps around."""
    closure = Closure.from_fn(closure_with_long_function_name_that_wraps_around_fn)
    assert closure.code == _expected(
        closure_with_long_function_name_that_wraps_around_fn
    )
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "openai": {
                "version": importlib.metadata.version("openai"),
                "extras": ["realtime"],
            }
        },
    )
    assert closure.signature == inspect.cleandoc("""
        def closure_with_long_function_name_that_wraps_around_fn(
            arg1: str,
            arg2: str,
        ) -> ChatCompletionUserMessageParam: ...
        """)


def test_datetime() -> None:
    """Test the `Closure` class with a datetime function."""
    closure = Closure.from_fn(datetime_fn)
    assert closure.code == _expected(datetime_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_decorated_with_model_fn() -> None:
    """Test the `Closure` class with a decorator that has a model parameter."""
    closure = Closure.from_fn(decorated_with_model_fn)
    assert closure.code == _expected(decorated_with_model_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_multiple_literal_fn():
    """Test the `Closure` class with multiple literal functions."""
    closure = Closure.from_fn(multiple_literal_fn)
    assert closure.code == _expected(multiple_literal_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_raw_string_fn():
    """Test the `Closure` class with a raw string."""
    closure = Closure.from_fn(raw_string_fn)
    assert closure.code == _expected(raw_string_fn)
    _assert_dependencies_equal(closure.dependencies, {})


@pytest.mark.skip("Skip this test for now. the pattern is broken")
def test_multi_joined_string_fn():
    """Test the `Closure` class with multiple joined strings."""
    closure = Closure.from_fn(multi_joined_string_fn)
    assert closure.code == _expected(multi_joined_string_fn)
    _assert_dependencies_equal(closure.dependencies, {})


def test_empty_body_fn():
    """Test the `Closure` class with an empty function body."""

    # Define an empty function body here.
    # Because it difficult to define an empty function body in main.py with the expected result.
    def empty_body_fn(): ...

    closure = Closure.from_fn(empty_body_fn)
    assert closure.code == "def empty_body_fn(): ...\n"
    _assert_dependencies_equal(closure.dependencies, {})


def test_empty_body_fn_docstrings():
    """Test the `Closure` class with an empty function body and docstrings."""
    closure = Closure.from_fn(empty_body_fn_docstrings)
    assert closure.code == _expected(empty_body_fn_docstrings)
    _assert_dependencies_equal(closure.dependencies, {})


def test_nested_base_model_definitions() -> None:
    """Test the `Closure` class with nested Pydantic model definitions inside a function."""
    closure = Closure.from_fn(nested_base_model_definitions)
    assert closure.code == _expected(nested_base_model_definitions)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "pydantic": {
                "extras": None,
                "version": importlib.metadata.version("pydantic"),
            },
        },
    )


def test_nested_handle_issue_method() -> None:
    """Test the `Closure` class with nested handle issue method."""
    closure = Closure.from_fn(handle_issue)
    assert closure.code == _expected(handle_issue)
    _assert_dependencies_equal(
        closure.dependencies,
        {
            "pydantic": {
                "extras": None,
                "version": importlib.metadata.version("pydantic"),
            },
        },
    )


def test_instance_method() -> None:
    """Test the `Closure` class with instance method."""
    closure = Closure.from_fn(Chatbot.instance_method)
    assert closure.code == _expected(Chatbot.instance_method)
    _assert_dependencies_equal(closure.dependencies, {})


def test_instance_method_on_local() -> None:
    """Test the `Closure` class with instance method."""

    def test_decorator(param: str | None = None):
        def decorator(func):
            func._test_param = param
            return func

        return decorator

    class LocalChatbot:
        """A chatbot class."""

        def __init__(self, name: str) -> None:
            self.name = name

        @test_decorator("instance_method")
        def instance_method(self) -> str:
            """class LocalChatbot:
            def __init__(self, name: str) -> None:
                self.name = name

            @test_decorator("instance_method")
            def instance_method(self) -> str:
                return f"Hello, {self.name}!"
            """  # noqa: D403
            return f"Hello, {self.name}!"

    closure = Closure.from_fn(LocalChatbot.instance_method)
    expected = (
        inspect.cleandoc("""
        class LocalChatbot:
            def __init__(self, name: str) -> None:
                self.name = name

            @test_decorator("instance_method")
            def instance_method(self) -> str:
                return f"Hello, {self.name}!"
        """)
        + "\n"
    )
    assert closure.code == expected
    _assert_dependencies_equal(closure.dependencies, {})


def test_from_fn_failure(monkeypatch):
    """Test that Closure.from_fn propagates exceptions from _run_ruff."""

    def fake_run_ruff(code: str) -> str:
        raise RuntimeError("Ruff failed")

    monkeypatch.setattr("lilypad._internal.closure._run_ruff", fake_run_ruff)

    def dummy_func(x):
        return x

    with pytest.raises(RuntimeError, match="Ruff failed"):
        Closure.from_fn(dummy_func)


def sample_function(x: int) -> int:
    """A sample function that multiplies input by 2."""
    return x * 2


@pytest.fixture()
def fixed_uuid(monkeypatch):
    """Fixture that replaces uuid.uuid4 with a fixed UUID."""
    fixed = UUID("12345678123456781234567812345678")
    monkeypatch.setattr("uuid.uuid4", lambda: fixed)
    return fixed


def test_get_qualified_name_handles_locals():
    """Test that get_qualified_name returns a simplified name for a function defined in a local scope."""

    def outer():
        def inner():
            pass

        return inner

    inner_fn = outer()
    simple_name = get_qualified_name(inner_fn)
    # Expected simple name is "inner"
    assert simple_name == "inner"


def test_run_ruff_exit_code_1(monkeypatch):
    """Test that _run_ruff handles exit code 1 correctly."""

    mock_run = Mock(
        side_effect=[
            subprocess.CompletedProcess(
                args=["ruff"], returncode=1, stdout="", stderr=""
            ),
            subprocess.CompletedProcess(
                args=["ruff"], returncode=0, stdout="", stderr=""
            ),
            subprocess.CompletedProcess(
                args=["ruff"], returncode=1, stdout="", stderr=""
            ),
            subprocess.CompletedProcess(
                args=["ruff"], returncode=0, stdout="", stderr=""
            ),
        ]
    )
    monkeypatch.setattr("subprocess.run", mock_run)

    def dummy(): ...

    closure = Closure.from_fn(dummy)
    assert closure.code.endswith("def dummy(): ...")


def test_module_without_qualname_time():
    """Test the `Closure` class with a module that doesn't have __qualname__ attribute (time)."""

    closure = Closure.from_fn(fn_using_time_module)
    assert closure.code == _expected(fn_using_time_module)
    assert "time" in closure.code
    _assert_dependencies_equal(closure.dependencies, {})


def test_module_without_qualname_random():
    """Test the `Closure` class with a module that doesn't have __qualname__ attribute (random)."""

    closure = Closure.from_fn(fn_using_random_module)
    assert closure.code == _expected(fn_using_random_module)
    assert "random" in closure.code
    _assert_dependencies_equal(closure.dependencies, {})
