# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
"""DecodingParameters: the values each parameter accepts, from the configuration or typed by a person."""

import pytest

from chatterpy.conversation.domain.decoding_parameters import DecodingParameters


def test_the_known_parameters_are_read_and_the_others_ignored() -> None:
    values: dict[str, object] = {
        "temperature": 0.9,
        "max_tokens": 500,
        "top_k": "40",
        "top_p": 0.9,
        "repeat_penalty": 1.1,
        "context_size": 8192.0,
        "seed": 7,
    }

    parameters = DecodingParameters.from_values(values)

    assert parameters == DecodingParameters(0.9, 500, 40, 0.9, 1.1, 8192)
    assert isinstance(parameters.top_k, int) and isinstance(parameters.context_size, int)


def test_a_parameter_without_a_value_is_left_to_the_provider() -> None:
    assert DecodingParameters.from_values({"top_k": None}) == DecodingParameters()
    assert set(DecodingParameters().as_dict().values()) == {None}


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("temperature", 0),
        ("temperature", 2),
        ("max_tokens", 1),
        ("max_tokens", -1),
        ("top_k", 0),
        ("top_p", 1),
        ("repeat_penalty", 2),
        ("context_size", 1),
    ],
)
def test_the_limits_are_accepted(name: str, value: float) -> None:
    assert DecodingParameters().with_value(name, value).as_dict()[name] == value


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("temperature", "0,2", "temperature must be a number between 0 and 2, not 0,2"),
        ("temperature", 2.1, "temperature must be a number between 0 and 2, not 2.1"),
        ("temperature", "nan", "temperature must be a number between 0 and 2, not nan"),
        ("max_tokens", 0, "max_tokens must be a whole number from 1 to 2147483647, or -1 for no limit, not 0"),
        ("max_tokens", 1.5, "max_tokens must be a whole number"),
        ("max_tokens", "1e30", "max_tokens must be a whole number"),
        ("top_k", -1, "top_k must be a whole number from 0 to 2147483647, not -1"),
        ("top_k", True, "top_k must be a whole number"),
        ("top_p", 1.1, "top_p must be a number between 0 and 1"),
        ("repeat_penalty", "inf", "repeat_penalty must be a number between 0 and 2"),
        ("context_size", 0, "context_size must be a whole number from 1"),
    ],
)
def test_a_wrong_value_is_refused(name: str, value: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        DecodingParameters.from_values({name: value})
    with pytest.raises(ValueError, match=message):
        DecodingParameters().with_value(name, value)


def test_a_wrong_value_is_refused_however_the_parameters_are_built() -> None:
    with pytest.raises(ValueError, match="top_p must be"):
        DecodingParameters(top_p=3)


def test_changing_one_parameter_keeps_the_others() -> None:
    before = DecodingParameters(temperature=0.9, top_k=40)

    assert before.with_value("top_k", 20) == DecodingParameters(temperature=0.9, top_k=20)
    assert before == DecodingParameters(temperature=0.9, top_k=40)


def test_an_unknown_parameter_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown parameter: seed"):
        DecodingParameters().with_value("seed", 7)
