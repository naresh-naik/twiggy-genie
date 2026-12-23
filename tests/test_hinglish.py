from unittest.mock import AsyncMock

import pytest

from twiggy.genie import affirmative, parse, quantity, respond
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
        ("इसे जोड़ दो", "add it"),
        ("इसे जो\u095c दो", "add it"),
        ("kuch meetha chahiye", "kuch dessert chahiye"),
        ("dosa order do", "dosa order"),
    ],
)
def test_commands(phrase, expected):
    assert normalize(phrase) == expected


def test_grouped_exclusions():
    rules, _ = parse(normalize("bina moongphali aur doodh dosa ₹300 ke neeche"))
    assert rules == {"exclude_allergens": ["dairy", "peanut"], "max_total": 299}
    with pytest.raises(ValueError):
        parse(normalize("bina til dosa"))


@pytest.mark.parametrize(
    "text,count",
    [("dosa order do", None), ("masala dosa do plate", 2), ("dosa teen chahiye", 3)],
)
def test_spoken_quantity(text, count):
    assert quantity(normalize(text)) == count


def test_hindi_allergy():
    rules, search = parse(normalize("मूंगफली से एलर्जी है, डोसा दे दो"))
    assert rules == {"exclude_allergens": ["peanut"]} and search == {"query": "dosa"}


@pytest.mark.parametrize(
    "text,args",
    [
        ("ek hata do", {"operation": "set", "quantity": 2}),
        ("remove one dosa", {"operation": "set", "quantity": 2}),
        ("3 hata do", {"operation": "remove"}),
        ("dosa hata do", {"operation": "remove"}),
    ],
)
async def test_partial_removal(text, args):
    line = {"dish_id": "D", "name": "Dosa", "quantity": 3, "price": 90, "spice_level": 1}
    call = AsyncMock(side_effect=[{"lines": [line], "revision": 1, "total": 270}, {"lines": []}])
    await respond(text, {"budget": 500}, {}, call, AsyncMock())
    sent = call.await_args_list[1]
    assert sent.args == ("add_to_cart",) and args.items() <= sent.kwargs.items()


def test_consent():
    assert affirmative("हाँ जी।")
    assert not affirmative("हाँ?")
    assert not affirmative("हाँ लेकिन नहीं")
