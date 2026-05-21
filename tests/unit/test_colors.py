"""
Тесты для утилит работы с цветами.
"""

from app.utils.colors import (
    calculate_median,
    get_chunk_color,
    get_sentiment_color,
    hex_to_rgb,
    interpolate_color,
    lerp,
    rgb_to_hex,
)


class TestLerp:
    def test_lerp_at_0(self):
        assert lerp(0, 100, 0) == 0

    def test_lerp_at_1(self):
        assert lerp(0, 100, 1) == 100

    def test_lerp_at_mid(self):
        assert lerp(0, 100, 0.5) == 50

    def test_lerp_negative(self):
        assert lerp(-50, 50, 0.5) == 0


class TestHexRgbConversion:
    def test_hex_to_rgb(self):
        assert hex_to_rgb("#ff0000") == (255, 0, 0)
        assert hex_to_rgb("#00ff00") == (0, 255, 0)
        assert hex_to_rgb("#0000ff") == (0, 0, 255)
        assert hex_to_rgb("#3b82f6") == (59, 130, 246)

    def test_rgb_to_hex(self):
        assert rgb_to_hex((255, 0, 0)) == "#ff0000"
        assert rgb_to_hex((0, 255, 0)) == "#00ff00"
        assert rgb_to_hex((0, 0, 255)) == "#0000ff"
        assert rgb_to_hex((59, 130, 246)) == "#3b82f6"

    def test_roundtrip(self):
        original = "#a1b2c3"
        assert rgb_to_hex(hex_to_rgb(original)) == original


class TestInterpolateColor:
    def test_interpolate_red_to_green(self):
        result = interpolate_color((255, 0, 0), (0, 255, 0), 0.5)
        assert result[0] == 127
        assert result[1] == 127
        assert result[2] == 0

    def test_interpolate_at_start(self):
        result = interpolate_color((255, 0, 0), (0, 255, 0), 0)
        assert result == (255, 0, 0)

    def test_interpolate_at_end(self):
        result = interpolate_color((255, 0, 0), (0, 255, 0), 1)
        assert result == (0, 255, 0)


class TestGetChunkColor:
    def test_proposal_color(self):
        color = get_chunk_color("proposal", 0.5)
        assert color == "#3b82f6"

    def test_solution_color(self):
        color = get_chunk_color("solution", 0.5)
        assert color == "#14b8a6"

    def test_personal_color(self):
        color = get_chunk_color("personal", 0.5)
        assert color == "#f97316"

    def test_praise_positive_sentiment(self):
        color = get_chunk_color("praise", 1.0)
        assert color == "#22c55e"

    def test_praise_negative_sentiment(self):
        color = get_chunk_color("praise", -1.0)
        assert color == "#ef4444"

    def test_praise_neutral_sentiment(self):
        color = get_chunk_color("praise", 0.0)
        assert color == "#6b7280"

    def test_problem_negative_sentiment(self):
        color = get_chunk_color("problem", -1.0)
        assert color == "#ef4444"

    def test_problem_positive_sentiment(self):
        color = get_chunk_color("problem", 1.0)
        assert color == "#22c55e"

    def test_sentiment_clamped_positive(self):
        color = get_chunk_color("praise", 2.0)
        assert color == "#22c55e"

    def test_sentiment_clamped_negative(self):
        color = get_chunk_color("praise", -2.0)
        assert color == "#ef4444"

    def test_fractional_sentiment(self):
        color = get_chunk_color("praise", 0.5)
        assert color == "#469b6f"


class TestCalculateMedian:
    def test_median_odd(self):
        assert calculate_median([1, 2, 3]) == 2

    def test_median_even(self):
        assert calculate_median([1, 2, 3, 4]) == 2.5

    def test_median_single(self):
        assert calculate_median([5]) == 5

    def test_median_empty(self):
        assert calculate_median([]) == 0.0

    def test_median_negative(self):
        assert calculate_median([-1, 0, 1]) == 0

    def test_median_sorted(self):
        assert calculate_median([1, 3, 2]) == 2


class TestGetSentimentColor:
    def test_positive_sentiment(self):
        color = get_sentiment_color(1.0)
        assert color == "#22c55e"

    def test_negative_sentiment(self):
        color = get_sentiment_color(-1.0)
        assert color == "#ef4444"

    def test_neutral_sentiment(self):
        color = get_sentiment_color(0.0)
        assert color == "#6b7280"

    def test_fractional_sentiment(self):
        color = get_sentiment_color(0.5)
        assert color == "#469b6f"
