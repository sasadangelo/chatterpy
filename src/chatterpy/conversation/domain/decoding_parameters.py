# -----------------------------------------------------------------------------
# Copyright (c) 2027 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from typing import Any, Self

MAX_WHOLE_NUMBER = 2**31 - 1  # the largest integer every provider and database accepts


@dataclass(frozen=True)
class _Rule:
    """The values one parameter accepts."""

    lowest: float
    highest: float
    whole: bool = False
    unlimited: bool = False  # -1 is accepted too, and means "no limit"

    def parse(self, name: str, value: object) -> float:
        """
        The value as a number.

        Raises:
            ValueError: If it is not a number this parameter accepts
        """
        try:
            number = float(str(value))
        except ValueError:
            number = math.nan  # outside every range
        accepted: bool = self.lowest <= number <= self.highest or (self.unlimited and number == -1)
        if not accepted or (self.whole and not number.is_integer()):
            raise ValueError(f"{name} must be {self}, not {value}")
        return int(number) if self.whole else number

    def __str__(self) -> str:
        if not self.whole:
            return f"a number between {self.lowest:g} and {self.highest:g}"
        return f"a whole number from {self.lowest} to {self.highest}{', or -1 for no limit' if self.unlimited else ''}"


_RULES: dict[str, _Rule] = {
    "temperature": _Rule(0, 2),
    "max_tokens": _Rule(1, MAX_WHOLE_NUMBER, whole=True, unlimited=True),
    "top_k": _Rule(0, MAX_WHOLE_NUMBER, whole=True),
    "top_p": _Rule(0, 1),
    "repeat_penalty": _Rule(0, 2),
    "context_size": _Rule(1, MAX_WHOLE_NUMBER, whole=True),
}


@dataclass(frozen=True)
class DecodingParameters:
    """
    How a chat model generates the text of an answer. A parameter without a value is left to the provider's default.

    Raises:
        ValueError: If a parameter has a value it does not accept
    """

    temperature: float | None = None
    max_tokens: int | None = None
    top_k: int | None = None
    top_p: float | None = None
    repeat_penalty: float | None = None
    context_size: int | None = None

    def __post_init__(self) -> None:
        for name, value in self.as_dict().items():
            if value is not None:
                _RULES[name].parse(name, value)

    @classmethod
    def names(cls) -> tuple[str, ...]:
        """The names of the parameters, as they are written in the configuration."""
        return tuple(field.name for field in fields(cls))

    @classmethod
    def from_values(cls, values: Mapping[str, object]) -> Self:
        """
        The parameters found among the given values, by name; the other values are ignored.

        Raises:
            ValueError: If a parameter has a value it does not accept
        """
        known: dict[str, Any] = {
            name: _RULES[name].parse(name, values[name]) for name in cls.names() if values.get(name) is not None
        }
        return cls(**known)

    def with_value(self, name: str, value: object) -> Self:
        """
        The same parameters, with another value for one of them.

        Raises:
            ValueError: If there is no parameter with this name, or it does not accept the value
        """
        if name not in _RULES:
            raise ValueError(f"Unknown parameter: {name}")
        return self.from_values({**self.as_dict(), name: value})

    def as_dict(self) -> dict[str, float | None]:
        """Every parameter by name, with None for those left to the provider."""
        return asdict(self)
