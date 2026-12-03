"""Unit tests for Task 3 — Tank, Projectile physics, Weapons, and GameState."""

import math
import unittest

import config as C
from core.canvas import Canvas
from game.input import InputState
from game.state import GameState
from world.physics import Projectile, advance_projectile, hits_terrain, predict_trajectory, step_projectile
from world.tank import Tank
from world.terrain import Terrain
from world.weapons import fire, next_weapon


class TankTest(unittest.TestCase):
    def test_muzzle_rotation_angles(self):
        t = Tank(x=100, angle=90.0)
        t.y = 200
        mx, my = t.muzzle()
        px, py = t.turret_pivot()
        self.assertAlmostEqual(mx, px, places=5)
        self.assertAlmostEqual(my, py - C.TANK_BARREL_LEN, places=5)

        t.angle = 0.0
        mx0, my0 = t.muzzle()
        self.assertAlmostEqual(mx0, px + C.TANK_BARREL_LEN, places=5)
        self.assertAlmostEqual(my0, py, places=5)

    def test_damage_clamps_at_zero(self):
        t = Tank(x=100, hp=30)
        t.take_damage(50)
        self.assertEqual(t.hp, 0)
        self.assertFalse(t.alive)

    def test_tank_tilts_on_sloped_terrain(self):
        terrain = Terrain(C.WIDTH, C.HEIGHT, seed=7)
        # Slope downward to the right around x=200
        for dx in range(-10, 11):
            terrain.set_flat(200 + dx, 200 + dx, 250 + dx)
        t = Tank(x=200)
        t.sync_to_terrain(terrain)
        self.assertGreater(t.tilt, 20.0)
        # Tilted turret pivot shifts right when sloping downward right
        px, py = t.turret_pivot()
        self.assertGreater(px, t.x)
        self.assertGreater(py, t.y - C.TANK_TURRET_Y_OFFSET)


class PhysicsTest(unittest.TestCase):
    def test_step_projectile_applies_gravity_and_wind(self):
        p = Projectile(x=10.0, y=10.0, vx=2.0, vy=-1.0)
        step_projectile(p, wind=5, dt=1.0)
        self.assertAlmostEqual(p.vx, 2.0 + 5 * C.WIND_ACC)
        self.assertAlmostEqual(p.vy, -1.0 + C.GRAVITY)
        self.assertAlmostEqual(p.x, 10.0 + p.vx)
        self.assertAlmostEqual(p.y, 10.0 + p.vy)

    def test_substep_prevents_tunneling(self):
        terrain = Terrain(C.WIDTH, C.HEIGHT, seed=7)
        surface_y = terrain.height_at(300)
        # Fast downward projectile aimed straight through the ground
        p = Projectile(x=300.0, y=float(surface_y - 3), vx=0.0, vy=30.0, owner=0)
        hit = advance_projectile(p, terrain, [], wind=0)
        self.assertIsNotNone(hit)
        self.assertNotEqual(hit, "oob")
        self.assertFalse(p.alive)
        self.assertLessEqual(hit[1], surface_y + 2)

    def test_hits_terrain_ignores_above_top(self):
        terrain = Terrain(C.WIDTH, C.HEIGHT, seed=7)
        p = Projectile(x=100.0, y=-20.0, vx=1.0, vy=-1.0)
        self.assertFalse(hits_terrain(p, terrain))

    def test_predict_trajectory_length(self):
        t = Tank(x=100, angle=45.0, power=60)
        t.y = 250
        pts = predict_trajectory(t, wind=0, steps=20)
        self.assertEqual(len(pts), 21)


