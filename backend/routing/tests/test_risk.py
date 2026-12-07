from django.test import SimpleTestCase

from routing.services.risk import Risk, assess, load_risk, rain_risk, snow_risk, wind_risk


class WindTests(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0, Risk.LOW), (24.9, Risk.LOW),
            (25, Risk.MODERATE), (34.9, Risk.MODERATE),
            (35, Risk.HIGH), (44.9, Risk.HIGH),
            (45, Risk.SEVERE), (54.9, Risk.SEVERE),
            (55, Risk.NO_TRAVEL), (80, Risk.NO_TRAVEL),
        ]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertEqual(wind_risk(mph), expected)


class RainTests(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0, Risk.LOW), (0.09, Risk.LOW),
            (0.10, Risk.MODERATE), (0.24, Risk.MODERATE),
            (0.25, Risk.HIGH), (0.49, Risk.HIGH),
            (0.50, Risk.SEVERE), (1.00, Risk.SEVERE),
            (1.01, Risk.NO_TRAVEL),
        ]
        for inches, expected in cases:
            with self.subTest(inches=inches):
                self.assertEqual(rain_risk(inches), expected)


class SnowTests(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0.4, Risk.LOW), (0.5, Risk.MODERATE), (1.0, Risk.HIGH),
            (2.0, Risk.SEVERE), (3.0, Risk.SEVERE), (3.1, Risk.NO_TRAVEL),
        ]
        for inches, expected in cases:
            with self.subTest(inches=inches):
                self.assertEqual(snow_risk(inches), expected)


class LoadRuleTests(SimpleTestCase):
    def test_55_mph_is_no_travel_even_empty(self):
        self.assertEqual(load_risk(55, 0), Risk.NO_TRAVEL)

    def test_45_mph_over_30k_is_no_travel(self):
        self.assertEqual(load_risk(45, 30_001), Risk.NO_TRAVEL)
        self.assertEqual(load_risk(45, 30_000), Risk.LOW)  # rule says "> 30,000"

    def test_35_mph_over_40k_is_severe(self):
        self.assertEqual(load_risk(35, 40_001), Risk.SEVERE)
        self.assertEqual(load_risk(35, 40_000), Risk.LOW)

    def test_light_wind_no_effect(self):
        self.assertEqual(load_risk(30, 80_000), Risk.LOW)


class AssessTests(SimpleTestCase):
    def test_worst_condition_wins(self):
        result = assess(wind_mph=10, rain_in=0.3, snow_in=0.6, load_lb=0)
        self.assertEqual(result["level"], Risk.HIGH)
        self.assertEqual(result["causes"], ["rain"])

    def test_heavy_load_upgrades_high_wind_to_severe(self):
        light = assess(wind_mph=40, rain_in=0, snow_in=0, load_lb=20_000)
        heavy = assess(wind_mph=40, rain_in=0, snow_in=0, load_lb=45_000)
        self.assertEqual(light["level"], Risk.HIGH)
        self.assertEqual(heavy["level"], Risk.SEVERE)
        self.assertEqual(heavy["causes"], ["load"])

    def test_calm_weather_has_no_causes(self):
        self.assertEqual(assess(5, 0, 0, 80_000), {"level": Risk.LOW, "causes": []})

    def test_label(self):
        self.assertEqual(Risk.NO_TRAVEL.label, "No Travel")
