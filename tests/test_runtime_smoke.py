import asyncio
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock


os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

try:
    import pygame
except ImportError:
    pygame = None

GAME_DIR = Path(__file__).resolve().parents[1] / "game"
sys.path.insert(0, str(GAME_DIR))


@unittest.skipUnless(
    pygame is not None and hasattr(pygame, "Surface"),
    "pygame is not installed",
)
class RuntimeSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from action import ask_angle_power
        from config import EXPLOSION_RADIUS
        from graphics import draw_explosion_frame, explode_in_city
        from main import Game
        from menu import MODE_SOLO_AI, _draw_menu, run_menu

        cls.Game = Game
        cls.EXPLOSION_RADIUS = EXPLOSION_RADIUS
        cls.MODE_SOLO_AI = MODE_SOLO_AI
        cls.ask_angle_power = staticmethod(ask_angle_power)
        cls.draw_explosion_frame = staticmethod(draw_explosion_frame)
        cls.explode_in_city = staticmethod(explode_in_city)
        cls.draw_menu = staticmethod(_draw_menu)
        cls.run_menu = staticmethod(run_menu)

    def setUp(self):
        self.game = self.Game()
        pygame.event.clear()
        self.game.sound.muted = True
        self.game.rng.seed(17)
        self.game.new_city()

    def tearDown(self):
        pygame.event.clear()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_boot_assets_city_and_render(self):
        self.game.draw_scene()
        self.game.blit_scaled()
        self.assertEqual((640, 400), self.game.vsurf.get_size())
        self.assertGreaterEqual(len(self.game.city.rects), 13)
        self.assertEqual(68, self.game.spr.gorilla_idle.get_height())
        self.assertEqual(76, self.game.spr.sun.get_width())
        blue = self.game.spr.get_gorilla(0, "idle")
        sad = self.game.spr.get_gorilla(0, "sad")
        orange = self.game.spr.get_gorilla(1, "idle")
        self.assertEqual(blue.get_size(), orange.get_size())
        self.assertEqual(blue.get_size(), sad.get_size())
        self.assertNotEqual(
            pygame.image.tobytes(blue, "RGBA"),
            pygame.image.tobytes(sad, "RGBA"),
        )
        self.assertGreater(
            self.game.spr.banana.get_width(),
            self.game.spr.banana.get_height(),
        )
        self.assertNotEqual(
            pygame.image.tobytes(blue, "RGBA"),
            pygame.image.tobytes(orange, "RGBA"),
        )

        from graphics import _wind_panel_rect

        wind_panel = _wind_panel_rect()
        self.assertGreaterEqual(wind_panel.left, 184)
        self.assertLessEqual(wind_panel.right, 640 // 2 - 53)
        self.assertLess(wind_panel.top, 47)

    def test_repeated_ui_and_weather_reuse_cached_surfaces(self):
        import random

        from ui import render_text

        first = render_text(self.game.font, "CACHE", (255, 255, 255))
        second = render_text(self.game.font, "CACHE", (255, 255, 255))
        self.assertIs(first, second)

        city = self.game.city
        city.set_atmosphere("snow", random.Random(31))
        city.draw_building_life(self.game.vsurf, 2.0)
        city.draw_weather_foreground(self.game.vsurf, 2.0, 2)
        life_stamp = city._building_life_stamp
        weather_stamp = city._weather_stamp
        life_layer = city._building_life_layer
        weather_layer = city._weather_layer

        city.draw_building_life(self.game.vsurf, 2.0)
        city.draw_weather_foreground(self.game.vsurf, 2.0, 2)
        self.assertEqual(life_stamp, city._building_life_stamp)
        self.assertEqual(weather_stamp, city._weather_stamp)
        self.assertIs(life_layer, city._building_life_layer)
        self.assertIs(weather_layer, city._weather_layer)

    def test_web_display_avoids_python_resize(self):
        original = self.game.screen
        with mock.patch("main.WEB_RUNTIME", True):
            self.game.sync_browser_display()
            self.game.resize_display(
                SimpleNamespace(size=(844, 390)),
            )
        self.assertIs(original, self.game.screen)
        self.assertEqual((640, 400), self.game.screen.get_size())

    def test_all_random_atmospheres_render_and_control_wind(self):
        import random

        from graphics import ATMOSPHERES

        seen = set()
        previous = None
        for seed, name in enumerate(ATMOSPHERES):
            self.game.city.set_atmosphere(name, random.Random(seed))
            self.game.wind = self.game.city.choose_wind(random.Random(seed + 20))
            self.game.draw_scene()
            seen.add(self.game.city.atmosphere_name)
            if name == "sunny":
                self.assertLessEqual(abs(self.game.wind), 4)
            if name == "night":
                moon_center = self.game.vsurf.get_at(self.game.sun_rect.center)[:3]
                self.assertGreater(sum(moon_center), 600)
                moon_eye = self.game.vsurf.get_at(
                    (self.game.sun_rect.centerx - 7, self.game.sun_rect.centery - 3)
                )[:3]
                self.assertLess(sum(moon_eye), 300)
            if name == "storm":
                self.assertGreaterEqual(abs(self.game.wind), 7)

        self.assertEqual(set(ATMOSPHERES), seen)

        roof = self.game.city.rects[0]
        sample = (roof.centerx, roof.top + 5)
        self.game.city.set_atmosphere("sunny", random.Random(91))
        sunny_color = self.game.city.mask.get_at(sample)[:3]
        self.game.city.set_atmosphere("storm", random.Random(92))
        storm_color = self.game.city.mask.get_at(sample)[:3]
        self.assertGreater(sum(sunny_color), sum(storm_color))

        self.game.rng.seed(42)
        for _ in range(20):
            self.game.city.generate(self.game.rng)
            self.assertNotEqual(previous, self.game.city.atmosphere_name)
            previous = self.game.city.atmosphere_name

    def test_building_lights_keep_living_while_aiming(self):
        windows = self.game.city._living_windows
        self.assertGreater(len(windows), 10)
        self.assertTrue(any(window["silhouette"] for window in windows))

        window = windows[0]
        cycle_start = (-window["phase"]) % window["period"]
        on_time = cycle_start + window["period"] * 0.10
        off_time = cycle_start + window["period"] * 0.86
        self.assertTrue(
            self.game.city._living_window_is_on(window, on_time)
        )
        self.assertFalse(
            self.game.city._living_window_is_on(window, off_time)
        )

    def test_city_styles_rooftop_objects_and_smoke(self):
        import random

        from graphics import CITY_STYLES

        rng = random.Random(1234)
        seen = set()
        roofs = set()
        for _ in range(70):
            self.game.city.generate(rng)
            seen.add(self.game.city.city_style_name)
            roofs.update(style["roof"] for style in self.game.city._styles)
            heights = [rect.height for rect in self.game.city.rects]
            self.assertGreaterEqual(max(heights) - min(heights), 42)
            if self.game.city.city_style_name in ("paris", "seaside"):
                self.assertGreaterEqual(
                    max(heights) - min(heights),
                    132,
                )

        self.assertEqual(set(CITY_STYLES), seen)
        self.assertTrue(
            {"billboard", "mansard", "neon", "solar", "dome", "dish"}
            .issubset(roofs)
        )

        self.explode_in_city(
            self.game.city,
            (320, 260),
            scene_time=2.0,
            strong=True,
        )
        self.assertTrue(self.game.city._smoke_plumes)
        self.assertTrue(self.game.city._debris_particles)
        self.assertGreater(
            self.game.city._smoke_plumes[-1]["duration"],
            6.0,
        )
        self.game.city.draw_damage_effects(self.game.vsurf, 2.5)

    def test_parachutists_fire_and_truck_stay_bounded(self):
        city = self.game.city
        building = city.rects[len(city.rects) // 2]
        for _ in range(5):
            launched = city.launch_parachutists(
                (building.centerx, building.top + 35),
                2.0,
                direction=1,
            )
            self.assertTrue(launched)
        self.assertGreaterEqual(len(city._parachutists), 2)
        self.assertLessEqual(len(city._parachutists), 8)
        for person in city._parachutists:
            source = city.rects[person["building_index"]]
            self.assertIn(
                int(person["x"]),
                (source.left + 3, source.right - 3),
            )
            self.assertGreaterEqual(person["y"], source.top + 26)
        before = len(city._parachutists)
        self.assertFalse(
            city.launch_parachutists((-100, 20), 2.0, direction=1)
        )
        self.assertEqual(before, len(city._parachutists))

        for offset in range(10):
            city.add_damage_effect(
                (320 + offset, 260),
                scene_time=2.0,
                strong=True,
            )
            if city._fires:
                break
        self.assertTrue(city._fires)
        self.assertLessEqual(len(city._fires), 2)
        self.assertIn("truck_start", city._fires[-1])
        self.assertNotIn("plane_start", city._fires[-1])
        for scene_time in (2.1, 3.0, 4.8, 7.5):
            city.draw_emergency_effects(self.game.vsurf, scene_time)

    def test_low_building_hit_collapses_to_rubble(self):
        city = self.game.city
        index = max(
            range(len(city.rects)),
            key=lambda item: city.rects[item].height,
        )
        original = city.rects[index].copy()
        high_impact = (original.centerx, original.top + 8)
        low_impact = (original.centerx, original.centery)
        self.assertFalse(city.should_collapse_at(high_impact))
        self.assertTrue(city.should_collapse_at(low_impact))

        collapse = city.collapse_building_at(low_impact, scene_time=1.0)
        self.assertIsNotNone(collapse)
        collapsed_index, old_rect, rubble = collapse
        self.assertEqual(index, collapsed_index)
        self.assertEqual(original, old_rect)
        self.assertLess(rubble.height, original.height)
        self.assertEqual(original.bottom, rubble.bottom)
        self.assertTrue(city._collapses)
        city.draw_emergency_effects(self.game.vsurf, 1.5)

    def test_crater_edge_can_force_building_collapse(self):
        city = self.game.city
        index = max(
            range(len(city.rects)),
            key=lambda item: city.rects[item].height,
        )
        building = city.rects[index]
        collapse_line = building.top + max(
            28,
            int(building.height * 0.30),
        )
        impact = (
            building.centerx,
            collapse_line - self.EXPLOSION_RADIUS - 5,
        )

        self.assertLess(impact[1], collapse_line)
        self.assertTrue(city.should_collapse_at(impact))

    def test_second_building_hit_forces_collapse(self):
        city = self.game.city
        index = max(
            range(len(city.rects)),
            key=lambda item: city.rects[item].height,
        )
        original = city.rects[index].copy()
        high_impact = (original.centerx, original.top + 8)

        self.assertEqual(1, city.register_building_hit(high_impact))
        self.assertFalse(city.should_collapse_at(high_impact))
        self.assertEqual(2, city.register_building_hit(high_impact))
        self.assertTrue(city.should_collapse_at(high_impact))

        collapse = city.collapse_building_at(
            high_impact,
            scene_time=1.0,
        )
        self.assertIsNotNone(collapse)
        self.assertEqual(index, collapse[0])

    def test_fire_and_smoke_fall_onto_collapsed_rubble(self):
        city = self.game.city
        index = max(
            range(len(city.rects)),
            key=lambda item: city.rects[item].height,
        )
        building = city.rects[index]
        impact = (building.centerx, building.centery)
        fire = {
            "x": impact[0],
            "y": impact[1],
            "building_index": index,
        }
        smoke = dict(fire)
        city._fires.append(fire)
        city._smoke_plumes.append(smoke)

        collapse = city.collapse_building_at(impact, scene_time=1.0)

        self.assertIsNotNone(collapse)
        rubble = collapse[2]
        self.assertEqual(rubble.top - 2, fire["y"])
        self.assertEqual(rubble.top - 2, smoke["y"])
        self.assertTrue(rubble.left < fire["x"] < rubble.right)

    def test_descending_banana_warns_parachutists(self):
        building = self.game.city.rects[len(self.game.city.rects) // 2]
        self.game.banana_active = True
        self.game.banana_pos = pygame.Vector2(
            building.centerx,
            building.top - 55,
        )
        self.game.banana_vel = pygame.Vector2(0, 75)
        self.game._preview_building_impact()
        self.assertTrue(self.game._parachute_warning_for_shot)
        self.assertTrue(self.game.city._parachutists)

    def test_players_start_on_different_roof_levels(self):
        for _ in range(20):
            self.game.new_city()
            roof_gap = abs(
                self.game.players[0].pos.y
                - self.game.players[1].pos.y
            )
            self.assertGreaterEqual(roof_gap, 36)

    def test_menu_and_aim_accept_keyboard(self):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        menu_result = asyncio.run(self.run_menu(self.game))
        self.assertEqual("start", menu_result)

        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        shot = asyncio.run(self.ask_angle_power(self.game, self.game.players[0]))
        self.assertEqual((45.0, 180.0), shot)

    def test_weather_time_keeps_moving_while_player_aims(self):
        start = self.game.scene_time
        old_clock = self.game.clock
        self.game.clock = type(
            "FastClock",
            (),
            {"tick": lambda _self, _fps: 25},
        )()
        event_batches = [
            [],
            [],
            [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)],
        ]
        try:
            with mock.patch("pygame.event.get", side_effect=event_batches):
                shot = asyncio.run(
                    self.ask_angle_power(self.game, self.game.players[0])
                )
        finally:
            self.game.clock = old_clock

        self.assertEqual((45.0, 180.0), shot)
        self.assertGreaterEqual(self.game.scene_time - start, 0.05)

    def test_player_can_move_once_then_gets_move_back_in_new_city(self):
        from movement import (
            animate_relocation,
            choose_ai_relocation,
            relocation_targets,
            select_relocation_target,
        )

        player = self.game.players[0]
        targets = relocation_targets(self.game, 0)
        self.assertTrue(targets)

        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
        self.assertEqual(
            "move",
            asyncio.run(self.ask_angle_power(self.game, player)),
        )

        pygame.event.post(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        )
        target = asyncio.run(select_relocation_target(self.game, 0))
        self.assertIn(target, targets)

        old_clock = self.game.clock
        self.game.clock = type(
            "FastClock",
            (),
            {"tick": lambda _self, _fps: 50},
        )()
        try:
            self.assertIsNone(
                asyncio.run(animate_relocation(self.game, 0, target))
            )
        finally:
            self.game.clock = old_clock

        self.assertEqual(target, player.building_index)
        self.assertFalse(player.move_available)
        self.assertEqual([], relocation_targets(self.game, 0))

        self.game.new_city()
        self.assertTrue(player.move_available)

        ai_targets = relocation_targets(self.game, 1)
        self.assertTrue(ai_targets)
        old_rng = self.game.rng
        self.game.rng = type(
            "AlwaysMove",
            (),
            {"random": lambda _self: 0.0},
        )()
        try:
            self.assertIn(
                choose_ai_relocation(self.game, 1, 0),
                ai_targets,
            )
        finally:
            self.game.rng = old_rng

    def test_one_touch_increments_score_once(self):
        from menu import _menu_rects

        x, y = _menu_rects()["score_plus"].center
        pygame.event.post(
            pygame.event.Event(
                pygame.FINGERUP,
                x=x / 640.0,
                y=y / 400.0,
                finger_id=1,
                touch_id=1,
                dx=0,
                dy=0,
                pressure=0,
            )
        )
        pygame.event.post(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=(x, y),
                button=1,
                touch=True,
            )
        )
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))

        self.assertEqual("start", asyncio.run(self.run_menu(self.game)))
        self.assertEqual(4, self.game.win_score)

    def test_one_touch_toggles_sound_once(self):
        from menu import _menu_rects

        self.game.sound.muted = False
        x, y = _menu_rects()["sound"].center
        pygame.event.post(
            pygame.event.Event(
                pygame.FINGERUP,
                x=x / 640.0,
                y=y / 400.0,
                finger_id=1,
                touch_id=1,
                dx=0,
                dy=0,
                pressure=0,
            )
        )
        pygame.event.post(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=(x, y),
                button=1,
                touch=True,
            )
        )
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))

        self.assertEqual("start", asyncio.run(self.run_menu(self.game)))
        self.assertTrue(self.game.sound.muted)

    def test_touch_slider_ignores_synthetic_mouse_duplicate(self):
        from action import _aim_rects

        calls = []
        self.game.sound = type(
            "RecordedSound",
            (),
            {
                "play": lambda _self, name: calls.append(name),
                "toggle": lambda _self: None,
            },
        )()
        x, y = _aim_rects()["angle"].center
        pygame.event.post(
            pygame.event.Event(
                pygame.FINGERDOWN,
                x=x / 640.0,
                y=y / 400.0,
                finger_id=1,
                touch_id=1,
                dx=0,
                dy=0,
                pressure=0,
            )
        )
        pygame.event.post(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                pos=(x, y),
                button=1,
                touch=True,
            )
        )
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))

        shot = asyncio.run(self.ask_angle_power(self.game, self.game.players[0]))
        self.assertEqual((45.0, 180.0), shot)
        self.assertEqual(["click", "click"], calls)

    def test_victory_keeps_synthetic_touch_mouse_support(self):
        self.game.players[0].score = self.game.win_score
        pygame.event.post(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                pos=(220, 270),
                button=1,
                touch=True,
            )
        )
        self.assertEqual("rematch", asyncio.run(self.game.show_victory(0)))

    def test_city_intro_replay_and_storm_thunder(self):
        from main import WINNING_REPLAY_DURATION

        self.assertGreaterEqual(WINNING_REPLAY_DURATION, 2.5)
        old_clock = self.game.clock
        self.game.clock = type(
            "FastClock",
            (),
            {"tick": lambda _self, _fps: 240},
        )()
        try:
            self.game.city_intro_pending = True
            self.assertIsNone(asyncio.run(self.game.show_city_intro()))
            self.assertFalse(self.game.city_intro_pending)

            self.game.shot_path = [
                pygame.Vector2(80, 140),
                pygame.Vector2(320, 90),
                pygame.Vector2(560, 210),
            ]
            self.assertIsNone(asyncio.run(self.game.play_winning_replay()))
        finally:
            self.game.clock = old_clock

        calls = []
        self.game.sound = type(
            "RecordedSound",
            (),
            {"play": lambda _self, name: calls.append(name)},
        )()
        self.game.city.set_atmosphere("storm", __import__("random").Random(55))
        self.game.scene_time = 8.15
        self.game._last_thunder_cycle = -1
        self.game.draw_scene()
        self.game.draw_scene()
        self.assertEqual(["thunder"], calls)

    def test_idle_gorillas_keep_their_feet_on_the_roof(self):
        from graphics import _gorilla_render_pose

        player = self.game.players[0]
        for scene_time in (0.0, 1.3, 3.7, 8.2):
            _, _, _, bob = _gorilla_render_pose(
                player,
                0,
                0,
                False,
                pygame.Vector2(),
                scene_time,
            )
            self.assertEqual(0, bob)
        self.assertFalse(hasattr(player, "crowned"))

    def test_projectile_resolves_and_effects_draw_at_edges(self):
        async def no_animation(*_args, **_kwargs):
            return None

        self.game.animate_explosion = no_animation
        self.game.fire_banana(self.game.players[0], 45, 180)

        async def resolve():
            for _ in range(900):
                result = await self.game.update_banana(1.0 / 60.0)
                if result is not None:
                    return result
            return None

        result = asyncio.run(resolve())
        self.assertIn(
            result,
            {"miss", "block", "collapse", "hit_p0", "hit_p1"},
        )

        for point in ((0, 0), (639, 399), (320, 200)):
            self.explode_in_city(self.game.city, point)
            self.draw_explosion_frame(self.game.vsurf, point, 0.5)

    def test_hit_gorilla_uses_sad_sprite(self):
        async def no_animation(*_args, **_kwargs):
            return None

        self.game.animate_explosion = no_animation
        self.game.current_player = 0
        self.game.other_player = 1
        self.game.banana_active = True
        self.game.banana_pos = pygame.Vector2(200, 100)
        self.game.banana_vel = pygame.Vector2(100, 0)

        hit = (0.1, 1, pygame.Vector2(self.game.players[1].pos.x, 100))
        with (
            mock.patch("main.first_segment_collision", return_value=None),
            mock.patch.object(self.game, "_first_player_hit", return_value=hit),
        ):
            result = asyncio.run(self.game.update_banana(1.0 / 60.0))

        self.assertEqual("hit_p1", result)
        self.assertEqual("sad", self.game.players[1].state)

    def test_menu_render_and_audio_bank(self):
        self.draw_menu(self.game, self.MODE_SOLO_AI, "hard", 9, (320, 200))
        self.assertTrue(self.game.sound.ensure_ready())
        self.assertEqual(
            {"click", "throw", "impact", "explosion", "thunder", "score", "victory"},
            set(self.game.sound.sounds),
        )

    def test_watch_and_two_hand_poses_replace_both_idle_arms(self):
        from details import gesture

        for i in (0, 1):
            idle = self.game.spr.get_gorilla(i, "idle")
            for kind in ("watch", "clap", "scared", "cling"):
                image = self.game.spr.get_gorilla(i, "gesture").copy()
                gesture(image, image.get_rect(), kind, 2, i)
                for x in (18, 51):
                    self.assertGreater(idle.get_at((x, 51)).a, 0)
                    self.assertEqual(0, image.get_at((x, 51)).a)
                self.assertEqual(idle.get_at((24, 62)), image.get_at((24, 62)))
        self.game.aim_started = 0
        self.game.scene_time = 9
        with mock.patch.object(self.game.spr, "get_gorilla", wraps=self.game.spr.get_gorilla) as get:
            self.game.draw_scene()
        get.assert_any_call(1, "gesture")

    def test_drag_across_sky_does_not_aim_or_throw(self):
        events = [
            pygame.event.Event(kind, x=x, y=y, finger_id=1)
            for kind, x, y in ((pygame.FINGERDOWN, 0.1, 0.5),
                               (pygame.FINGERMOTION, 0.5, 0.2),
                               (pygame.FINGERUP, 0.9, 0.3))
        ]
        events.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        with mock.patch("pygame.event.get", return_value=events):
            self.assertEqual((45, 180), asyncio.run(
                self.ask_angle_power(self.game, self.game.players[0])))
        self.assertFalse(self.game.banana_active)

    def test_daily_stays_identical_after_other_rounds(self):
        g = self.game
        g.game_mode = "daily"
        def layout():
            return (g.city.city_style_name, g.city.atmosphere_name, g.wind,
                    tuple(tuple(b) for b in g.city.rects),
                    tuple(tuple(p.pos) for p in g.players),
                    pygame.image.tobytes(g.city.mask, "RGBA"))
        with mock.patch("main.daily_key", return_value="2026-03-19"):
            g.reset_match()
            first = layout()
            g.city.generate(g.rng)
            g.reset_match()
            self.assertEqual(first, layout())
        self.assertTrue(g.match_over(0))
        self.assertFalse(g.match_over(1))

    def test_wind_changes_once_per_pair_and_respects_weather(self):
        from graphics import ATMOSPHERES
        g = self.game
        for name, theme in ATMOSPHERES.items():
            g.city.set_atmosphere(name, g.rng)
            g.wind = g.city.choose_wind(g.rng)
            for _ in range(14):
                initial = g.wind
                g._switch_turn()
                self.assertEqual(initial, g.wind)
                g._switch_turn()
                self.assertEqual(1, abs(g.wind - initial))
                if name == "storm":
                    self.assertIn(abs(g.wind), range(7, 11))
                else:
                    self.assertTrue(theme["wind"][0] <= g.wind <= theme["wind"][1])
        for mode in ("daily", "solo_target"):
            g.game_mode = mode
            initial = g.wind
            for _ in range(4):
                g._switch_turn()
                self.assertEqual(initial, g.wind)
                self.assertEqual(0, g.current_player)

    def test_championship_all_five_stages_even_after_majority(self):
        from menu import apply_menu_selection
        from rules import TOUR

        g = self.game
        apply_menu_selection(g, "tour", "hard", 1)
        visited = []
        async def hit(_dt):
            visited.append((g.city.city_style_name, g.ai_difficulty, g.ai_personality))
            g.banana_active = False
            return "hit_p1" if g.stage < 3 else "hit_p0"

        g.clock = SimpleNamespace(tick=lambda fps: 33)
        g.update_banana = hit
        g.show_city_intro = mock.AsyncMock(return_value=None)
        g.celebrate_point = mock.AsyncMock(return_value=None)
        g.play_winning_replay = mock.AsyncMock(return_value=None)
        g.show_victory = mock.AsyncMock(return_value="menu")
        g.wait_for_ai_shot = mock.AsyncMock(return_value=(40, 100))
        with mock.patch("main.ask_angle_power", return_value=(40, 100)), \
                mock.patch("main.choose_ai_relocation", return_value=None):
            self.assertEqual("menu", asyncio.run(g.run_match()))
        self.assertEqual([row[:3] for row in TOUR], visited)
        self.assertEqual([3, 2], [p.score for p in g.players])
        g.show_victory.assert_awaited_once_with(0)
        g._draw_results(0)

    def test_special_is_spent_only_on_throw_and_once_per_match(self):
        g = self.game
        p = g.players[0]
        for key in (pygame.K_v, pygame.K_RETURN):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        values = asyncio.run(self.ask_angle_power(g, p))
        self.assertEqual("explosive", p.ammo)
        self.assertTrue(p.special_available)
        g.fire_banana(p, *values)
        self.assertEqual("explosive", g.projectile)
        self.assertFalse(p.special_available)
        g.new_city()
        self.assertTrue(g.players[1].special_available)
        p.ammo = "rebond"
        g.fire_banana(p, *values)
        self.assertEqual("classique", g.projectile)
        self.assertEqual(2, p.stats.shots)
        g.reset_match()
        self.assertTrue(p.special_available)
        self.assertEqual(0, p.stats.shots)

    def test_bounce_once_then_damage(self):
        g = self.game
        g.animate_explosion = mock.AsyncMock(return_value=None)
        g.players[0].ammo = "rebond"
        g.fire_banana(g.players[0], 45, 180)
        roof = g.city.rects[len(g.city.rects) // 2]
        g.city.mask.fill((0, 0, 0, 0))
        pygame.draw.rect(g.city.mask, "white", roof)
        g.banana_pos.update(roof.centerx, roof.top - 1)
        g.banana_vel.update(0, 150)
        self.assertIsNone(asyncio.run(g.update_banana(0.02)))
        self.assertTrue(g.banana_active)
        self.assertLess(g.banana_vel.y, 0)
        self.assertFalse(g.city._building_hits)
        g.banana_pos.update(roof.centerx, roof.top - 1)
        g.banana_vel.update(0, 150)
        self.assertIn(asyncio.run(g.update_banana(0.02)), ("block", "collapse"))
        self.assertFalse(g.banana_active)
        self.assertEqual(1, sum(g.city._building_hits.values()))

    def test_explosive_collapses_roof_with_player_without_awarding_point(self):
        g = self.game
        g.animate_explosion = mock.AsyncMock(return_value=None)
        p, target = g.players
        p.ammo = "explosive"
        g.fire_banana(p, 40, 160)
        roof = g.city.rects[target.building_index]
        g.banana_pos.update(roof.centerx, roof.top - 1)
        g.banana_vel.update(0, 150)
        with mock.patch.object(g, "_first_player_hit", return_value=None):
            self.assertEqual("collapse", asyncio.run(g.update_banana(0.02)))
        self.assertEqual((1, 0, 0), (p.stats.demolitions, p.stats.hits, p.score))
        fall = g.city._collapses[-1]
        self.assertEqual(roof.top, g.city.falling_roof(fall, g.scene_time)[1])
        self.assertEqual(target.pos.y, g.city.falling_roof(fall, g.scene_time + 2)[1])
        for t in (0.1, 0.5, 0.8, 1.1, 1.6):
            g.scene_time = t
            g.draw_scene()
        self.assertFalse(g.city.should_collapse_at(target.pos))

    def test_stats_count_direct_hits_and_longest_shot(self):
        from rules import ShotStats
        stats = ShotStats()
        stats.shots = 5
        stats.record_hit(310, 52, 200)
        stats.record_hit(270, 42, 155)
        self.assertEqual(40, stats.accuracy)
        self.assertEqual((310, 52, 200), stats.best)
        self.assertEqual(270, stats.last_hit)


if __name__ == "__main__":
    unittest.main()
