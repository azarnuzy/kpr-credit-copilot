"""Convert extraction data into Pydantic objects."""

from typing import TypeVar

from pydantic import BaseModel

M = TypeVar("M", bound=BaseModel)


def parse_model(extracted: dict, key: str, model: type[M]) -> M | None:
    data = (extracted or {}).get(key)
    if not data:
        return None
    return model.model_validate(data)