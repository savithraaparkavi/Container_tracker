import pytest

from app.validators.iso6346 import ContainerIdError, validate_container_id


def test_valid_container_id_is_normalized() -> None:
    assert validate_container_id(" abcu 1234560 ") == "ABCU1234560"


@pytest.mark.parametrize(
    "container_id",
    [
        "ABCU1234562",
        "ABCU12345A1",
        "ABCU123456",
        "ABCA1234561",
    ],
)
def test_invalid_container_ids_are_rejected(container_id: str) -> None:
    with pytest.raises(ContainerIdError):
        validate_container_id(container_id)
