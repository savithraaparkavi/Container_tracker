import re


_CONTAINER_PATTERN = re.compile(r"^[A-Z]{3}[UJZ][0-9]{7}$")
_LETTER_VALUES = {
    "A": 10,
    "B": 12,
    "C": 13,
    "D": 14,
    "E": 15,
    "F": 16,
    "G": 17,
    "H": 18,
    "I": 19,
    "J": 20,
    "K": 21,
    "L": 23,
    "M": 24,
    "N": 25,
    "O": 26,
    "P": 27,
    "Q": 28,
    "R": 29,
    "S": 30,
    "T": 31,
    "U": 32,
    "V": 34,
    "W": 35,
    "X": 36,
    "Y": 37,
    "Z": 38,
}


class ContainerIdError(ValueError):
    pass


def validate_container_id(value: str) -> str:
    """Normalize and validate a container number, including its ISO 6346 check digit."""
    container_id = "".join(value.split()).upper()
    if not _CONTAINER_PATTERN.fullmatch(container_id):
        raise ContainerIdError(
            "Use 3 owner-code letters, an equipment category (U, J, or Z), "
            "6 serial digits, and 1 check digit."
        )

    weighted_sum = 0
    for position, character in enumerate(container_id[:10]):
        numeric_value = (
            _LETTER_VALUES[character] if character.isalpha() else int(character)
        )
        weighted_sum += numeric_value * (2**position)

    calculated_digit = (weighted_sum % 11) % 10
    if calculated_digit != int(container_id[10]):
        raise ContainerIdError(
            f"Check digit is incorrect; expected {calculated_digit}."
        )

    return container_id
