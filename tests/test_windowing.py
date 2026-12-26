import unittest

from disctag.windowing import DEFAULT_HEIGHT, DEFAULT_WIDTH, WINDOW_FRAME, plan_window


class WindowPlanTests(unittest.TestCase):
    def assert_fits(self, plan, area, scale):
        x, y, width, height = area
        frame = round(WINDOW_FRAME * scale)
        self.assertGreaterEqual(plan.x, x)
        self.assertGreaterEqual(plan.y, y)
        self.assertLessEqual(plan.x + plan.width, x + width)
        self.assertLessEqual(plan.y + plan.height + frame, y + height)
        self.assertLessEqual(plan.minimum_width, width)
        self.assertLessEqual(plan.minimum_height + frame, height)

    def test_laptop_screens_fit_above_the_taskbar(self):
        # 1920×1080 的屏幕，任务栏 48 像素，缩放 100% / 125% / 150%。
        for scale in (1.0, 1.25, 1.5):
            with self.subTest(scale=scale):
                area = (0, 0, 1920, 1032)
                plan = plan_window(*area, scale)
                self.assert_fits(plan, area, scale)
                # 高度不够默认值时用满工作区。
                self.assertEqual(plan.height, 1032 - round(WINDOW_FRAME * scale))

    def test_large_screen_keeps_the_default_size_and_centers_it(self):
        area = (0, 0, 2560, 1392)
        plan = plan_window(*area, 1.0)
        self.assert_fits(plan, area, 1.0)
        self.assertEqual((plan.width, plan.height), (DEFAULT_WIDTH, DEFAULT_HEIGHT))
        self.assertEqual(plan.x, (2560 - DEFAULT_WIDTH) // 2)

    def test_work_area_offset_is_respected(self):
        # 任务栏在顶部或左侧时，工作区不从 (0, 0) 开始。
        area = (80, 40, 2480, 1400)
        self.assert_fits(plan_window(*area, 1.0), area, 1.0)


if __name__ == "__main__":
    unittest.main()
