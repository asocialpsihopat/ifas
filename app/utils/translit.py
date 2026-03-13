"""Утилиты для транслитерации кириллицы.

Модуль предоставляет двустороннюю однозначную транслитерацию
для использования в Telegram боте (имена топиков в командах).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TransliterationTable:
    """Таблица транслитерации."""

    cyrillic_to_latin: dict[str, str]
    latin_to_cyrillic: dict[str, str]


RUSSIAN_TABLE = TransliterationTable(
    cyrillic_to_latin={
        # Буквы
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "g",
        "д": "d",
        "е": "ye",  # используем "ye" для однозначности
        "ё": "yo",
        "ж": "zh",
        "з": "z",
        "и": "i",
        "й": "j",
        "к": "k",
        "л": "l",
        "м": "m",
        "н": "n",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "у": "u",
        "ф": "f",
        "х": "kh",  # используем "kh" чтобы не конфликтовать
        "ц": "ts",
        "ч": "ch",
        "ш": "sh",
        "щ": "shch",
        "ъ": "~~",  # уникальный маркер для твёрдого знака
        "ы": "yy",
        "ь": "^^",  # уникальный маркер для мягкого знака
        "э": "je",
        "ю": "yu",
        "я": "ya",
        # Заглавные
        "А": "A",
        "Б": "B",
        "В": "V",
        "Г": "G",
        "Д": "D",
        "Е": "Ye",
        "Ё": "Yo",
        "Ж": "Zh",
        "З": "Z",
        "И": "I",
        "Й": "J",
        "К": "K",
        "Л": "L",
        "М": "M",
        "Н": "N",
        "О": "O",
        "П": "P",
        "Р": "R",
        "С": "S",
        "Т": "T",
        "У": "U",
        "Ф": "F",
        "Х": "Kh",
        "Ц": "Ts",
        "Ч": "Ch",
        "Ш": "Sh",
        "Щ": "Shch",
        "Ъ": "~~",
        "Ы": "Yy",
        "Ь": "^^",
        "Э": "Je",
        "Ю": "Yu",
        "Я": "Ya",
    },
    latin_to_cyrillic={
        # Одиночные символы (строчные)
        "a": "а",
        "b": "б",
        "v": "в",
        "g": "г",
        "d": "д",
        "z": "з",
        "i": "и",
        "k": "к",
        "l": "л",
        "m": "м",
        "n": "н",
        "o": "о",
        "p": "п",
        "r": "р",
        "s": "с",
        "t": "т",
        "u": "у",
        "f": "ф",
        "h": "х",  # для обратной совместимости
        # Одиночные символы (заглавные)
        "A": "А",
        "B": "Б",
        "V": "В",
        "G": "Г",
        "D": "Д",
        "Z": "З",
        "I": "И",
        "K": "К",
        "L": "Л",
        "M": "М",
        "N": "Н",
        "O": "О",
        "P": "П",
        "R": "Р",
        "S": "С",
        "T": "Т",
        "U": "У",
        "F": "Ф",
        "H": "Х",  # для обратной совместимости
        # Многобуквенные соответствия (однозначные)
        "ye": "е",  # lowercase
        "Ye": "Е",  # uppercase
        "yo": "ё",
        "Yo": "Ё",
        "zh": "ж",
        "Zh": "Ж",
        "j": "й",
        "ts": "ц",
        "Ts": "Ц",
        "ch": "ч",
        "Ch": "Ч",
        "sh": "ш",
        "Sh": "Ш",
        "shch": "щ",
        "Shch": "Щ",
        "yy": "ы",
        "Yy": "Ы",
        "kh": "х",
        "Kh": "Х",
        "je": "э",
        "Je": "Э",
        "yu": "ю",
        "Yu": "Ю",
        "ya": "я",
        "Ya": "Я",
        # Маркеры для знаков
        "~~": "ъ",
        "^^": "ь",
    },
)


def to_latin(text: str) -> str:
    """Преобразует кириллический текст в латиницу.

    Args:
        text: Текст на кириллице.

    Returns:
        Текст на латинице.
    """
    result = []
    i = 0
    while i < len(text):
        # Пробелы сохраняем как есть
        if text[i] == " ":
            result.append(" ")
            i += 1
            continue

        # Проверяем двухсимвольные комбинации (ё, шч)
        if i + 1 < len(text):
            two_char = text[i : i + 2]
            if two_char in RUSSIAN_TABLE.cyrillic_to_latin:
                result.append(RUSSIAN_TABLE.cyrillic_to_latin[two_char])
                i += 2
                continue

        # Одиночные символы
        char = text[i]
        if char in RUSSIAN_TABLE.cyrillic_to_latin:
            result.append(RUSSIAN_TABLE.cyrillic_to_latin[char])
        else:
            # Неизвестный символ — оставляем как есть
            result.append(char)
        i += 1

    return "".join(result)


def to_cyrillic(text: str) -> str:
    """Преобразует латинизированный текст обратно в кириллицу.

    Args:
        text: Текст на латинице.

    Returns:
        Текст на кириллице.
    """
    result = []
    i = 0
    text_len = len(text)

    while i < text_len:
        # Пробелы сохраняем как есть
        if text[i] == " ":
            result.append(" ")
            i += 1
            continue

        # Проверяем четырёхсимвольные комбинации (shch)
        if i + 3 < text_len:
            four_char = text[i : i + 4]
            if four_char in RUSSIAN_TABLE.latin_to_cyrillic:
                result.append(RUSSIAN_TABLE.latin_to_cyrillic[four_char])
                i += 4
                continue

        # Проверяем трёхсимвольные комбинации
        if i + 2 < text_len:
            three_char = text[i : i + 3]
            if three_char in RUSSIAN_TABLE.latin_to_cyrillic:
                result.append(RUSSIAN_TABLE.latin_to_cyrillic[three_char])
                i += 3
                continue

        # Проверяем двухсимвольные комбинации
        if i + 1 < text_len:
            two_char = text[i : i + 2]
            # Особый случай: ye -> е, Ye -> Е (по регистру первого символа)
            if two_char == "ye":
                result.append("е")
                i += 2
                continue
            if two_char == "Ye":
                result.append("Е")
                i += 2
                continue
            if two_char in RUSSIAN_TABLE.latin_to_cyrillic:
                result.append(RUSSIAN_TABLE.latin_to_cyrillic[two_char])
                i += 2
                continue

        # Одиночные символы
        char = text[i]
        if char in RUSSIAN_TABLE.latin_to_cyrillic:
            result.append(RUSSIAN_TABLE.latin_to_cyrillic[char])
        else:
            # Неизвестный символ — оставляем как есть
            result.append(char)
        i += 1

    return "".join(result)
