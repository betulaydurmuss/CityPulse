import pytest

from pipeline.provinces import NUTS1_NAMES, PROVINCES, plate_for, try_plate_for


def test_there_are_81_provinces_with_unique_plates() -> None:
    plates = [province.plate for province in PROVINCES]
    assert sorted(plates) == list(range(1, 82))


def test_every_province_belongs_to_a_known_region() -> None:
    assert {province.nuts1 for province in PROVINCES} == set(NUTS1_NAMES)


@pytest.mark.parametrize(
    ("spelling", "plate"),
    [
        ("Eskişehir", 26),
        ("Eskisehir", 26),
        ("ESKİŞEHİR", 26),
        ("eskişehir ili", 26),
        ("İstanbul", 34),
        ("ISTANBUL", 34),
        ("Izmir", 35),
        ("Afyon", 3),
        ("K.Maraş", 46),
        ("Iğdır", 76),
        ("Igdir", 76),
        ("Şanlıurfa", 63),
        ("Mersin", 33),
        ("Içel", 33),
        ("Düzce", 81),
    ],
)
def test_matches_common_spellings(spelling: str, plate: int) -> None:
    assert plate_for(spelling) == plate


def test_unknown_names_are_reported() -> None:
    assert try_plate_for("Atlantis") is None
    with pytest.raises(KeyError):
        plate_for("Atlantis")
