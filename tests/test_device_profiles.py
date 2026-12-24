import unittest
from shopbot.device_profiles import DESKTOP_PROFILES, random_desktop_profile, configured_profile
from types import SimpleNamespace


class DeviceProfileTests(unittest.TestCase):
    def test_configured_profile_is_stable(self):
        settings = SimpleNamespace(device_model="Configured", system_version="OS",
                                   app_version="1", lang_code="ru", system_lang_code="ru-RU")
        self.assertEqual(configured_profile(settings), configured_profile(settings))
        self.assertEqual(configured_profile(settings)["device"], "Configured")

    def test_taibot_profile_pool_and_shape(self):
        self.assertGreaterEqual(len(DESKTOP_PROFILES), 15)
        for _ in range(20):
            profile = random_desktop_profile()
            self.assertIn((profile["device"], profile["sdk"]), DESKTOP_PROFILES)
            self.assertEqual(profile["app_version"], "7.4.7")
            self.assertNotIn("Samsung", profile["device"])