class WeaponsAndGameStateTest(unittest.TestCase):
    def setUp(self):
        self.terrain = Terrain(C.WIDTH, C.HEIGHT, seed=7)
        self.state = GameState(self.terrain, seed=7, initial_phase="menu")

    def test_menu_to_aim_transition(self):
        self.assertEqual(self.state.phase, "menu")
        self.state.update(InputState(confirm=True))
        self.assertEqual(self.state.phase, "aim")

    def test_aim_adjust_and_weapon_switch(self):
        self.state.enter_phase("aim")
        t = self.state.active_tank
        old_angle = t.angle
        old_power = t.power
        self.state.update(InputState(aim_delta=2.0, power_delta=5, switch_weapon=True))
        self.assertGreater(t.angle, old_angle)
        self.assertEqual(t.power, old_power + 5)
        self.assertEqual(t.weapon, "laser")
        self.assertEqual(next_weapon(t.weapon), "rocket")
        self.assertEqual(next_weapon("rocket"), "shell")

    def test_flexible_360_aiming_and_movement_fuel(self):
        self.state.enter_phase("aim")
        t = self.state.active_tank
        t.angle = 5.0
        t.adjust_angle(-15.0)
        self.assertAlmostEqual(t.angle, 350.0)
        t.adjust_angle(20.0)
        self.assertAlmostEqual(t.angle, 10.0)

        start_x = t.x
        start_fuel = t.fuel
        self.state.update(InputState(move_delta=1.0))
        self.assertGreater(t.x, start_x)
        self.assertLess(t.fuel, start_fuel)
        self.assertEqual(self.state.wind, 0)

    def test_bezier_rocket_fires_and_explodes(self):
        self.state.enter_phase("aim")
        t = self.state.active_tank
        t.weapon = "rocket"
        t.power = 55
        self.state.update(InputState(fire=True))
        self.assertEqual(self.state.phase, "flying")
        self.assertIsNotNone(self.state.projectile)
        self.assertEqual(self.state.projectile.kind, "rocket")
        self.assertGreater(len(self.state.projectile.bezier_path), 10)

        for _ in range(300):
            self.state.update(InputState())
            if self.state.phase != "flying":
                break
        self.assertIn(self.state.phase, ("boom", "aim", "over"))

    def test_laser_cut_collapses_floating_terrain_via_flood_fill(self):
        # Build a steep column/mesa in the center and slice horizontally across its middle
        self.terrain.set_flat(0, C.WIDTH - 1, 280)
        self.terrain.set_flat(280, 340, 180)
        # Slice straight across y=230 from x=260 to x=360
        dropped = self.terrain.cut_laser_and_collapse(260, 230, 360, 230, radius=5)
        self.assertGreater(dropped, 0)
        # After collapse, the top of the mesa should have fallen downward (surface y increased > 180)
        self.assertGreater(self.terrain.height_at(310), 185)

    def test_shell_fire_to_flying_to_boom_and_turn_swap(self):
        self.state.enter_phase("aim")
        self.state.active_tank.power = 40
        self.state.update(InputState(fire=True))
        self.assertEqual(self.state.phase, "flying")
        self.assertIsNotNone(self.state.projectile)

        # Advance until projectile lands or goes OOB
        for _ in range(600):
            self.state.update(InputState())
            if self.state.phase != "flying":
                break

        self.assertIn(self.state.phase, ("boom", "aim", "over"))

        if self.state.phase == "boom":
            for _ in range(C.EXPLOSION_FRAMES + 2):
                self.state.update(InputState())
                if self.state.phase != "boom":
                    break

        self.assertEqual(self.state.phase, "aim")
        self.assertEqual(self.state.turn, 1)
        self.assertEqual(self.state.active_tank.power, C.DEFAULT_POWER)

    def test_laser_hits_enemy_and_transitions_to_over(self):
        self.state.enter_phase("aim")
        p1, p2 = self.state.tanks[0], self.state.tanks[1]
        p2.hp = C.LASER_DAMAGE
        # Aim directly from p1's turret toward p2's center
        px, py = p1.turret_pivot()
        dx = p2.x - px
        dy = (p2.y - 6) - py
        p1.angle = math.degrees(math.atan2(-dy, dx))
        p1.weapon = "laser"

        # Flatten terrain between p1 and p2 so laser has clear line of sight
        low_y = max(p1.y, p2.y) + 20
        self.terrain.set_flat(min(p1.x, p2.x), max(p1.x, p2.x), low_y)
        self.state._sync_tanks()
        # Recompute aim angle after flattening
        px, py = p1.turret_pivot()
        p1.angle = math.degrees(math.atan2(-((p2.y - 6) - py), p2.x - px))

        res = fire("laser", p1, self.state)
        self.assertIsNone(res)
        self.assertEqual(self.state.phase, "boom")
        self.assertEqual(p2.hp, 0)

        for _ in range(C.LASER_FRAMES + 1):
            self.state.update(InputState())
        self.assertEqual(self.state.phase, "over")
        self.assertEqual(self.state.winner, 0)

    def test_restart_resets_match_without_closing(self):
        self.state.enter_phase("aim")
        self.state.tanks[0].hp = 15
        self.state.turn = 1
        old_heights = list(self.terrain.heights)
        old_seed = self.terrain.seed
        self.state.update(InputState(restart=True))
        self.assertEqual(self.state.phase, "aim")
        self.assertEqual(self.state.turn, 0)
        self.assertEqual(self.state.tanks[0].hp, C.TANK_START_HP)
        self.assertNotEqual(self.terrain.seed, old_seed)
        self.assertNotEqual(self.terrain.heights, old_heights)

    def test_draw_renders_on_canvas(self):
        cv = Canvas(C.WIDTH, C.HEIGHT)
        self.state.enter_phase("aim")
        self.state.draw(cv)
        self.assertTrue(any(b != 0 for b in cv.buf))


if __name__ == "__main__":
    unittest.main()
