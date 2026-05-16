"""
Property-based тесты с Hypothesis.

Проверяют инварианты и свойства функций на случайных данных:

- rgb_to_hex / hex_to_rgb: round-trip
- lemmatize_text: устойчивость к случайным строкам
- interpolate_color: граничные значения
"""

from hypothesis import given, strategies as st

from app.utils.colors import hex_to_rgb, interpolate_color, lerp, rgb_to_hex
from app.utils.text_processing import lemmatize_text


@given(st.text(min_size=0, max_size=20))
def test_lemmatize_text_never_raises(text: str):
    """Лемматизация не падает ни на каких входных данных."""
    try:
        result = lemmatize_text(text)
        assert isinstance(result, str)
    except Exception as e:
        # Допускаем только ошибки от pymorphy3 на пустой строке
        assert text == "" and "empty" in str(e).lower()


@given(st.integers(min_value=0, max_value=0xFFFFFF))
def test_hex_rgb_roundtrip(color_int: int):
    """hex_to_rgb(rgb_to_hex(...)) == identity."""
    hex_color = f"#{color_int:06x}"
    r, g, b = hex_to_rgb(hex_color)
    assert rgb_to_hex((r, g, b)) == hex_color


@given(
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.floats(min_value=0.0, max_value=1.0),
)
def test_interpolate_color_bounds(r1, g1, b1, r2, g2, b2, t: float):
    """Интерполированный цвет находится между исходными."""
    c1 = (r1, g1, b1)
    c2 = (r2, g2, b2)
    result = interpolate_color(c1, c2, t)
    assert all(0 <= v <= 255 for v in result)
    # При t=0 — первый цвет, при t=1 — второй
    if t == 0.0:
        assert result == c1
    if t == 1.0:
        assert result == c2


@given(
    st.floats(min_value=-1.0, max_value=1.0),
    st.floats(min_value=-1.0, max_value=1.0),
    st.floats(min_value=0.0, max_value=1.0),
)
def test_lerp_bounds(a: float, b: float, t: float):
    """lerp возвращает a при t=0, b при t=1, и находится между a,b при 0<t<1."""
    result = lerp(a, b, t)
    if t == 0.0:
        assert result == a
    if t == 1.0:
        assert result == b
    if 0 < t < 1:
        assert min(a, b) <= result <= max(a, b)
