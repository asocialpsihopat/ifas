"""Tests for translit module."""

import pytest

from app.utils.translit import to_cyrillic, to_latin


class TestToLatin:
    """Tests for to_latin function."""

    def test_simple_words(self):
        """Простые слова без специальных символов."""
        assert to_latin("еда") == "yeda"
        assert to_latin("организация") == "organizatsiya"
        assert to_latin("вода") == "voda"

    def test_hard_sign(self):
        """Твёрдый знак (ъ)."""
        assert to_latin("объект") == "obyyyekt"
        assert to_latin("подъезд") == "podyyyezd"

    def test_soft_sign(self):
        """Мягкий знак (ь)."""
        assert to_latin("ель") == "yelxx"
        assert to_latin("быль") == "byilxx"

    def test_yeri(self):
        """Ы."""
        assert to_latin("быт") == "byit"
        assert to_latin("мышь") == "myishxx"

    def test_yo(self):
        """Ё."""
        assert to_latin("ёжик") == "yozhik"
        assert to_latin("тёща") == "tyoshcha"

    def test_dash(self):
        """Дефис."""
        assert to_latin("арт-объекты") == "art__obyyyektyi"
        assert to_latin("кафе-мороженое") == "kafye__morozhyenoye"

    def test_capital_letters(self):
        """Заглавные буквы."""
        assert to_latin("Бессонница") == "Byessonnitsa"
        assert to_latin("Еда") == "Yeda"

    def test_mixed(self):
        """Смешанные случаи."""
        assert to_latin("много") == "mnogo"
        assert to_latin("хорошо") == "khorosho"
        assert to_latin("центр") == "tsyentr"


class TestToCyrillic:
    """Tests for to_cyrillic function."""

    def test_simple_words(self):
        """Простые слова без специальных символов."""
        assert to_cyrillic("yeda") == "еда"
        assert to_cyrillic("organizatsiya") == "организация"
        assert to_cyrillic("voda") == "вода"

    def test_hard_sign(self):
        """Твёрдый знак (ъ)."""
        assert to_cyrillic("obyyyekt") == "объект"
        assert to_cyrillic("podyyyezd") == "подъезд"

    def test_soft_sign(self):
        """Мягкий знак (ь)."""
        assert to_cyrillic("yelxx") == "ель"
        assert to_cyrillic("byilxx") == "быль"

    def test_yeri(self):
        """Ы."""
        assert to_cyrillic("byit") == "быт"
        assert to_cyrillic("myishxx") == "мышь"

    def test_yo(self):
        """Ё."""
        assert to_cyrillic("yozhik") == "ёжик"
        assert to_cyrillic("tyoshcha") == "тёща"

    def test_dash(self):
        """Дефис."""
        assert to_cyrillic("art__obyyyektyi") == "арт-объекты"
        assert to_cyrillic("kafye__morozhyenoye") == "кафе-мороженое"

    def test_capital_letters(self):
        """Заглавные буквы."""
        assert to_cyrillic("Byessonnitsa") == "Бессонница"
        assert to_cyrillic("Yeda") == "Еда"


class TestBidirectional:
    """Tests for bidirectional transliteration (round-trip)."""

    @pytest.mark.parametrize(
        "text",
        [
            "еда",
            "организация",
            "объект",
            "подъезд",
            "ель",
            "эхо",
            "Бессонница",
            "ёжик",
            "щётка",
            "все",
            "где",
            "быль",
            "много",
            "тьма",
            "хорошо",
            "центр",
            "час",
            "шесть",
            "вода",
            "объём",
            "йогурт",
            "фейерверк",
            "тёща",
            "арт-объекты",
            "артдашобъекты",
        ],
    )
    def test_round_trip(self, text: str):
        """Проверка двусторонней транслитерации."""
        latin = to_latin(text)
        back = to_cyrillic(latin)
        assert text == back, f"Round trip failed: {text} -> {latin} -> {back}"
