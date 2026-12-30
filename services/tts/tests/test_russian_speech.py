import unittest

from russian_speech import STRESS, prepare_russian


class RussianSpeechTests(unittest.TestCase):
    def test_scales_and_gender(self):
        self.assertEqual(prepare_russian("1 234 567 890 ₽"),
                         "один миллиард двести тридцать четыре миллиона пятьсот шестьдесят семь тысяч восемьсот девяносто рублей")
        self.assertEqual(prepare_russian("2 001 002"), "два миллиона одна тысяча два")
        self.assertEqual(prepare_russian("11000"), "одиннадцать тысяч")
        self.assertEqual(prepare_russian("1000000000000"), "один триллион")
        self.assertEqual(prepare_russian("1000000000000000"), "один квадриллион")
        self.assertEqual(prepare_russian("2,5 млн руб."), "две целых пять десятых миллиона рублей.")

    def test_weather(self):
        self.assertEqual(prepare_russian("−21 °C, 22 м/с, 11%"),
                         "минус двадцать один градус Цельсия, двадцать два метра в секунду, одиннадцать процЕнтов")
        self.assertEqual(prepare_russian("от минус 23 до 1 градусов"), "от минус двадцати трёх до одного градуса")
        self.assertEqual(prepare_russian("1,05 км"), "одна целая пять сотых киломЕтра")
        self.assertEqual(prepare_russian("Скорость МКС 8 км/с."), "Скорость эм ка эс восемь киломЕтров в секунду.")

    def test_calendar(self):
        self.assertEqual(prepare_russian("29.12.2026, 18:02 UTC"),
                         "двадцать девятое декабря две тысячи двадцать шестого года, восемнадцать часов две минуты ю ти си")
        self.assertEqual(prepare_russian("В 2023 году"), "В две тысячи двадцать третьем году")
        self.assertEqual(prepare_russian("31.02.2026"), "31.02.2026")

    def test_accent_and_abbreviations(self):
        self.assertEqual(prepare_russian("Каталог РФ, т. е. расчет"), "КаталОг эр эф, то есть расчёт")
        self.assertEqual(prepare_russian("М.А.Р.К. и GPS"), "Марк и джи пи эс")
        self.assertEqual(prepare_russian("за́мок и замо́к"), "зАмок и замОк")
        self.assertEqual(prepare_russian("около 8 км/с"), "около восьми киломЕтров в секунду")
        for key, value in STRESS.items():
            prompt = prepare_russian(key)
            self.assertNotIn("\u0301", prompt)
            self.assertEqual(prompt.lower(), value.replace("\u0301", ""))

    def test_city_stress_depends_on_context(self):
        self.assertEqual(prepare_russian("Население города"), "Население гОрода")
        self.assertEqual(prepare_russian("В центре города"), "В центре гОрода")
        self.assertEqual(prepare_russian("Крупные города"), "Крупные города")
        self.assertEqual(prepare_russian("Население города́"), "Население городА")

    def test_keep_identifiers(self):
        text = "Союз-2, 127.0.0.1, 007, https://example.org/2025/МЧС"
        self.assertEqual(prepare_russian(text), text)
