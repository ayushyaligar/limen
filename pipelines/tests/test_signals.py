import pytest

from pipelines.common.signals import experience, is_restricted, read_signals, visa_offer


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Visa sponsorship is not offered for this role.", ("no", None)),
        ("Xero is not able to offer visa sponsorship for this role.", ("no", None)),
        (
            "You must be work authorized in the United States without the need for new visa "
            "sponsorship.",
            ("no", None),
        ),
        ("This position is not eligible for immigration sponsorship.", ("no", None)),
        ("✅ We can sponsor visas", ("yes", None)),
        ("✅ We can sponsor visas for the UK (not Spain)", ("yes", "GB")),
        (
            "We can sponsor visas to Germany; for any other country, you need to have existing "
            "right to work.",
            ("yes", "DE"),
        ),
        # Says nothing about visas for this job:
        ("Act as executive sponsor for our largest customers.", (None, None)),
        ("Receive technology without sponsorship for an export license.", (None, None)),
        ("Company sponsorship may be available for eligible candidates.", (None, None)),
        ("Elastic will sponsor the clearance process; no visa needed.", (None, None)),
        ("Integrate Visa and Mastercard payments.", (None, None)),
    ],
)
def test_visa_offer(text, expected):
    assert visa_offer(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Active US Security clearance, or eligibility to obtain one.", True),
        ("Must be a US Citizen", True),
        ("U.S. citizenship is required to access classified information.", True),
        ("Security clearance is a strong advantage.", False),
        ("We hire regardless of race, citizenship, age or gender.", False),
        ("Card processing, clearance and settlement.", False),
    ],
)
def test_restricted(text, expected):
    assert is_restricted(text) is expected


def test_entry_level():
    assert read_signals("Junior Data Analyst", "").is_entry_level
    assert not read_signals("Internal Tools Engineer", "").is_entry_level


@pytest.mark.parametrize(
    ("title", "text", "expected"),
    [
        ("Software Engineer Intern", "", "entry"),
        ("Software Engineer", "0-2 years of experience", "entry"),
        ("Software Engineer", "1-3 years of software engineering experience", "entry"),
        ("Software Engineer", "2+ years of experience", "early"),
        ("Software Engineer", "At least three years of engineering experience", "experienced"),
        # The strictest line decides.
        ("Software Engineer", "5+ years of experience\n1+ years working with Go", "experienced"),
        ("Senior Engineer", "1+ years of experience", "experienced"),
        ("Engineering Manager", "1+ years of management experience", "experienced"),
        ("Associate Product Manager", "0-1 years of experience", "entry"),
        ("Software Engineer", "Experience with Python", None),
        ("Software Engineer", "Our company was founded 2 years ago", None),
    ],
)
def test_experience(title, text, expected):
    assert experience(title, text) == expected
    assert read_signals(title, text).is_entry_level is (expected == "entry")
