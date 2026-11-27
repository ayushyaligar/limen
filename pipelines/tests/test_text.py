from pipelines.common.text import html_to_text


def test_unescapes_then_strips_tags():
    raw = (
        "&lt;h2&gt;&lt;strong&gt;Who we are&lt;/strong&gt;&lt;/h2&gt;"
        "&lt;p&gt;world’s &amp;amp; more&lt;/p&gt;"
    )
    assert html_to_text(raw) == "Who we are\n\nworld’s & more"


def test_empty_input():
    assert html_to_text(None) == ""
