import unittest

from renderer_4k.renderer_4k import build_4k_render_graph, progress_percentage


class RendererGraphTests(unittest.TestCase):
    def test_visualizer_none_does_not_leave_an_unused_audio_split(self):
        graph = build_4k_render_graph(
            images=["one.png", "two.png"],
            total_duration=1.0,
            visualizer_style="none",
            audio_mastering="original",
        )

        self.assertIn("[0:a]anull[master_audio]", graph["filter_complex"])
        self.assertNotIn("vis_audio", graph["filter_complex"])

    def test_visualizer_keeps_audio_split_for_overlay(self):
        graph = build_4k_render_graph(
            images=["one.png", "two.png"],
            total_duration=1.0,
            visualizer_style="neon_wave",
        )

        self.assertIn("asplit=2[master_audio][vis_audio]", graph["filter_complex"])
        self.assertIn("[vis_audio]showwaves", graph["filter_complex"])

    def test_progress_percentage_is_clamped_to_valid_range(self):
        self.assertEqual(progress_percentage(-75_000, 0.3), 0.0)
        self.assertEqual(progress_percentage(150_000, 0.3), 50.0)
        self.assertEqual(progress_percentage(900_000, 0.3), 99.9)
        with self.assertRaises(ValueError):
            progress_percentage(0, 0.0)


if __name__ == "__main__":
    unittest.main()
