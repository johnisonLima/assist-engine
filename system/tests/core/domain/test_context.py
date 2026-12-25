from dataclasses import FrozenInstanceError

import pytest

from core.domain.context import Context


def test_context_is_immutable():
    context = Context()

    with pytest.raises(FrozenInstanceError):
        context.value = "changed"
