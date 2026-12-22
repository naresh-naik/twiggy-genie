import pytest

from twiggy.genie import affirmative, parse, quantity
from twiggy.hinglish import normalize


def test_spoken_hindi():
    s = normalize("मुझे दो तीखा वेज डोसा बिना मूंगफली ६०० रुपये के अंदर ३० मिनट में चाहिए।")
    assert quantity(s) == 2
    assert parse(s) == (
        {"diet": "veg", "exclude_allergens": ["peanut"], "max_total": 600, "max_eta_minutes": 30},
        {"min_spice": 4, "query": "dosa"},
    )


@pytest.mark.parametrize(
    "phrase, expected",
    [
        ("मेरा कार्ट दिखाओ", "review cart"),
        ("इसे दो कर दो", "make it do"),
        ("isko add kar do", "add it"),
        ("mera order kahan hai", "track order"),
        ("paneer hata do", "paneer remove"),
        ("नहीं", "nahi"),
        ("मुझे पनीर दिखाओ", "paneer suggest"),
    ],
)
def test_commands(phrase, expected):
    assert normalize(phrase) == expected


def test_grouped_exclusions():
    rules, _ = parse(normalize("bina moongphali aur doodh dosa ₹300 ke neeche"))
    assert rules == {"exclude_allergens": ["dairy", "peanut"], "max_total": 299}
    with pytest.raises(ValueError):
        parse(normalize("bina til dosa"))


def test_consent():
    assert affirmative("हाँ जी।")
    assert not affirmative("हाँ?")
    assert not affirmative("हाँ लेकिन नहीं")
