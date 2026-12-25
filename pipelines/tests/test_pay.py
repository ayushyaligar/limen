import html

import pytest

from pipelines.common.model import Place, Posting
from pipelines.common.pay import extract_pays, greenhouse_boxes, settle_period, to_number


def pays(text="", *countries, boxes=(), **salary):
    posting = Posting(
        "test", "1", "Engineer", None, None, None, text, None, None, True, **salary
    )  # fmt: skip
    return extract_pays(posting, [Place(c, None, c, False) for c in countries], list(boxes))


def short(found):
    return [(p.low, p.high, p.currency, p.period, p.country_code) for p in found]


def box(title, low, high, description=""):
    return html.escape(
        f'<div class="content-pay-transparency"><div class="pay-input">'
        f'<div class="description"><p>{description}</p></div><div class="title">{title}</div>'
        f'<div class="pay-range"><span>{low}</span><span class="divider">&mdash;</span>'
        f"<span>{high}</span></div></div></div>"
    )


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("$120,000", 120_000),
        ("€25.000", 25_000),
        ("£62,400.00", 62_400),
        ("€9,99", 9.99),
        ("85 000 zł", 85_000),
        ("120k", 120_000),
        ("1.502.000 kr NOK", 1_502_000),  # NOK ends in K but isn't "thousands"
        ("USD", None),
    ],
)
def test_to_number(raw, expected):
    assert to_number(raw) == expected


@pytest.mark.parametrize(
    "low, high, currency, stated, expected",
    [
        (120_000, 150_000, "USD", "year", (120_000, 150_000, "year", False)),
        (120_000, 150_000, "USD", None, (120_000, 150_000, "year", True)),
        (52, 65, "USD", None, (52, 65, "hour", True)),
        (52, 65, "USD", "year", (52, 65, "hour", True)),  # "annual bonus" nearby
        (7_122, 8_903, "EUR", None, (7_122, 8_903, "month", True)),
        (200, 330, "USD", "year", (200_000, 330_000, "year", False)),  # typed in thousands
        (170.4, 255.6, "USD", None, (170_400, 255_600, "year", True)),
        (0.01, 0.01, "USD", None, None),  # placeholder
    ],
)
def test_settle_period(low, high, currency, stated, expected):
    assert settle_period(low, high, currency, stated) == expected


def test_greenhouse_boxes_one_per_zone():
    content = box("Zone 1 Pay Range", "$139,000", "$208,000 USD") + box(
        "Zone 2 Pay Range", "$125,000", "$187,000 USD"
    )
    found = pays("", "US", boxes=greenhouse_boxes(content))
    assert short(found) == [
        (139_000, 208_000, "USD", "year", "US"),
        (125_000, 187_000, "USD", "year", "US"),
    ]
    assert (found[0].origin, found[0].label) == ("box", "Zone 1 Pay Range")


def test_box_on_target_earnings():
    content = box(
        "", "€105.100", "€166.200 EUR", "Typical On-Target Earnings range (Base Salary + Variable)"
    )
    assert [p.kind for p in pays("", "DE", boxes=greenhouse_boxes(content))] == ["ote"]


def test_variable_only_range_is_not_a_salary():
    content = box("", "$107,500", "$170,100 USD", "The typical starting salary range is:") + box(
        "", "$46,000", "$72,800 USD", "The typical starting Target Variable range is:"
    )
    assert [p.low for p in pays("", "US", boxes=greenhouse_boxes(content))] == [107_500]
    text = (
        "Estimated annual salary of $150,000 - $190,000. "
        "Estimated variable compensation target of $40,000 - $50,000."
    )
    assert [p.low for p in pays(text, "US")] == [150_000]


def test_text_range_followed_by_a_plus():
    text = "Base salary range: £62,400.00 – £93,600.00 + 30% OTE"
    found = pays(text, "GB")
    assert short(found) == [(62_400, 93_600, "GBP", "year", "GB")]
    assert found[0].kind == "base"


def test_each_country_gets_its_own_range():
    text = (
        "For Germany based hires: Estimated annual salary is between €116,000 - €182,000. "
        "For Netherlands based hires: Estimated annual salary is between €111,000 - €174,000. "
        "For Portugal based hires: Estimated annual salary is between €80,000 - €110,000."
    )
    assert [p.country_code for p in pays(text, "DE", "NL", "PT")] == ["DE", "NL", "PT"]
    # Portugal's pay is not German pay just because Germany is the only euro country listed.
    assert [p.country_code for p in pays(text, "DE")] == ["DE", None, None]


def test_unnamed_euro_range_on_two_euro_countries_is_unclear():
    assert short(pays("The salary range is €80,000 - €100,000.", "DE", "IE"))[0][-1] is None


def test_bare_dollar_uses_the_country():
    text = "The annual salary range is $150,000 - $190,000."
    assert short(pays(text, "AU")) == [(150_000, 190_000, "AUD", "year", "AU")]
    assert short(pays("Toronto salary range: $150,000 - $190,000", "US", "CA"))[0][2:] == (
        "CAD",
        "year",
        "CA",
    )


def test_single_figure_needs_a_period():
    assert short(pays("This hourly position has a pay rate of $60 per hour.", "US")) == [
        (60, 60, "USD", "hour", "US")
    ]
    assert pays("Compensation is great and we raised $60 from our mums.", "US") == []


@pytest.mark.parametrize(
    "text",
    [
        "Competitive salary. Relocation support: up to €2,500 and 4 weeks accommodation",
        "Compensation: great. You will own a $50M to $250M+ ARR business",
        "Salary: competitive. Learning budget of £500 per year",
        "Track record of closing $100k - $500k deals; competitive compensation",
    ],
)
def test_money_that_is_not_pay(text):
    assert pays(text, "US", "GB", "DE") == []


def test_platform_field_wins_over_text():
    found = pays(
        "Salary range: $1,000 - $2,000 monthly", "US",
        salary_min=100_000, salary_max=120_000, salary_currency="USD", salary_period="year",
    )  # fmt: skip
    assert [(p.origin, p.low) for p in found] == [("field", 100_000)]
