import tkinter as tk
import random
import math
import sys
import time
import base64
import struct
import zlib
import os
import subprocess
from datetime import datetime
from collections import deque
from pathlib import Path

# ============================================================
# Floating-window top-down shooter prototype
# ============================================================
# Controls:
#   W / A / S / D or Arrow Keys = move
#   Double-tap same movement key = dash
#   Mouse = aim
#   Hold Left Mouse = continuous fire
#   Ctrl + , = force quit
#
# Map system:
#   - Entrance is always at the bottom
#   - Exit is always at the top
#   - The main area is one long street/path with a few full 90-degree turns
#   - Buildings line both sides of the generated path
# ============================================================

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080

BASE_MAIN_SIZE = 850
BASE_PLAYER_RADIUS = 32
BASE_ENEMY_RADIUS = 32
BASE_RING_THICKNESS = 5

BASE_MOVE_SPEED = 350.0

DOUBLE_TAP_WINDOW = 0.28
DASH_DURATION = 0.10
DASH_COOLDOWN = 1.50
DASH_SPEED_MULTIPLIER = 3.8
DASH_TRAIL_INTERVAL = 0.055
DASH_TRAIL_DURATION = 0.34

UPDATE_MS = 16
WORLD_HALF_SIZE = 3000
NUM_ENEMIES = 3
LINKED_STAGE_COUNT = 4

MAIN_BG = "#000000"
MAP_FLOOR_COLOR = "#8f8f8f"
POST_CHECKPOINT_FLOOR_COLOR = "#737373"
BUILDING_BASE_COLOR = "#111111"
BUILDING_MID_COLOR = "#1b1b1b"
BUILDING_ROOF_COLOR = "#292929"
BUILDING_OUTLINE_COLOR = "#080808"
FENCE_COLOR = "#8a8a8a"
BLOCKED_PATH_COLOR = "#777777"

TRANSPARENT_KEY = "#ff00ff"

PLAYER_OUTER = "#001cff"
PLAYER_INNER = "#11178f"

ENEMY_OUTER = "#00d83a"
ENEMY_INNER = "#087a2c"

# Shared Brawler / Ranger names and palette for Levels 1, 3 and 4.
# Keep internal "close"/"ranged" identifiers so enemy mechanics still work.
BRAWLER_RANGER_LEVELS = (1, 3, 4)
LEVEL1_ENEMY_NAMES = {"close": "Brawler", "ranged": "Ranger"}
LEVEL1_BRAWLER_HIGHLIGHT = "#79B984"
LEVEL1_BRAWLER_ATTACK = "#50C878"
LEVEL1_RANGER_BODY = "#FBCEB1"
LEVEL1_RANGER_OUTLINE = "#B98769"
LEVEL1_RANGER_HIGHLIGHT = "#D99058"
LEVEL1_RANGER_ATTACK = "#FE5A1D"

GUN_COLOR = "#3f3f3f"
LASER_COLOR = "#ff2020"
BULLET_TRACER_COLOR = "#ffe537"

START_OUTLINE_COLOR = "#ff2020"
END_OUTLINE_COLOR = "#18d85f"

BURST_INTERVAL_MIN = 0.55
BURST_INTERVAL_MAX = 1.10
BURST_DURATION = 0.18
BURST_SPEED = 500.0
BURST_ANGLE_OFFSET_DEG = 12.0

ENEMY_SEPARATION_GAP = 3.0
BULLET_TRACER_DURATION = 0.10
SHOT_COOLDOWN = 0.30
RELOAD_TIME = 1.5
# Brief visual feedback is separate from damage immunity and the manual
# invincibility toggle (key 3).
ENEMY_BODY_HIT_FLASH_TIME = 0.20
PLAYER_HIT_FLASH_TIME = 0.22
PLAYER_POST_HIT_IMMUNITY = 1.00

KNOCKBACK_SPEED = 690.0
KNOCKBACK_DURATION = 0.16
HIT_PARTICLE_COUNT = 7
# Reduce only Level 2 enemy visual debris; other levels keep their original density.
LEVEL2_ENEMY_PARTICLE_DENSITY = 0.5
# Precreate a few hidden Slasher Canvas shapes per frame while enemies are idle
# so the first '=' (parallel) attack does not allocate 30+ visuals all at once.
SLASHER_PARALLEL_HALF_LENGTH = 800.0  # 1600 units across each "=" slash
SLASHER_VISUAL_PREWARM_PER_FRAME = 8
SLASHER_VISUAL_PREWARM_SLOTS = (
    tuple((("warning", i), "polygon", "#f97d3f", "gray50") for i in range(7))
    + tuple((("mover", i, 1 if i % 2 == 0 else -1), "oval", "#ed2525", "") for i in range(7))
    + ((("mover", 0, -1), "oval", "#ed2525", ""),
       (("mover", 1, 1), "oval", "#ed2525", ""))
    + tuple(slot for i in range(7) for slot in (
        (("firetrail", i), "line", "#e5440d", ""),
        (("fire", i), "oval", "#ff810b", ""),
        (("firecore", i), "oval", "#ffcc43", "")))
)
HIT_PARTICLE_DURATION = 0.42
HIT_PARTICLE_SPEED_MIN = 1.5
HIT_PARTICLE_SPEED_MAX = 4.5
WALL_PARTICLE_COUNT = 8
WALL_PARTICLE_DURATION = 0.38
WALL_PARTICLE_SPEED_MIN = 1.8
WALL_PARTICLE_SPEED_MAX = 5.2
WALL_PARTICLE_SPREAD_DEG = 50.0

STAGES_PER_CHECKPOINT = 3
LEVEL2_STAGES_PER_LOOP = 4
NORMAL_STAGE_ENEMIES = 3
ARENA_STAGE_ENEMIES = 5
ENEMY_DEATH_DURATION = 0.28
ENEMY_DEATH_SPEED = 210.0
ENEMY_DETECTION_DISTANCE = 600.0
LEVEL3_NON_TEMPLATE_VIEW_RADIUS = 3000.0
CHECKPOINT_EXPLOSION_DURATION = 1.05
# Slab placements used by Level 1's checkpoint rubble. Reuse exactly
# these proportions, angles and shading for the fixed Level 3 blockages.
# Tutorial opponents start with the same six HP as Level 1's tutorial enemy.
# Keep the value tunable and scale it through the existing difficulty system.
LEVEL3_TUTORIAL_BASE_HP = 6
# Within this world-space distance tutorial enemies hold position instead of
# dashing into the player. Also stop all pursuit when the player has one HP.
TUTORIAL_APPROACH_STOP_DISTANCE = 185.0
LEVEL3_ROAD_COMBAT_SECTIONS = 10
LEVEL3_ROAD_TOTAL_SECTIONS = LEVEL3_ROAD_COMBAT_SECTIONS + 1  # Final empty road
LEVEL4_ARENAS_PER_LOOP = 4
# Extend the new area's retained entrance farther SOUTH (behind its blue
# start marker), so the return stripe stays on walkable floor after the
# previous loop's floor and assets have been unloaded.
LEVEL4_REAR_PATH_EXTENSION = 970.0  # Was 320; extend back another 650.
LEVEL4_STRIPE_REAR_SHIFT = 435.0     # Was 285; move stripe back another 150.
SENTRY_GUARD_RADIUS = 600.0  # Ally within this range makes the Sentry invulnerable.
SENTRY_DETECTION_RANGE = 850.0  # Sentry-only awareness, without affecting other enemies.
SENTRY_SWEEP_RANGE = 850.0  # Full beam and warning-cone reach.
LEVEL4_ARENA_SIZE = 1200.0
SENTRY_CANNON_WIDTH = 140.0  # Full world-unit width at the flared muzzle.
SENTRY_GUARD_PARTICLE_INTERVAL = 0.5
LEVEL4_TOTAL_LOOPS = 4  # Four combat loops; the fifth progress marker is the ending
# Level 5: a raised, cut-corner platform over a square black void.
LEVEL5_ARENA_SIZE = 2100.0
LEVEL5_CORNER_CUT = 300.0
LEVEL5_HOLE_SIZE = 2800.0
LEVEL5_HOLE_CORNER_CUT = 200.0
LEVEL5_PATH_WIDTH = 330.0
# The bridge must span precisely from the arena's south edge to the hole's
# south wall/entrance-road join. The 2100-unit arena leaves a 350-unit gap
# inside the 2800-unit hole; keeping the old 400-unit length placed the road
# 50 units beyond its surrounding wall bands, causing the visible mismatch.
LEVEL5_MESH_LENGTH = (LEVEL5_HOLE_SIZE - LEVEL5_ARENA_SIZE) / 2.0
LEVEL5_ENTRANCE_SHORTEN = 1500.0  # Shorten the Level 5 approach by another 1000 units (2800 -> 1800).
LEVEL5_MESH_RETRACT = 1000.0
LEVEL5_EXIT_BRIDGE_LOWER_DURATION = 1.6  # Lower the northern bridge when the boss dies.
LEVEL5_EXIT_BRIDGE_RETRACT = 1000.0
LEVEL5_EXIT_ROAD_LENGTH = 1800.0
LEVEL5_EXIT_GRADIENT_LENGTH = 750.0
DEATH_FADE_OUT_DURATION = 1.2
DEATH_BLACK_HOLD_DURATION = 2.0
DEATH_FADE_IN_DURATION = 1.0
# Complete blackout: 1.2s; fade back starts after 3.2s.
DEATH_BLACK_END = DEATH_FADE_OUT_DURATION + DEATH_BLACK_HOLD_DURATION
DEATH_SEQUENCE_END = DEATH_BLACK_END + DEATH_FADE_IN_DURATION
RESPAWN_ENEMY_TARGET_GRACE = 1.5  # After death fade-in, enemies ignore the player until the timer ends or a shot is fired.
# Brawlers and Rangers cannot be displaced while preparing an attack.
CHARGING_ATTACKS = {"close": frozenset(("dash_windup", "slash")),
                    "ranged": frozenset(("ranged",))}

LEVEL5_FINISH_VIEW_WIDTH = 1200.0
LEVEL5_FINISH_VIEW_HEIGHT = 1600.0
LEVEL5_FINISH_ZOOM_DURATION = 1.6  # Zoom only after the fade reaches full black.
LEVEL5_FINISH_FADE_TO_BLACK_DURATION = 0.85
LEVEL5_CUTSCENE_FADE_IN_DURATION = 0.9
LEVEL5_EXIT_CAMERA_PAN_DURATION = 1.6  # Blend midpoint camera into player-follow after victory.
LEVEL5_ENTRY_TRANSITION_DURATION = 1.6  # Ease the player, bridge and camera together.
LEVEL5_CAMERA_WORLD_SIZE = 2500.0
LEVEL5_BULLET_RANGE = 2500.0  # Shots pass over the hole, but hit its perimeter walls.
LEVEL5_ENEMY_VIEW_RADIUS = 2500.0  # Awareness of Level 5 enemies (world units).
# Level 5 walls fade toward the surrounding #222222 background. Keep the
# other levels' original Level 2 palette unchanged.
LEVEL5_WALL_BAND_COLORS = ("#858585", "#737373", "#626262", "#515151", "#414141", "#303030", "#222222")
LEVEL5_DEPTH_BAND_COLORS = ("#777777", "#6d6d6d", "#616161", "#545454", "#414141", "#303030", "#222222")
LEVEL5_START_ROOM_SIZE = 800.0  # Old prototype constant; Level 5 now uses a long entrance.
# The Level 4 ending road used to be 2,000 units (1,000 city + 1,000 walls).
# Extend its SOUTH / rear city segment by 1,000 without shifting the wall
# transition or orange exit at the far end.
LEVEL4_END_CITY_LENGTH = 2000.0
LEVEL4_END_WALLED_LENGTH = 1000.0
LEVEL4_END_ROAD_LENGTH = LEVEL4_END_CITY_LENGTH + LEVEL4_END_WALLED_LENGTH
# The normal-mode final loop gate is also the ending area's shared blue start.
# Moving that gate region preserves the instant, shared-checkpoint transition.
LEVEL4_END_START_BACK_SHIFT = 500.0
# Separate palette for Level 2's slightly deeper floor and lighter crosshatch.
# Used by Level 2 itself, Level 4's walled exit, and Level 5's starter room.
LEVEL2_FLOOR_COLOR = "#808080"
LEVEL2_FLOOR_GRID_COLOR = "#454545"
LEVEL2_START_GRID_COLOR = "#666666"
LEVEL2_WALL_BAND_COLORS = ("#858585", "#757575", "#646464", "#535353", "#404040", "#292929", "#101010")
LEVEL3_ROAD_SECTION_LENGTH = 1800.0
LEVEL3_ROAD_SECTION_WIDTH = 1200.0
LEVEL3_ROAD_ENEMIES_PER_SECTION = 7
LEVEL3_MAX_CLOSE_ATTACKERS = 3
# Level 3 ranged attackers have no numeric concurrency limit.
# Both ranged types are still suspended during every camera transition.

LEVEL1_RUBBLE_SLAB_SPECS = (
    (-0.28, -0.12, 0.52, 0.78, -16),
    ( 0.22, -0.14, 0.48, 0.82,  13),
    (-0.08,  0.08, 0.58, 0.70,  28),
    ( 0.03, -0.28, 0.46, 0.62,  -3),
    (-0.31,  0.20, 0.42, 0.56,  18),
    ( 0.20,  0.24, 0.50, 0.55,  -9),
)
BULLET_MAX_WORLD_DISTANCE = 500.0
GUN_RECOIL_DURATION = 0.12
BULLET_VISUAL_SPEED = 2600.0
BULLET_VISUAL_MIN_TIME = 0.05
BULLET_VISUAL_MAX_TIME = 0.28
BULLET_VISUAL_LENGTH = 26.0
BULLET_VISUAL_WIDTH = 11.0
BULLET_TRAIL_SPAWN_INTERVAL = 0.018
BULLET_TRAIL_DURATION = 0.18
BULLET_TRAIL_COLOR_START = "#ff8c00"
BULLET_TRAIL_COLOR_END = "#ffe766"
BULLET_VISUAL_COLOR = "#2b2b2b"
COLOR_BULLET_RED = "#ff4040"
COLOR_BULLET_BLUE = "#0088ff"
COLORBLIND_BULLET_RED = "#FF7800"
COLORBLIND_BULLET_BLUE = "#8C00FF"
COLOR_SWAP_GREY = "#6d6d6d"



def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def hex_to_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02x%02x%02x" % tuple(int(clamp(v, 0, 255)) for v in rgb)


def regular_polygon_points(cx, cy, radius, sides, rotation=0.0):
    points = []
    for index in range(sides):
        angle = rotation + 2 * math.pi * index / sides
        points.extend((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def four_point_star_points(cx, cy, outer_radius, inner_radius, rotation=0.0):
    points = []
    for index in range(8):
        radius = outer_radius if index % 2 == 0 else inner_radius
        angle = rotation + math.pi * index / 4
        points.extend((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def blend_color(color_a, color_b, amount):
    amount = clamp(amount, 0.0, 1.0)
    a = hex_to_rgb(color_a)
    b = hex_to_rgb(color_b)
    return rgb_to_hex(tuple(round(a[i] + (b[i] - a[i]) * amount) for i in range(3)))


def make_radial_darkness_image(master, size, clear_radius, end_radius=None, max_alpha=248):
    """
    Create a smooth circular black alpha mask without Pillow.

    Pixels near the centered player are transparent. Alpha increases
    smoothly with distance until the far corners are almost completely black.

    The PNG is generated with Python's standard library and loaded into
    Tkinter's PhotoImage, which supports PNG alpha on modern Tk versions.
    """
    if isinstance(size, tuple):
        width, height = map(int, size)
    else:
        width = height = int(size)
    center_x, center_y = (width-1)/2.0, (height-1)/2.0

    if end_radius is None:
        end_radius = math.hypot(center_x, center_y)

    end_radius = max(
        clear_radius + 1.0,
        end_radius
    )

    fade_range = max(
        1.0,
        end_radius - clear_radius
    )

    rows = []

    for y in range(height):
        raw = bytearray([0])

        dy = y - center_y

        for x in range(width):
            dx = x - center_x
            distance = math.hypot(dx, dy)

            t = clamp(
                (distance - clear_radius) / fade_range,
                0.0,
                1.0
            )

            # Smoothstep keeps the transition soft, then the density curve
            # darkens the fog more strongly without shrinking the clear circle.
            t = t * t * (3.0 - 2.0 * t)
            t = t ** 0.72

            alpha = int(round(max_alpha * t))

            raw.extend((0, 0, 0, alpha))

        rows.append(bytes(raw))

    raw_image = b"".join(rows)

    def png_chunk(chunk_type, data):
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(
                ">I",
                zlib.crc32(chunk_type + data) & 0xFFFFFFFF
            )
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(
            b"IHDR",
            struct.pack(
                ">IIBBBBB",
                width,
                height,
                8,
                6,
                0,
                0,
                0
            )
        )
        + png_chunk(
            b"IDAT",
            zlib.compress(raw_image, 6)
        )
        + png_chunk(b"IEND", b"")
    )

    encoded = base64.b64encode(png)

    return tk.PhotoImage(
        master=master,
        data=encoded,
        format="png"
    )


def normalize_rect(x1, y1, x2, y2):
    return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


def rect_center(rect):
    return ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)


def turn_left(direction):
    dx, dy = direction
    return (dy, -dx)


def turn_right(direction):
    dx, dy = direction
    return (-dy, dx)


def corridor_from_anchor(anchor_x, anchor_y, direction, length, width):
    dx, dy = direction
    half_w = width / 2

    if dx == 1:
        rect = normalize_rect(anchor_x, anchor_y - half_w, anchor_x + length, anchor_y + half_w)
        end_point = (anchor_x + length, anchor_y)
    elif dx == -1:
        rect = normalize_rect(anchor_x - length, anchor_y - half_w, anchor_x, anchor_y + half_w)
        end_point = (anchor_x - length, anchor_y)
    elif dy == 1:
        rect = normalize_rect(anchor_x - half_w, anchor_y, anchor_x + half_w, anchor_y + length)
        end_point = (anchor_x, anchor_y + length)
    else:
        rect = normalize_rect(anchor_x - half_w, anchor_y - length, anchor_x + half_w, anchor_y)
        end_point = (anchor_x, anchor_y - length)

    return rect, end_point


def room_attached_to_anchor(anchor_x, anchor_y, direction, width, height):
    dx, dy = direction
    half_w = width / 2
    half_h = height / 2

    if dx == 1:
        return normalize_rect(anchor_x, anchor_y - half_h, anchor_x + width, anchor_y + half_h)
    if dx == -1:
        return normalize_rect(anchor_x - width, anchor_y - half_h, anchor_x, anchor_y + half_h)
    if dy == 1:
        return normalize_rect(anchor_x - half_w, anchor_y, anchor_x + half_w, anchor_y + height)
    return normalize_rect(anchor_x - half_w, anchor_y - height, anchor_x + half_w, anchor_y)


def side_center(rect, direction):
    dx, dy = direction
    if dx == 1:
        return (rect[2], (rect[1] + rect[3]) / 2)
    if dx == -1:
        return (rect[0], (rect[1] + rect[3]) / 2)
    if dy == 1:
        return ((rect[0] + rect[2]) / 2, rect[3])
    return ((rect[0] + rect[2]) / 2, rect[1])


def rects_overlap(a, b, padding=0.0):
    return not (
        a[2] + padding <= b[0]
        or b[2] + padding <= a[0]
        or a[3] + padding <= b[1]
        or b[3] + padding <= a[1]
    )


def expand_rect(rect, amount):
    return (
        rect[0] - amount,
        rect[1] - amount,
        rect[2] + amount,
        rect[3] + amount
    )


ENDING_TEST_FIRST_LOOP = False  # Final area appears after the third five-stage loop.
RANGED_ATTACK_MAX_RANGE = 1250.0
RANGED_APPROACH_SPEED = 230.0
DASH_ATTACK_MAX_RANGE = 500.0
ENDING_COMPLETION_ENABLED = False  # Test mode: show the red finish zone without finishing.

class Game:
    def __init__(self):
        self.running = True

        # Real frame timing keeps enemy movement smooth even if a frame takes
        # slightly longer because of map/building rendering.
        self.last_frame_time = time.perf_counter()
        self.frame_dt = UPDATE_MS / 1000.0

        self.root = tk.Tk()
        self.root.withdraw()

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        raw_scale = min(self.screen_w / REFERENCE_WIDTH, self.screen_h / REFERENCE_HEIGHT)
        self.ui_scale = clamp(raw_scale, 0.55, 2.50)

        self.main_size = max(300, int(round(BASE_MAIN_SIZE * self.ui_scale)))
        self.player_radius = max(18, int(round(BASE_PLAYER_RADIUS * self.ui_scale)))
        self.enemy_radius = max(18, int(round(BASE_ENEMY_RADIUS * self.ui_scale)))
        self.ring_thickness = max(3, int(round(BASE_RING_THICKNESS * self.ui_scale)))

        self.move_speed = BASE_MOVE_SPEED
        self.world_to_pixel = self.ui_scale
        self.player_world_radius = BASE_PLAYER_RADIUS
        self.enemy_world_radius = BASE_ENEMY_RADIUS

        self.keys_down = set()

        # Automatic difficulty: full-health enemy defeats (+1), death (-1),
        # clean combat loop (+3), and three consecutive quick respawn deaths (-3).
        self.difficulty = 0
        # Full campaign timing/logging is separate from Level Select.
        self.full_playthrough = False
        self.run_start_time = None
        self.run_final_seconds = None
        self.run_log_path = None
        self.full_health_streak = 0.0
        self.full_health_kill_units = 0
        # Legacy fields are retained for compatibility with level loading;
        # they no longer award difficulty by themselves.
        self.difficulty_awarded_stages = set()
        self.level3_defeat_units = 0
        self.level3_counted_swarm_groups = set()
        self.level3_loop_round = 1
        self.level4_sentry_kill_progress = 0
        self.level4_loop_round = 1
        self.player_invincible = False
        # The former in-game difficulty display and number-key cheats live in
        # a separate panel, opened with the period (.) key after starting play.
        self.cheat_window = None
        self.cheat_difficulty_var = None
        self.cheat_immunity_var = None
        self.cheat_fps_var = None
        self.cheat_time_var = None
        self.cheat_time_label = None
        # Count actual game-loop frames in one-second wall-clock intervals.
        self.cheat_fps_sample_start = time.perf_counter()
        self.cheat_fps_frames = 0
        self.cheat_fps_display = 0.0
        self.cheat_fps_min_10s = 0.0
        self.cheat_fps_max_10s = 0.0
        self.cheat_fps_history = deque()  # (sample end timestamp, FPS) in last 10 s
        self.cheat_time_display = "00:00"
        self.cheat_panel_width = max(295, int(round(325 * self.ui_scale)))
        self.cheat_panel_height = max(310, int(round(330 * self.ui_scale)))
        self.cheat_panel_gap = max(8, int(round(12 * self.ui_scale)))
        self.cheat_toggle_held = False
        self.cheat_toggle_last_time = 0.0
        self.cheat_held_keys = set()
        self.player_max_health = 2
        self.player_health = 2
        self.player_damage_immunity = 0.0
        self.player_hit_flash_remaining = 0.0
        self.player_time_since_hit = 0.0
        # Two-second opportunity after a heart regenerates: taking damage
        # during it lowers difficulty by one (once per successful heal).
        self.player_post_regen_penalty_timer = 0.0
        self.death_phase = None
        self.death_elapsed = 0.0
        self.camera_zoom = 1.0
        self.death_respawned = False
        self.level5_death_zoom = None
        self.respawn_immunity = 0.0
        self.respawn_enemy_ignore_remaining = 0.0
        self.loop_death_count = 0
        self.death_free_loop_streak = 0
        # No-hit loop bonus and consecutive deaths within 10s of respawning.
        self.loop_took_damage = False
        self.quick_respawn_death_streak = 0
        self.seconds_since_respawn = None  # Starts when the respawn fade finishes.
        self.cleared_stages = set()
        self.death_corpse = None
        self.death_camera_x = None
        self.death_camera_y = None
        self.death_overlays = []
        self.death_hint_label = None
        self.death_hint_text = ""

        # Double-tap dash state. Dash temporarily boosts movement speed.
        self.last_movement_tap = {}
        self.dash_remaining = 0.0
        self.dash_cooldown_remaining = 0.0
        self.dash_dir_x = 0.0
        self.dash_dir_y = 0.0
        self.dash_trail_timer = 0.0

        self.player_x = 0.0
        self.player_y = 0.0

        self.game_size = self.main_size
        self.menu_width = int(round(self.main_size * 4 / 3))
        self.window_width = self.menu_width
        self.window_height = self.main_size
        self.main_x = (self.screen_w - self.window_width) // 2
        self.main_y = (self.screen_h - self.window_height) // 2
        self.desktop_center_x = self.screen_w / 2
        self.desktop_center_y = self.screen_h / 2

        # Pause menu is a separate 250x400 window to the left of gameplay.
        self.paused = False
        self.pause_window = None
        self.pause_panel_width = 250
        self.pause_panel_height = 400
        self.pause_panel_gap = 12
        self.pause_started_at = None
        self.pause_confirmation = None
        self.pause_cooldown_until = 0.0
        self.pause_key_held = False
        self._paused_game_minimized = False
        self._paused_minimized_cheat_was_open = False
        self._original_game_window_exstyle = None

        self.in_menu = True
        self.game_started = False
        self.game_loop_started = False
        self.menu_language = "en"
        # Level Select is unlocked permanently after a completed campaign.
        # The period key can temporarily override visibility on the main menu.
        self.level_select_unlocked = self.load_level_select_unlock()
        self.level_select_visibility_override = None
        self.menu_buttons = []
        self.menu_hover_key = None
        self.menu_transition_phase = None
        self.menu_transition_progress = 0.0
        # Separate gameplay -> main menu transition: fade out first, resize
        # completely under black, and only then fade the menu in.
        self.return_menu_transition = None
        self.menu_flash_key = None
        self.menu_flash_timer = 0.0
        self.fade_window = None
        self.fade_alpha = 0.0

        self.floor_rects = []
        self.special_regions = []
        self.spawnable_regions = []

        # Generated-stage metadata.
        self.path_segments = []
        self.stage_connectors = []
        self.building_rects = []
        self.arena_rects = []
        self.floor_decorations = []

        # Stage/checkpoint streaming metadata.
        self.stage_definitions = []
        self.floor_owners = []
        self.checkpoints = []
        self.loaded_enemy_batch = 0
        self.active_enemy_stage_ids = set(range(0, STAGES_PER_CHECKPOINT))
        self.generated_path_width = None
        self.ending_area = None
        self.ending_items = []
        self.level_completed = False
        self.level_exit_phase = None
        self.level_exit_elapsed = 0.0
        self.level_exit_next = None

        # Geometry for stages 6+ and checkpoint 2 is generated ahead of time
        # only to determine connectivity, then removed from the active world.
        # It is restored when checkpoint 1 is cleared.
        self.future_floor_data = []
        self.future_path_segments = []
        self.future_arena_rects = []
        self.future_content_loaded = False

        self.selected_level = 2
        self.current_level = 2
        self.level2_background_rect = None
        self.level2_background_lines = []
        self.level2_wall_rects = []
        self.level2_door_visuals = []
        self.level2_door_blockers = []
        self.level2_door_items = []
        self.level2_wall_items = []
        self.level2_background_items = []
        self.level2_ending_items = []
        self.level2_ending_layer_groups = {"dark": [], "puddles": [], "tables": [], "rubble": [], "end": []}
        self.level2_custom_blockers = []
        self.level2_is_ending_layout = False
        self.level2_respawn_point = (0.0, 650.0)
        self.tutorial_active = False
        self.tutorial_rooms = []
        self.tutorial_room1_blockers = []
        self.tutorial_world_items = []
        self.tutorial_road_items = []
        self.tutorial_car_items = []
        self.tutorial_unloaded = True
        self.level3_scene_items = []
        self.level3_tutorial_items = []
        self.level3_tutorial_stage_ids = set()
        self.level3_right_blocker_rect = None
        self.level3_goal_target_rect = None
        self.level3_right_path_open = False
        self.level3_spawn_point = (-362.0, 74.0)
        self.level3_road_active = False
        self.level3_road_stage = -1
        self.level3_road_sections = []
        self.level3_spawned_road_stages = set()
        self.level3_road_barrier_rect = None
        self.level3_road_return_rect = None
        self.level3_road_entry_x = 6110.0
        self.level3_road_center_x = 6320.0
        self.level3_road_camera_x = 6320.0
        self.level3_road_camera_y = 0.0
        self.level3_road_zoom = 1.0
        self.level3_road_finish = False
        # The 1500 x 1800 portrait road framing is scaled uniformly to fit
        # original aspect ratio, but fitted onto displays smaller than 2000px.
        road_fit = min(1.0, (self.screen_w-80)/1500.0, (self.screen_h-70)/1800.0)
        self.level3_target_window = (int(round(1500*road_fit)), int(round(1800*road_fit)))
        end_fit = min(1.0, (self.screen_w-80)/1800.0, (self.screen_h-70)/1800.0)
        self.level3_ending_window = (int(round(1800*end_fit)), int(round(1800*end_fit)))
        self.level3_ending_resize_progress = 0.0
        self.level3_checkpoint_stage = 0
        # Two invisible camera-attached strips (1500 x 100 design units).
        self.level3_camera_barrier_rects = []
        self.level3_view_width = self.main_size
        self.level3_view_height = self.main_size
        self.level3_road_transition = 0.0
        self.level3_pan = None
        self.level3_pan_duration = 5.0
        # Road fog is built only on the first road entry, not at startup.
        self.level3_road_fog_image = None
        self.level3_ending_fog_image = None
        self.level3_progress_intro = 0.0
        self.level3_road_attack_close = set()
        self.level3_road_attack_ranged = set()
        self.level3_attack_update_timer = 0.0
        self.level3_entry_guards = []
        self.level3_ending_exit_rect = None
        self.level3_ending_blocker_rects = []
        self.level3_exit_animation = None
        self.level2_corpse_hazards = []

        self.level2_elevator_phase = None
        self.level2_elevator_elapsed = 0.0
        self.level2_door_closure = 0.0
        self.level2_elevator_cooldown = 0.0
        self.generate_level2_map()

        self.enemies = []
        self.create_enemies()

        self.main_window = tk.Toplevel(self.root)
        self.main_window.overrideredirect(True)
        self.main_window.attributes("-topmost", True)
        self.main_window.geometry(f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}")

        self.menu_canvas = tk.Canvas(
            self.main_window,
            width=self.window_width,
            height=self.window_height,
            bg=MAIN_BG,
            highlightthickness=0,
            bd=0
        )
        self.menu_canvas.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(
            self.main_window,
            width=self.main_size,
            height=self.main_size,
            bg=MAIN_BG,
            highlightthickness=0,
            bd=0
        )

        self.player_center_x = self.main_size / 2
        self.player_center_y = self.main_size / 2

        self.map_rect_items = [
            self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=(LEVEL2_FLOOR_COLOR if self.current_level == 2 else MAP_FLOOR_COLOR),
                outline=""
            )
            for _ in self.floor_owners
        ]

        # Dark post-checkpoint pathway tint is a separate visual layer.
        # This lets the explicit layer order remain:
        # dark effect > floor decoration > base pathway.
        self.dark_pathway_effect_items = [
            self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=POST_CHECKPOINT_FLOOR_COLOR,
                outline="",
                stipple="gray50",
                state="hidden"
            )
            for _ in self.floor_owners
        ]
        self.special_region_items = []

        self.floor_decoration_items = []

        for decoration in self.floor_decorations:
            if decoration["type"] == "line":
                item = self.canvas.create_line(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    width=max(1, int(round(decoration["width"] * self.ui_scale))),
                    smooth=True
                )
            elif decoration["type"] == "diamond":
                item = self.canvas.create_polygon(
                    *([-1000, -1000] * 4),
                    fill=decoration["color"], outline=decoration["outline"],
                    width=max(1, int(round(decoration["width"] * self.ui_scale)))
                )
            elif decoration["type"] == "oval":
                item = self.canvas.create_oval(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    outline=""
                )
            else:
                item = self.canvas.create_rectangle(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    outline=""
                )

            self.floor_decoration_items.append(item)

        # --------------------------------------------------------
        # Checkpoint visuals
        # --------------------------------------------------------
        self.create_checkpoint_visuals()

        self.tutorial_world_items = []
        self.tutorial_road_items = []
        self.tutorial_car_items = []
        self.create_tutorial_scenery()
        if self.ending_area is not None:
            self.create_ending_scenery()

        # Buildings use several stacked rectangles. Their roof is offset away
        # from the player every frame, producing a simple top-down depth /
        # parallax effect that changes as the player moves around them.
        self.building_items = []

        for _ in self.building_rects:
            base = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_BASE_COLOR,
                outline=BUILDING_OUTLINE_COLOR,
                width=max(1, int(round(2 * self.ui_scale)))
            )

            layer1 = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_MID_COLOR,
                outline=""
            )

            layer2 = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill="#222222",
                outline=""
            )

            roof = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_ROOF_COLOR,
                outline="#343434",
                width=max(1, int(round(2 * self.ui_scale)))
            )

            self.building_items.append(
                (base, layer1, layer2, roof)
            )

        self.create_level2_visuals()
        if self.current_level == 2:
            self.create_level2_elevator_visuals()

        self.gun_length = self.player_radius * 2.15
        self.gun_width = max(8, self.player_radius * 0.58)
        self.gun_angle = 0.0

        self.gun_barrel = self.canvas.create_polygon(
            0, 0, 0, 0, 0, 0, 0, 0,
            fill="#353535", outline=""
        )
        self.gun_breach = self.canvas.create_polygon(
            0, 0, 0, 0, 0, 0, 0, 0,
            fill="#555555", outline=""
        )
        self.gun_breach_rear = self.canvas.create_polygon(
            0, 0, 0, 0, 0, 0, 0, 0,
            fill="#353535", outline=""
        )
        self.laser_line = self.canvas.create_line(
            0, 0, 0, 0,
            fill=LASER_COLOR,
            width=max(3, int(round(4 * self.ui_scale))),
            stipple="gray50"
        )

        pr = self.player_radius
        inner_pr = max(1, pr - self.ring_thickness)
        self.player_outer = self.canvas.create_oval(
            self.player_center_x - pr, self.player_center_y - pr,
            self.player_center_x + pr, self.player_center_y + pr,
            fill=PLAYER_OUTER, outline=""
        )
        self.player_inner = self.canvas.create_oval(
            self.player_center_x - inner_pr, self.player_center_y - inner_pr,
            self.player_center_x + inner_pr, self.player_center_y + inner_pr,
            fill=PLAYER_INNER, outline=""
        )

        # World-anchored ghost circles created while dashing.
        self.dash_trails = []

        # Small dash cooldown bar positioned directly below the player.
        self.dash_bar_width = max(
            42,
            int(round(58 * self.ui_scale))
        )

        self.dash_bar_height = max(
            4,
            int(round(6 * self.ui_scale))
        )

        self.dash_bar_gap = max(
            7,
            int(round(10 * self.ui_scale))
        )

        dash_bar_left = (
            self.player_center_x
            - self.dash_bar_width / 2
        )

        dash_bar_right = (
            self.player_center_x
            + self.dash_bar_width / 2
        )

        dash_bar_top = (
            self.player_center_y
            + self.player_radius
            + self.dash_bar_gap
        )

        dash_bar_bottom = (
            dash_bar_top
            + self.dash_bar_height
        )

        self.dash_bar_left = dash_bar_left
        self.dash_bar_right = dash_bar_right
        self.dash_bar_top = dash_bar_top
        self.dash_bar_bottom = dash_bar_bottom

        self.dash_bar_bg = self.canvas.create_rectangle(
            dash_bar_left,
            dash_bar_top,
            dash_bar_right,
            dash_bar_bottom,
            fill="#202020",
            outline="#0a0a0a",
            width=max(
                1,
                int(round(1 * self.ui_scale))
            ),
            state="hidden"
        )

        self.dash_bar_fill = self.canvas.create_rectangle(
            dash_bar_left,
            dash_bar_top,
            dash_bar_left,
            dash_bar_bottom,
            fill="#4f73ff",
            outline="",
            state="hidden"
        )

        self.enemy_shapes = []
        self.enemy_colorblind_icon_items = set()
        for _ in self.enemies:
            outer = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_OUTER, outline="", state="hidden")
            inner = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_INNER, outline="", state="hidden")
            self.enemy_shapes.append((outer, inner))

        # --------------------------------------------------------
        # Smooth spherical distance darkness
        # --------------------------------------------------------
        # A true-alpha radial PNG mask is generated once at startup.
        # It stays transparent around the player and transitions smoothly
        # toward almost-solid black at the far edges/corners.
        #
        # Because this overlay is drawn above the map AND enemies, enemies
        # are naturally darkened by distance too.
        # Begin the fade closer to the centered player while keeping the
        # fully-dark outer distance unchanged at the window corners.
        # Start the fog/darkness noticeably closer to the player while
        # keeping the fully-dark outer endpoint unchanged.
        # Fog begins close to the player and reaches full darkness much
        # sooner instead of waiting until the far corners of the window.
        self.darkness_clear_radius = self.main_size * 0.20
        self.darkness_end_radius = self.main_size * 0.50

        self.darkness_image = make_radial_darkness_image(
            self.main_window,
            self.main_size,
            self.darkness_clear_radius,
            self.darkness_end_radius,
            max_alpha=254
        )

        self.darkness_overlay = self.canvas.create_image(
            self.main_size / 2,
            self.main_size / 2,
            image=self.darkness_image
        )

        self.darkness_items = [
            self.darkness_overlay
        ]

        self.bullet_tracers = []
        self.bullet_projectiles = []
        self.particles = []
        self.gun_recoil_remaining = 0.0

        self.ammo_current = 9
        self.ammo_max = 9
        self.mouse_held = False
        self.shot_cooldown_remaining = 0.0
        self.reloading = False
        self.reload_remaining = 0.0
        self.laser_hidden_remaining = 0.0
        self.weapon_swap_remaining = 0.0
        self.weapon_swap_cooldown_remaining = 0.0
        self.weapon_swap_duration = 0.25
        self.current_bullet_color = "red"
        self.right_mouse_held = False

        ammo_padding = max(10, int(round(14 * self.ui_scale)))
        ammo_font_size = max(16, int(round(24 * self.ui_scale)))

        # Cooldown / reload bar above the ammo counter.
        self.status_bar_width = max(
            90,
            int(round(135 * self.ui_scale))
        )
        self.status_bar_height = max(
            7,
            int(round(10 * self.ui_scale))
        )

        bar_right = self.main_size - ammo_padding
        bar_left = bar_right - self.status_bar_width
        bar_bottom = (
            self.main_size
            - ammo_padding
            - ammo_font_size
            - max(8, int(round(10 * self.ui_scale)))
        )
        bar_top = bar_bottom - self.status_bar_height

        self.status_bar_bg = self.canvas.create_rectangle(
            bar_left,
            bar_top,
            bar_right,
            bar_bottom,
            fill="#252525",
            outline="#111111",
            width=max(1, int(round(2 * self.ui_scale)))
        )

        self.status_bar_fill = self.canvas.create_rectangle(
            bar_left,
            bar_top,
            bar_right,
            bar_bottom,
            fill="#ffffff",
            outline=""
        )

        self.status_bar_left = bar_left
        self.status_bar_right = bar_right
        self.status_bar_top = bar_top
        self.status_bar_bottom = bar_bottom

        self.ammo_shadow = self.canvas.create_text(
            self.main_size - ammo_padding + 2,
            self.main_size - ammo_padding + 2,
            text="9/9", anchor="se",
            fill="#222222",
            font=("Arial", ammo_font_size, "bold")
        )
        self.ammo_text = self.canvas.create_text(
            self.main_size - ammo_padding,
            self.main_size - ammo_padding,
            text="9/9", anchor="se",
            fill="white",
            font=("Arial", ammo_font_size, "bold")
        )

        # Stay WITHIN the right edge of the canvas, above the right end of
        # the reload bar. Both shapes are substantially larger than before.
        icon_radius = max(12.0, 16.0 * self.ui_scale)
        icon_cx = self.status_bar_right - icon_radius - 2.0 * self.ui_scale
        icon_cy = self.status_bar_top - icon_radius - 8.0 * self.ui_scale
        self.hud_bullet_icon_hex = self.canvas.create_polygon(
            *regular_polygon_points(icon_cx, icon_cy, icon_radius, 6),
            fill="", outline=COLORBLIND_BULLET_RED,
            width=max(2, int(2 * self.ui_scale)), state="hidden")
        self.hud_bullet_icon_star = self.canvas.create_polygon(
            *four_point_star_points(icon_cx, icon_cy, icon_radius * 1.08, icon_radius * 0.38),
            fill="", outline=COLORBLIND_BULLET_BLUE,
            width=max(2, int(2 * self.ui_scale)), state="hidden")

        self.tutorial_text = self.canvas.create_text(
            self.main_size / 2, max(36, self.main_size * 0.085),
            text="", anchor="n", justify="center", fill="#ffffff",
            font=("Arial", max(17, int(25 * self.ui_scale)), "bold")
        )
        self.tutorial_clock = 0.0
        self.tutorial_text_room = None
        self.tutorial_text_elapsed = 0.0
        self.tutorial_icon_items = {1: [], 2: []}
        self.tutorial_space_held = False
        self.create_tutorial_control_icons()
        # Level 1 only: bottom green objective and a reusable trail of arrows
        # pointing from the player toward the single side-room tutorial enemy.
        self.tutorial_enemy_goal_text = self.canvas.create_text(
            self.main_size * 0.5, self.main_size - max(67*self.ui_scale, self.main_size*0.09),
            text='', fill='#00ff28', anchor='center',
            font=('Arial',max(18,int(25*self.ui_scale)),'bold'), state='hidden')
        self.tutorial_enemy_arrows = [self.canvas.create_polygon(
            0,0,0,0,0,0,fill='#00ff18',outline='',state='hidden') for _ in range(6)]
        self.tutorial_unloaded = False
        self.tutorial_enemy_defeated = False

        # Retain the former counter handle for compatibility, but never draw text.
        self.enemy_left_text = self.canvas.create_text(0, 0, text="", state="hidden")
        # Heads-up display: two hearts and a type-coded enemy progress bar.
        self.health_heart_items = []
        self.enemy_bar_items = []
        self.create_combat_hud()
        self.create_loop_progress_ui()
        # New side-mounted progress meter replaces the old upper-left counter.
        self.level3_loop_text = self.canvas.create_text(
            -1000, -1000, text="", anchor="ne", fill="#ffffff",
            justify="center", font=("Arial", max(19, int(27*self.ui_scale)), "bold"),
            state="hidden")
        self.create_level3_progress_ui()
        self.level3_complete_text = self.canvas.create_text(
            self.main_size/2, self.main_size*0.34, text="",
            font=("Arial", max(25,int(37*self.ui_scale)), "bold"),
            fill="#ffffff", state="hidden")

        # 60x60 pause control: two rectangular bars rather than a text glyph.
        self.pause_button_bg = self.canvas.create_rectangle(
            12, 12, 72, 72, fill="#282828", outline="#919191", width=2,
            state="hidden")
        self.pause_button_symbol = self.canvas.create_rectangle(
            29, 27, 39, 57, fill="#f3f3f3", outline="", state="hidden")
        self.pause_button_symbol_right = self.canvas.create_rectangle(
            45, 27, 55, 57, fill="#f3f3f3", outline="", state="hidden")
        self.create_menu_screen()

        self.enemy_attack_items = []
        self.enemy_blasts = []
        self.enemy_blast_particles = []
        self.direction_timer = 0.0
        self.direction_target = None
        self.direction_target_kind = None
        self.direction_indicator = self.canvas.create_polygon(0,0,0,0,0,0,fill="#37dd28",outline="",state="hidden")
        self.root.bind_all("<KeyPress>", self.on_key_press)
        self.root.bind_all("<KeyRelease>", self.on_key_release)
        self.canvas.bind("<ButtonPress-1>", self.on_left_press)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_release)
        self.canvas.bind("<ButtonPress-3>", self.on_right_press)
        self.canvas.bind("<ButtonRelease-3>", self.on_right_release)
        self.main_window.bind("<ButtonPress-1>", self.on_left_press)
        self.main_window.bind("<ButtonRelease-1>", self.on_left_release)
        self.main_window.bind("<ButtonPress-3>", self.on_right_press)
        self.main_window.bind("<ButtonRelease-3>", self.on_right_release)
        self.menu_canvas.bind("<Motion>", self.on_menu_motion)
        self.menu_canvas.bind("<Leave>", self.on_menu_leave)
        self.menu_canvas.bind("<ButtonPress-1>", self.on_menu_click)

        self.main_window.protocol("WM_DELETE_WINDOW", self.quit_game)
        # While paused, the main window has a title bar/taskbar entry. If the
        # player minimizes it, hide floating utility panels until it returns.
        self.main_window.bind("<Unmap>", self.on_game_window_state_event, add="+")
        self.main_window.bind("<Map>", self.on_game_window_state_event, add="+")
        self.main_window.focus_force()

        self.update_ammo_display()
        self.update_status_bar()
        self.update_map_visuals()
        self.update_tutorial_scenery()
        self.update_level3_tutorial_overlay()
        self.update_ending_scenery()
        self.update_ending_completion()
        if self.current_level != 2:
            self.update_checkpoints()
        self.update_gun_barrel()
        self.update_enemy_visuals()
        self.update_enemy_bar()
        self.update_player_health()
        self.draw_enemy_attack_visuals()
        self.draw_level2_enemy_attacks()
        self.update_direction_indicator()
        self.raise_darkness_overlay()
        if self.current_level == 2:
            self.draw_level2_enemy_attacks()
            for item in self.level2_attack_items:
                self.canvas.tag_raise(item)
            self.canvas.tag_raise(self.player_outer)
            self.canvas.tag_raise(self.player_inner)
        self.update_tutorial_text()
        self.raise_hud()
        self.update_level5_boss_hud()
        if self.level_completed:
            self.canvas.tag_raise(self.ending_message)

        self.root.after(UPDATE_MS, self.menu_loop)
        self.root.mainloop()

    def cheat_panel_is_visible(self):
        """True only while the user has the extra cheat window open."""
        window = getattr(self, "cheat_window", None)
        if window is None:
            return False
        try:
            return bool(window.winfo_exists() and window.state() != "withdrawn")
        except tk.TclError:
            return False

    def refresh_cheat_panel(self):
        """Read current cheat values and cached once-per-second statistics."""
        if self.cheat_difficulty_var is not None:
            self.cheat_difficulty_var.set(f"Difficulty: {self.difficulty}")
        if self.cheat_immunity_var is not None:
            # T/F is the manual invincibility state, not the brief immunity
            # timer after taking damage.
            self.cheat_immunity_var.set(
                f"Immunity: {'T' if self.player_invincible else 'F'}")
        if self.cheat_fps_var is not None:
            self.cheat_fps_var.set(
                f"FPS: {self.cheat_fps_display:.0f} / "
                f"{self.cheat_fps_min_10s:.0f} / {self.cheat_fps_max_10s:.0f}")
        if self.cheat_time_var is not None:
            self.cheat_time_var.set(f"Time: {self.cheat_time_display}")
        if self.cheat_time_label is not None:
            # No campaign clock or time row for runs launched from Level Select.
            if self.full_playthrough:
                if not self.cheat_time_label.winfo_manager():
                    self.cheat_time_label.pack(fill="x", pady=(0, 6), before=self.cheat_keys_label)
            else:
                self.cheat_time_label.pack_forget()

    def update_cheat_live_stats(self, now, frame_rendered):
        """Sample real FPS and the existing campaign clock once per second."""
        if frame_rendered:
            self.cheat_fps_frames += 1
        elapsed = now - self.cheat_fps_sample_start
        if elapsed < 1.0:
            return
        self.cheat_fps_display = self.cheat_fps_frames / max(elapsed, 0.001)
        self.cheat_fps_frames = 0
        self.cheat_fps_sample_start = now
        # Collect one sample per second and track the min/max within the
        # most recent ten seconds. Before 10 s have passed, use the available
        # samples; this never includes FPS measurements from a previous run.
        self.cheat_fps_history.append((now, self.cheat_fps_display))
        while self.cheat_fps_history and self.cheat_fps_history[0][0] <= now - 10.0:
            self.cheat_fps_history.popleft()
        self.cheat_fps_min_10s = min(fps for _, fps in self.cheat_fps_history)
        self.cheat_fps_max_10s = max(fps for _, fps in self.cheat_fps_history)
        if self.full_playthrough and self.run_start_time is not None:
            if self.run_final_seconds is not None:
                seconds = self.run_final_seconds
            else:
                # While paused, the campaign timer freezes at the pause instant;
                # on resume, close_pause_panel adjusts run_start_time accordingly.
                timer_now = (self.pause_started_at if self.paused and self.pause_started_at is not None
                             else now)
                seconds = max(0.0, timer_now - self.run_start_time)
            total_seconds = int(max(0.0, seconds))
            minutes, secs = divmod(total_seconds, 60)
            self.cheat_time_display = f"{minutes:02d}:{secs:02d}"
        else:
            self.cheat_time_display = "00:00"
        self.refresh_cheat_panel()

    def pause_button_available(self):
        """Pause is unavailable for 10 seconds after resuming gameplay."""
        return (self.game_started and not self.in_menu and
                self.return_menu_transition is None and
                time.perf_counter() >= self.pause_cooldown_until and
                self.menu_transition_phase is None and
                self.death_phase is None and
                self.level_exit_phase is None and
                not self.level_completed)

    def update_pause_button(self):
        visible = self.pause_button_available() and not self.paused
        state = "normal" if visible else "hidden"
        for item in (self.pause_button_bg, self.pause_button_symbol,
                     self.pause_button_symbol_right):
            self.canvas.itemconfigure(item, state=state)
            if visible:
                # Keep the control above the regularly reordered world layers.
                self.canvas.tag_raise(item)

    def position_pause_panel(self):
        """Place the 250x400 pause panel to the left of the gameplay window."""
        if self.pause_window is None or not self.paused:
            return
        # set_main_window_size reserves space for BOTH utility panels; do not
        # move the main window here, which could leave the cheat panel behind.
        x = max(0, self.main_x - self.pause_panel_width - self.pause_panel_gap)
        y = max(0, min(self.main_y, self.screen_h-self.pause_panel_height))
        self.pause_window.geometry(
            f"{self.pause_panel_width}x{self.pause_panel_height}+{x}+{y}")

    def pause_panel_button(self, parent, caption, command):
        return tk.Button(parent, text=caption, command=command,
                         font=("Arial", 13, "bold"),
                         bg="#3a3a3a", fg="#ffffff",
                         activebackground="#626262", activeforeground="#ffffff",
                         relief="flat", borderwidth=0,
                         cursor="hand2", width=12, height=2)

    def display_pause_panel(self, mode="main"):
        if self.pause_window is None:
            return
        self.pause_confirmation = mode
        for widget in self.pause_panel_body.winfo_children():
            widget.destroy()
        self.pause_panel_body.configure(bg="#1a1a1a")
        if mode == "main":
            tk.Label(self.pause_panel_body, text=self.tr("pause_title"),
                     bg="#1a1a1a", fg="#ffffff",
                     font=("Arial", 21, "bold")).pack(pady=(20, 22))
            for key, callback in (("pause_resume", self.resume_game),
                                  ("pause_respawn", lambda: self.display_pause_panel("respawn")),
                                  ("pause_leave", lambda: self.display_pause_panel("leave"))):
                self.pause_panel_button(self.pause_panel_body, self.tr(key), callback).pack(pady=9)
        else:
            question = self.tr("pause_respawn_confirm" if mode == "respawn"
                               else "pause_leave_confirm")
            tk.Label(self.pause_panel_body, text=question, bg="#1a1a1a",
                     fg="#ffffff", font=("Arial", 13, "bold"),
                     wraplength=220, justify="center").pack(pady=(58, 35))
            yes = self.confirm_pause_respawn if mode == "respawn" else self.confirm_pause_leave
            self.pause_panel_button(self.pause_panel_body, self.tr("pause_yes"), yes).pack(pady=9)
            self.pause_panel_button(self.pause_panel_body, self.tr("pause_no"),
                                    lambda: self.display_pause_panel("main")).pack(pady=9)

    def set_pause_window_style(self, paused):
        """Make gameplay a normal, minimizable window only while paused.

        The normal game stays frameless and always-on-top as before.  On
        Windows, also set the native window's taskbar style because Tk's main
        Toplevel is owned by a hidden root and might otherwise be omitted.
        """
        window = self.main_window
        try:
            # A short unmap/remap is required for the window manager to
            # recognize changes between frameless and decorated windows.
            # Without it the OS may ignore the titlebar/minimize controls.
            window.withdraw()
            window.overrideredirect(not paused)
            window.attributes("-topmost", not paused)
            window.resizable(False, False)
            window.title("Game - Paused" if paused else "Game")
            if sys.platform == "win32":
                try:
                    import ctypes
                    from ctypes import wintypes
                    user32 = ctypes.windll.user32
                    user32.GetParent.argtypes = (wintypes.HWND,)
                    user32.GetParent.restype = wintypes.HWND
                    user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
                    user32.GetWindowLongW.restype = ctypes.c_long
                    user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
                    user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND,
                                                   ctypes.c_int, ctypes.c_int,
                                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint)
                    hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
                    GWL_EXSTYLE = -20
                    WS_EX_APPWINDOW = 0x00040000
                    WS_EX_TOOLWINDOW = 0x00000080
                    current = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                    if paused:
                        self._original_game_window_exstyle = current
                        updated = (current | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
                    else:
                        updated = (self._original_game_window_exstyle if
                                   self._original_game_window_exstyle is not None else
                                   (current & ~WS_EX_APPWINDOW))
                    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, updated)
                    # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER |
                    # SWP_NOACTIVATE | SWP_FRAMECHANGED
                    user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)
                except (OSError, AttributeError, ValueError) as exc:
                    print(f"Could not update Windows taskbar style: {exc}", file=sys.stderr)
            window.deiconify()
            window.state("normal")
            window.attributes("-topmost", not paused)
            if not paused:
                window.lift()
            # All game windows must be able to go behind other applications
            # while paused; otherwise a floating panel can remain on top.
            for extra in (self.pause_window, self.cheat_window):
                if extra is not None and extra.winfo_exists():
                    extra.attributes("-topmost", not paused)
            self.set_main_window_size(self.window_width, self.window_height)
            # Reapply after the window manager processes the remap; otherwise
            # it can restore a stale always-on-top state from before the swap.
            self.root.after_idle(lambda: self.sync_game_window_topmost(paused))
            self.root.after(100, lambda: self.sync_game_window_topmost(paused))
        except tk.TclError:
            pass

    def sync_game_window_topmost(self, paused):
        if self.paused != paused or not self.running:
            return
        try:
            self.main_window.attributes("-topmost", not paused)
            for extra in (self.pause_window, self.cheat_window):
                if extra is not None and extra.winfo_exists():
                    extra.attributes("-topmost", not paused)
        except tk.TclError:
            pass

    def on_game_window_state_event(self, event=None):
        """Keep pause/cheat panels from floating over other apps when minimized."""
        if self.paused:
            self.root.after_idle(self.sync_paused_window_minimize_state)

    def sync_paused_window_minimize_state(self):
        if not self.paused or not self.running:
            return
        try:
            state = self.main_window.state()
            if state in ("iconic", "withdrawn"):
                if not self._paused_game_minimized:
                    self._paused_game_minimized = True
                    self._paused_minimized_cheat_was_open = self.cheat_panel_is_visible()
                    if self.pause_window is not None:
                        self.pause_window.withdraw()
                    if self._paused_minimized_cheat_was_open:
                        self.cheat_window.withdraw()
            elif self._paused_game_minimized:
                self._paused_game_minimized = False
                if self.pause_window is not None and self.pause_window.winfo_exists():
                    self.pause_window.deiconify()
                    self.pause_window.lift()
                if self._paused_minimized_cheat_was_open and self.cheat_window is not None:
                    self.cheat_window.deiconify()
                self._paused_minimized_cheat_was_open = False
                self.set_main_window_size(self.window_width, self.window_height)
        except tk.TclError:
            pass

    def pause_game(self):
        if self.paused or not self.pause_button_available():
            return
        # The pause and cheat panels are independent: keep either one open
        # when the other is toggled, even though gameplay itself is frozen.
        self.paused = True
        self.pause_started_at = time.perf_counter()
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        self.tutorial_space_held = False
        if self.pause_window is None or not self.pause_window.winfo_exists():
            self.pause_window = tk.Toplevel(self.root)
            self.pause_window.overrideredirect(True)
            self.pause_window.configure(bg="#1a1a1a")
            self.pause_window.attributes("-topmost", True)
            self.pause_window.resizable(False, False)
            self.pause_panel_body = tk.Frame(self.pause_window, bg="#1a1a1a")
            self.pause_panel_body.pack(fill="both", expand=True)
        else:
            self.pause_window.deiconify()
        self.display_pause_panel()
        # Temporarily expose the usual minimize/taskbar/title-bar controls;
        # the game and its utility panels may now go behind other programs.
        self._paused_game_minimized = False
        self._paused_minimized_cheat_was_open = False
        self.set_pause_window_style(True)
        self.pause_window.lift()
        self.update_pause_button()

    def close_pause_panel(self, resume_clock=True):
        was_paused = self.paused
        if self.pause_started_at is not None and resume_clock and self.run_start_time is not None:
            # Stopwatch/log entries exclude any time spent in the pause panel.
            self.run_start_time += time.perf_counter() - self.pause_started_at
        self.pause_started_at = None
        self.paused = False
        if was_paused and resume_clock:
            self.pause_cooldown_until = time.perf_counter() + 10.0
        if self.pause_window is not None:
            try:
                self.pause_window.destroy()
            except tk.TclError:
                pass
            self.pause_window = None
        self.pause_panel_body = None
        self.pause_confirmation = None
        self._paused_game_minimized = False
        self._paused_minimized_cheat_was_open = False
        self.last_frame_time = time.perf_counter()
        # Restore the frameless, always-on-top gameplay window on resume.
        self.set_pause_window_style(False)
        self.update_pause_button()
        self.main_window.focus_force()

    def resume_game(self):
        if self.paused:
            self.close_pause_panel(resume_clock=True)

    def confirm_pause_respawn(self):
        if not self.paused:
            return
        self.close_pause_panel(resume_clock=True)
        # Force the regular fatal-hit animation, but do not subtract difficulty.
        self.kill_player(source="pause_respawn")

    def confirm_pause_leave(self):
        if not self.paused:
            return
        self.close_pause_panel(resume_clock=False)
        self.begin_return_to_main_menu()

    def position_cheat_panel(self):
        """Place the cheat panel beside the main viewport, not on top of it."""
        if not self.cheat_panel_is_visible():
            return
        x = self.main_x + self.window_width + self.cheat_panel_gap
        y = max(0, min(self.main_y, self.screen_h - self.cheat_panel_height))
        self.cheat_window.geometry(
            f"{self.cheat_panel_width}x{self.cheat_panel_height}+{x}+{y}")

    def hide_cheat_panel(self):
        if self.cheat_window is not None:
            try:
                self.cheat_window.withdraw()
            except tk.TclError:
                self.cheat_window = None
        self.cheat_held_keys.clear()
        # Restore the normal centered main window after closing the panel.
        self.set_main_window_size(self.window_width, self.window_height)
        self.main_window.focus_force()

    def toggle_cheat_panel(self):
        """Period (.) toggles the cheat panel during gameplay."""
        if self.cheat_panel_is_visible():
            self.hide_cheat_panel()
            return
        if self.cheat_window is None or not self.cheat_window.winfo_exists():
            self.cheat_window = tk.Toplevel(self.root)
            # Borderless utility window: no OS title bar, frame, or controls.
            self.cheat_window.overrideredirect(True)
            self.cheat_window.configure(bg="#1a1a1a")
            self.cheat_window.resizable(False, False)
            self.cheat_window.attributes("-topmost", not self.paused)
            self.cheat_window.protocol("WM_DELETE_WINDOW", self.hide_cheat_panel)
            self.cheat_difficulty_var = tk.StringVar(master=self.root)
            self.cheat_immunity_var = tk.StringVar(master=self.root)
            self.cheat_fps_var = tk.StringVar(master=self.root)
            self.cheat_time_var = tk.StringVar(master=self.root)
            body = tk.Frame(self.cheat_window, bg="#1a1a1a", padx=18, pady=14)
            body.pack(fill="both", expand=True)
            title_font = ("Arial", max(12, int(round(15 * self.ui_scale))), "bold")
            line_font = ("Arial", max(10, int(round(12 * self.ui_scale))))
            tk.Label(body, textvariable=self.cheat_difficulty_var, anchor="w",
                     bg="#1a1a1a", fg="#ffffff", font=title_font).pack(fill="x", pady=(0, 6))
            tk.Label(body, textvariable=self.cheat_immunity_var, anchor="w",
                     bg="#1a1a1a", fg="#ffffff", font=title_font).pack(fill="x", pady=(0, 6))
            tk.Label(body, textvariable=self.cheat_fps_var, anchor="w",
                     bg="#1a1a1a", fg="#ffffff", font=title_font).pack(fill="x", pady=(0, 6))
            self.cheat_time_label = tk.Label(body, textvariable=self.cheat_time_var,
                     anchor="w", bg="#1a1a1a", fg="#ffffff", font=title_font)
            self.cheat_keys_label = tk.Label(body, text="Cheat Keys:", anchor="w", bg="#1a1a1a",
                     fg="#ffdf78", font=title_font)
            self.cheat_keys_label.pack(fill="x", pady=(8, 7))
            for line in ("I: Increase Difficulty", "O: Decrease Difficulty",
                         "K: Clear Wave / Boss -10% + Summons", "M: Invincibility"):
                tk.Label(body, text=line, anchor="w", bg="#1a1a1a",
                         fg="#e5e5e5", font=line_font).pack(fill="x", pady=(0, 5))
        else:
            self.cheat_window.deiconify()
        self.refresh_cheat_panel()
        # set_main_window_size also shifts the main window left when needed.
        self.set_main_window_size(self.window_width, self.window_height)
        self.cheat_window.attributes("-topmost", not self.paused)
        self.cheat_window.lift()
        # Leave gameplay keyboard focus on the game; bind_all also works when
        # the new window is focused, including for the '.' close shortcut.
        self.main_window.focus_force()

    def set_main_window_size(self, width, height=None):
        if height is None:
            height = self.main_size
        self.window_width = int(round(width))
        self.window_height = int(round(height))
        self.main_x = (self.screen_w - self.window_width) // 2
        self.main_y = (self.screen_h - self.window_height) // 2
        # Keep the pause panel on the LEFT and the cheat panel on the RIGHT.
        # Reserve space for both at once rather than letting either displace
        # the other, if the desktop is wide enough to fit all three windows.
        left_space = (self.pause_panel_width + self.pause_panel_gap) if self.paused else 0
        right_space = ((self.cheat_panel_width + self.cheat_panel_gap + 8)
                       if self.cheat_panel_is_visible() else 0)
        left_limit = left_space
        right_limit = self.screen_w - self.window_width - right_space
        if right_limit >= left_limit:
            self.main_x = max(left_limit, min(self.main_x, right_limit))
        else:
            # Small displays may not fit both panels at full size. Keep the
            # gameplay window visible and place the panels as close as possible.
            self.main_x = max(0, min(self.main_x,
                                      max(0, self.screen_w-self.window_width)))
        self.main_window.geometry(
            f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}"
        )
        self.position_cheat_panel()
        if self.paused:
            self.position_pause_panel()
        if getattr(self, "fade_window", None) is not None:
            try:
                self.fade_window.geometry(
                    f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}"
                )
            except tk.TclError:
                pass
        if getattr(self, "menu_canvas", None) is not None:
            try:
                self.menu_canvas.config(width=self.window_width, height=self.window_height)
            except tk.TclError:
                pass

    def ensure_fade_overlay(self):
        if self.fade_window is not None:
            return
        self.fade_window = tk.Toplevel(self.root)
        self.fade_window.overrideredirect(True)
        self.fade_window.attributes("-topmost", True)
        self.fade_window.configure(bg="#000000")
        try:
            self.fade_window.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        self.fade_window.withdraw()

    def set_fade_alpha(self, alpha):
        alpha = clamp(alpha, 0.0, 1.0)
        self.ensure_fade_overlay()
        self.fade_alpha = alpha
        try:
            self.fade_window.geometry(
                f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}"
            )
            if alpha <= 0.0:
                self.fade_window.withdraw()
            else:
                self.fade_window.deiconify()
                self.fade_window.lift()
                self.fade_window.attributes("-alpha", alpha)
        except tk.TclError:
            pass

    def create_menu_screen(self):
        self.menu_canvas.delete("all")
        w = self.window_width
        h = self.window_height

        self.menu_canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")
        # Subtle layered night-sky haze.
        sky_bands = [
            (0.00, 0.16, "#070707"),
            (0.16, 0.31, "#0a0a0a"),
            (0.31, 0.44, "#080808"),
            (0.44, 1.00, "#050505"),
        ]
        for y1f, y2f, color in sky_bands:
            self.menu_canvas.create_rectangle(0, h * y1f, w, h * y2f, fill=color, outline="")

        # Crescent moon with the hollow using the same sky tone behind it.
        moon_r = 42 * self.ui_scale
        moon_cx = w * 0.78
        moon_cy = h * 0.085
        self.menu_canvas.create_oval(
            moon_cx - moon_r, moon_cy - moon_r,
            moon_cx + moon_r, moon_cy + moon_r,
            fill="#f0df00", outline=""
        )
        hollow_offset = moon_r * 0.42
        self.menu_canvas.create_oval(
            moon_cx - moon_r + hollow_offset,
            moon_cy - moon_r * 0.98,
            moon_cx + moon_r + hollow_offset,
            moon_cy + moon_r * 0.98,
            fill="#070707", outline=""
        )

        # Background skyline rows with clean spacing and no overlap.
        # The middle row is intentionally wider than the far-back row.
        def draw_building_row(y_base_frac, specs, gap_px, color):
            x = 0.0
            for idx, (width_frac, height_frac) in enumerate(specs):
                bw = w * width_frac
                y1 = h * (y_base_frac - height_frac)
                y2 = h * y_base_frac
                self.menu_canvas.create_rectangle(x, y1, min(w, x + bw), y2, fill=color, outline="")
                x += bw
                if idx != len(specs) - 1:
                    x += gap_px
            # If any small remainder exists at the right edge, fill it with one last building.
            if x < w:
                filler_width = w - x
                if filler_width > 6:
                    filler_height = h * 0.20
                    self.menu_canvas.create_rectangle(x, h * y_base_frac - filler_height, w, h * y_base_frac, fill=color, outline="")

        back_gap = max(8, int(9 * self.ui_scale))
        mid_gap = max(8, int(8 * self.ui_scale))

        # Third row / far back: darker and a bit narrower.
        back_specs = [
            (0.090, 0.17), (0.064, 0.23), (0.073, 0.18), (0.056, 0.26),
            (0.075, 0.15), (0.063, 0.21), (0.086, 0.14), (0.064, 0.25),
            (0.082, 0.16), (0.074, 0.22), (0.069, 0.19)
        ]
        draw_building_row(0.60, back_specs, back_gap, "#151515")

        # Second row / mid: wider than the far-back row.
        mid_specs = [
            (0.165, 0.20), (0.150, 0.17), (0.182, 0.24),
            (0.144, 0.18), (0.173, 0.25), (0.158, 0.22)
        ]
        draw_building_row(0.78, mid_specs, mid_gap, "#242424")

        # Front row with windows, also aligned with controlled spacing.
        front_specs = [
            (0.00, 0.54, 0.255),
            (0.276, 0.50, 0.245),
            (0.540, 0.57, 0.205),
            (0.810, 0.46, 0.205),
        ]
        self.menu_front_buildings = []
        for idx, (x_frac, top_frac, width_frac) in enumerate(front_specs):
            x1 = w * x_frac
            x2 = x1 + w * width_frac
            y1 = h * top_frac
            y2 = h
            self.menu_canvas.create_rectangle(x1, y1, x2, y2, fill="#333333", outline="")
            self.menu_front_buildings.append((x1, y1, x2, y2))
            cols = 4
            rows = 2
            win_margin_x = (x2 - x1) * 0.12
            win_margin_y = (y2 - y1) * 0.14
            grid_h = min((y2 - y1) * 0.30, h * 0.14)
            cell_w = ((x2 - x1) - win_margin_x * 2) / cols
            cell_h = grid_h / rows
            for row in range(rows):
                for col in range(cols):
                    wx1 = x1 + win_margin_x + col * cell_w + cell_w * 0.12
                    wy1 = y1 + win_margin_y + row * cell_h + cell_h * 0.14
                    wx2 = wx1 + cell_w * 0.68
                    wy2 = wy1 + cell_h * 0.68
                    self.menu_canvas.create_rectangle(wx1, wy1, wx2, wy2, fill="#070707", outline="")

        # Billboard centered on top of the third front building.
        fx1, fy1, fx2, fy2 = self.menu_front_buildings[2]
        b_width = (fx2 - fx1) * 0.72
        b_height = h * 0.075
        bx1 = (fx1 + fx2) / 2 - b_width / 2
        bx2 = bx1 + b_width
        by2 = fy1 - 0.025 * h
        by1 = by2 - b_height
        self.menu_canvas.create_rectangle(bx1, by1, bx2, by2, fill="#2d2d2d", outline="#0c0c0c", width=2)
        pole_w = max(4, int(6 * self.ui_scale))
        pole_h = max(18, int(22 * self.ui_scale))
        left_pole_x = (bx1 + bx2) / 2 - b_width * 0.23
        right_pole_x = (bx1 + bx2) / 2 + b_width * 0.23
        self.menu_canvas.create_rectangle(left_pole_x - pole_w/2, by2, left_pole_x + pole_w/2, by2 + pole_h, fill="#131313", outline="")
        self.menu_canvas.create_rectangle(right_pole_x - pole_w/2, by2, right_pole_x + pole_w/2, by2 + pole_h, fill="#131313", outline="")

        self.menu_buttons = []
        self.menu_data_folder_last_check = 0.0
        self.menu_data_folder_exists = False
        self.menu_page = "main"
        self.menu_page_motion = 0.0
        self.endless_mode = False
        self.colorblind_mode = False
        button_specs = [("level", 0), ("open_data", 1), ("start", 2), ("language", 3), ("leave_game", 4)]
        self.menu_button_x = max(36, int(round(48 * self.ui_scale)))
        self.menu_button_width = int(round(min(w * 0.50, 500 * self.ui_scale)))
        self.menu_submenu_width = int(round(self.menu_button_width * 0.72))
        self.menu_button_height = int(round(62 * self.ui_scale))
        self.menu_button_gap = int(round(24 * self.ui_scale))
        # Five main-menu rows, with Open Data Folder in row two.
        # The level-selection submenu keeps its original separate positions.
        main_row_count = 5
        base_y = (h - int(round(102 * self.ui_scale))
                  - self.menu_button_height * main_row_count
                  - self.menu_button_gap * (main_row_count - 1))
        level_base_y = h - int(round(102 * self.ui_scale)) - self.menu_button_height * 3 - self.menu_button_gap * 2
        font_size = max(18, int(round(36 * self.ui_scale)))
        button_specs += [(f"level_{n}", n-1) for n in range(1, 6)]
        button_specs += [("return", 5)]
        for key, idx in button_specs:
            x1 = self.menu_button_x
            menu_step = self.menu_button_height + self.menu_button_gap
            is_submenu = key.startswith("level_") or key == "return"
            if is_submenu:
                y1 = max(55*self.ui_scale, level_base_y - 2*menu_step) + idx * (self.menu_button_height + 10*self.ui_scale)
            else:
                y1 = base_y + idx * menu_step
            button_width = self.menu_submenu_width if is_submenu else self.menu_button_width
            x2 = x1 + button_width
            y2 = y1 + self.menu_button_height
            segments = []
            segment_count = 20
            for _ in range(segment_count):
                seg = self.menu_canvas.create_rectangle(0, 0, 0, 0, fill="#5a5a5a", outline="")
                segments.append(seg)
            text_item = self.menu_canvas.create_text(
                x1 + 16 * self.ui_scale,
                (y1 + y2) / 2,
                text="",
                anchor="w",
                fill="#f2f2f2",
                font=("Arial", font_size, "bold")
            )
            group = "levels" if key.startswith("level_") or key == "return" else "main"
            self.menu_buttons.append({"key": key, "group": group, "rect": (x1, y1, x2, y2), "segments": segments, "text_item": text_item, "progress": 0.0, "target": 0.0})
        cy = min(h-22*self.ui_scale, max(55*self.ui_scale, level_base_y-2*menu_step)+6*(self.menu_button_height+10*self.ui_scale)+16*self.ui_scale)
        self.endless_checkbox = self.menu_canvas.create_rectangle(0,0,0,0,outline="#eeeeee",width=2)
        self.endless_checkmark = self.menu_canvas.create_text(0,0,text="✓",fill="#ffe25a",font=("Arial",17,"bold"))
        self.endless_label = self.menu_canvas.create_text(0,0,text="Endless",anchor="w",fill="#eeeeee",font=("Arial",max(14,int(23*self.ui_scale)),"bold"))
        self.endless_box_y = cy
        # Colorblind mode is available directly on the MAIN menu, not hidden
        # behind Level Select. Draw the option using the same Canvas checkbox
        # design as the Endless Mode option on the second page.
        self.colorblind_box_y = min(h-34*self.ui_scale, base_y+main_row_count*menu_step+13*self.ui_scale)
        self.colorblind_checkbox = self.menu_canvas.create_rectangle(0,0,0,0,outline="#eeeeee",width=2)
        self.colorblind_checkmark = self.menu_canvas.create_text(0,0,text="✓",fill="#ffe25a",font=("Arial",17,"bold"))
        self.colorblind_label = self.menu_canvas.create_text(0,0,text="Colorblind mode",anchor="w",fill="#eeeeee",font=("Arial",max(14,int(23*self.ui_scale)),"bold"))
        self.refresh_menu_texts()
        self.update_menu_buttons(force=True)

    def tr(self, key):
        """Translate game UI strings using the language selected at the menu."""
        translations = {
            "en": {
                "menu_start": "Start New Game",
                "menu_level": "Level Select",
                "menu_open_data": "Open Data Folder",
                "menu_language": "Change Language / 更改語言",
                "menu_leave_game": "Leave Game",
                "enemy_remaining": "Enemy Remaining: ",
                "tutorial_move": "Press WASD to Move",
                "tutorial_shoot_dodge": "Press Space to Dash\nLeft Mouse Button to Shoot",
                "tutorial_enemy_goal": "Defeat the enemy to continue",
                "tutorial_swap": "Right Click to swap",
                "level_complete": "LEVEL COMPLETE",
                "round_label": "Round",
                "level_1": "Streets",
                "level_2": "Office",
                "level_3": "Highway",
                "level_4": "Complex",
                "level_5": "Laboratory",
                "pause_title": "Paused",
                "pause_resume": "Resume",
                "pause_respawn": "Respawn",
                "pause_leave": "Leave Level",
                "pause_respawn_confirm": "Are you sure you want to respawn?",
                "pause_leave_confirm": "Are you sure you want to quit?\nProgress will not be saved.",
                "pause_yes": "Yes",
                "pause_no": "No",
                "game_complete": "Game Complete!",
                "total_time": "Total Time:",
                "level_select_unlocked_hint": "Click Level Select to choose a individual level from the main menu.",
            },
            "zh": {
                "menu_start": "開始新遊戲",
                "menu_level": "關卡選擇",
                "menu_open_data": "開啟資料資料夾",
                "menu_language": "更改語言 / Change Language",
                "menu_leave_game": "離開遊戲",
                "enemy_remaining": "剩餘敵人：",
                "tutorial_move": "按下 WASD 移動",
                "tutorial_shoot_dodge": "按下空白鍵衝刺\n按下滑鼠左鍵射擊",
                "tutorial_enemy_goal": "擊敗敵人以繼續",
                "tutorial_swap": "滑鼠右鍵切換子彈",
                "level_complete": "關卡完成",
                "round_label": "回合",
                "level_1": "街道",
                "level_2": "辦公室",
                "level_3": "高速公路",
                "level_4": "綜合設施",
                "level_5": "實驗室",
                "pause_title": "暫停",
                "pause_resume": "繼續遊戲",
                "pause_respawn": "重新復活",
                "pause_leave": "離開關卡",
                "pause_respawn_confirm": "確定要重新復活嗎？",
                "pause_leave_confirm": "確定要離開嗎？\n進度將不會被儲存。",
                "pause_yes": "是",
                "pause_no": "否",
                "game_complete": "遊戲完成！",
                "total_time": "總時間：",
                "level_select_unlocked_hint": "在主選單點選「關卡選擇」，即可選擇單獨的關卡。",
            },
        }
        return translations.get(self.menu_language, translations["en"]).get(key, key)

    def update_localized_ui_texts(self):
        """Update all existing text objects after switching languages."""
        self.refresh_menu_texts()
        if hasattr(self, "enemy_left_text"):
            self.canvas.itemconfigure(
                self.enemy_left_text,
                text="", state="hidden"
            )
        if hasattr(self, "ending_message"):
            self.canvas.itemconfigure(
                self.ending_message, text=self.tr("level_complete")
            )
        if hasattr(self, "tutorial_text"):
            self.update_tutorial_text()
        if self.paused and self.pause_window is not None:
            self.display_pause_panel(self.pause_confirmation or "main")
        if hasattr(self, "level5_complete_text") and self.current_level == 5:
            self.canvas.itemconfigure(self.level5_complete_text,
                                      text=self.level5_complete_message())
        if hasattr(self, "level5_unlock_hint_text") and self.current_level == 5:
            self.canvas.itemconfigure(self.level5_unlock_hint_text,
                                      text=self.tr("level_select_unlocked_hint"))

    def refresh_menu_texts(self):
        current = {
            "start": self.tr("menu_start"),
            "level": self.tr("menu_level"),
            "open_data": self.tr("menu_open_data"),
            "language": self.tr("menu_language"),
            "leave_game": self.tr("menu_leave_game"),
            **{f"level_{i}": self.tr(f"level_{i}") for i in range(1, 6)},
            "return": "Return" if self.menu_language == "en" else "返回",
        }
        for button in self.menu_buttons:
            self.menu_canvas.itemconfigure(button["text_item"], text=current[button["key"]])
        if hasattr(self,"endless_label"):
            self.menu_canvas.itemconfigure(self.endless_label,text="Endless" if self.menu_language=="en" else "無盡模式")
        if hasattr(self,"colorblind_label"):
            self.menu_canvas.itemconfigure(self.colorblind_label,text="Colorblind mode" if self.menu_language=="en" else "色盲模式")

    def level_select_button_visible(self):
        """Permanent campaign unlock, optionally overridden by . on main menu."""
        override = self.level_select_visibility_override
        return self.level_select_unlocked if override is None else bool(override)

    def toggle_menu_level_select(self):
        """Show/hide the main-menu Level Select button for this app session."""
        self.level_select_visibility_override = not self.level_select_button_visible()
        if not self.level_select_button_visible() and self.menu_hover_key == "level":
            self.menu_hover_key = None
        self.update_menu_buttons(force=True)

    def data_folder_button_visible(self):
        """Display this option only when the Desktop player_log exists.

        Cache the filesystem check for one second so menu animation does not
        issue a disk stat on every 60 FPS frame. Return-to-menu rebuilds
        reset this cache, making folders created during gameplay visible.
        """
        now = time.perf_counter()
        if now - getattr(self, "menu_data_folder_last_check", 0.0) >= 1.0:
            self.menu_data_folder_last_check = now
            try:
                self.menu_data_folder_exists = self.desktop_log_directory().is_dir()
            except OSError:
                self.menu_data_folder_exists = False
        return getattr(self, "menu_data_folder_exists", False)

    def open_player_data_folder(self):
        """Show the existing log directory in the platform's file explorer."""
        directory = self.desktop_log_directory()
        if not directory.is_dir():
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(directory))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(directory)])
            else:
                subprocess.Popen(["xdg-open", str(directory)])
        except (OSError, AttributeError) as exc:
            print(f"Could not open player data folder: {exc}", file=sys.stderr)

    def update_menu_buttons(self, force=False):
        desired = 1.0 if self.menu_page == "levels" else 0.0
        if force: self.menu_page_motion = desired
        else: self.menu_page_motion += (desired-self.menu_page_motion)*0.18
        slide = self.window_width + self.menu_button_width + 90*self.ui_scale
        folder_visible = self.data_folder_button_visible()
        for button in self.menu_buttons:
            if ((button["key"] == "level" and not self.level_select_button_visible())
                    or (button["key"] == "open_data" and not folder_visible)):
                if self.menu_hover_key == button["key"]:
                    self.menu_hover_key = None
                # Moving a hidden button offscreen isn't sufficient: its
                # Canvas items must also be invisible and unclickable.
                button["progress"] = 0.0
                button["target"] = 0.0
                for segment in button["segments"]:
                    self.menu_canvas.itemconfigure(segment, state="hidden")
                self.menu_canvas.itemconfigure(button["text_item"], state="hidden")
                continue
            if button["key"] in ("level", "open_data"):
                for segment in button["segments"]:
                    self.menu_canvas.itemconfigure(segment, state="normal")
                self.menu_canvas.itemconfigure(button["text_item"], state="normal")
            disabled = self.endless_mode and button["key"] == "level_5"
            target = 0.0 if disabled else (1.0 if self.menu_hover_key == button["key"] else 0.0)
            button["target"] = target
            if force:
                button["progress"] = target
            else:
                button["progress"] += (target - button["progress"]) * 0.22
            progress = button["progress"]
            x1, y1, x2, y2 = button["rect"]
            # Main group exits left. The levels group enters from left.
            offset = -slide * (self.menu_page_motion if button["group"]=="main" else (1.0-self.menu_page_motion))
            x1 += offset; x2 += offset
            extend = 38 * self.ui_scale * progress
            actual_x2 = x2 + extend
            segs = button["segments"]
            # Fade the background out toward the right, revealing the real
            # skyline beneath it. Tk Canvas doesn't provide per-item alpha,
            # so use progressively lighter stipple coverage at the edge.
            if button["key"] == "open_data":
                # Slightly greener than the other menu buttons, same fade/hover style.
                left_color = blend_color("#526f59", "#94a963", progress * 0.85)
                right_color = blend_color("#3a5140", "#748e4c", progress * 0.85)
            elif button["key"] == "level":
                # A subtle yellow tint distinguishes Level Select at rest and on hover.
                left_color = blend_color("#797459", "#b4a051", progress * 0.85)
                right_color = blend_color("#625e4a", "#9b873b", progress * 0.85)
            else:
                left_color = blend_color("#5d5d5d", "#a28b3d", progress * 0.85)
                right_color = blend_color("#454545", "#8b7629", progress * 0.85)
            for idx, seg in enumerate(segs):
                frac1 = idx / len(segs)
                frac2 = (idx + 1) / len(segs)
                sx1 = x1 + (actual_x2 - x1) * frac1
                sx2 = x1 + (actual_x2 - x1) * frac2
                color = blend_color(left_color, right_color, frac1)
                if disabled:
                    color = blend_color(color, "#090909", 0.77)
                if frac1 < 0.50:
                    stipple = ""
                elif frac1 < 0.65:
                    stipple = "gray75"
                elif frac1 < 0.77:
                    stipple = "gray50"
                elif frac1 < 0.88:
                    stipple = "gray25"
                else:
                    stipple = "gray12"
                self.menu_canvas.coords(seg, sx1, y1, sx2 + 0.4, y2)
                self.menu_canvas.itemconfigure(seg, fill=color, stipple=stipple)
            self.menu_canvas.coords(button["text_item"], x1 + 16 * self.ui_scale, (y1 + y2) / 2)
            self.menu_canvas.itemconfigure(button["text_item"],
                fill="#5a5a5a" if disabled else "#f2f2f2")
        x=self.menu_button_x-slide*(1.0-self.menu_page_motion)
        y=self.endless_box_y
        t=20*self.ui_scale
        self.menu_canvas.coords(self.endless_checkbox,x,y,x+t,y+t)
        self.menu_canvas.coords(self.endless_checkmark,x+t/2,y+t/2)
        self.menu_canvas.coords(self.endless_label,x+t+14*self.ui_scale,y+t/2)
        self.menu_canvas.itemconfigure(self.endless_checkmark,state="normal" if self.endless_mode else "hidden")
        # The main-menu checkbox slides with the main group.
        cbx=self.menu_button_x-slide*self.menu_page_motion
        cby=self.colorblind_box_y
        self.menu_canvas.coords(self.colorblind_checkbox,cbx,cby,cbx+t,cby+t)
        self.menu_canvas.coords(self.colorblind_checkmark,cbx+t/2,cby+t/2)
        self.menu_canvas.coords(self.colorblind_label,cbx+t+14*self.ui_scale,cby+t/2)
        self.menu_canvas.itemconfigure(self.colorblind_checkmark,state="normal" if self.colorblind_mode else "hidden")

    def get_menu_button_at(self, x, y):
        if abs(self.menu_page_motion-(1.0 if self.menu_page=="levels" else 0.0))>0.025:
            return None
        xx=self.menu_button_x
        if self.menu_page == "levels":
            yy=self.endless_box_y
            if xx <= x <= xx + self.menu_button_width and yy-8 <= y <= yy+30*self.ui_scale:
                return "endless"
        elif self.menu_page == "main":
            yy=self.colorblind_box_y
            if xx <= x <= xx + self.menu_button_width and yy-8 <= y <= yy+30*self.ui_scale:
                return "colorblind"
        for button in self.menu_buttons:
            if button["group"]!=self.menu_page: continue
            if button["key"] == "level" and not self.level_select_button_visible():
                continue
            if button["key"] == "open_data" and not self.data_folder_button_visible():
                continue
            x1, y1, x2, y2 = button["rect"]
            x2 = x2 + 38 * self.ui_scale * button["progress"]
            if x1 <= x <= x2 and y1 <= y <= y2:
                if self.endless_mode and button["key"] == "level_5":
                    return None
                return button["key"]
        return None

    def on_menu_motion(self, event):
        if not self.in_menu or self.menu_transition_phase is not None:
            return
        self.menu_hover_key = self.get_menu_button_at(event.x, event.y)

    def on_menu_leave(self, event=None):
        if not self.in_menu or self.menu_transition_phase is not None:
            return
        self.menu_hover_key = None

    def on_menu_click(self, event):
        if not self.in_menu or self.menu_transition_phase is not None:
            return
        key = self.get_menu_button_at(event.x, event.y)
        if key == "start":
            # Start New Game always launches the regular campaign. Only Level
            # Select can retain the user's explicitly checked Endless Mode.
            self.endless_mode = False
            self.update_menu_buttons(force=True)
            # Prepare enemies at the new run's starting difficulty.
            self.difficulty = 0
            self.refresh_cheat_panel()
            self.prepare_level1_from_menu()
            self.start_new_game(full_playthrough=True)
        elif key == "open_data":
            self.open_player_data_folder()
        elif key == "language":
            self.menu_language = "zh" if self.menu_language == "en" else "en"
            self.update_localized_ui_texts()
        elif key == "leave_game":
            self.quit_game()
        elif key == "level" and self.level_select_button_visible():
            self.menu_page = "levels"
            self.menu_hover_key = None
        elif key == "return":
            self.menu_page = "main"
            self.menu_hover_key = None
        elif key == "endless":
            self.endless_mode = not self.endless_mode
            self.update_menu_buttons(force=True)
        elif key == "colorblind":
            self.colorblind_mode = not self.colorblind_mode
            self.update_menu_buttons(force=True)
        elif key and key.startswith("level_"):
            level = int(key.split("_")[1])
            if level == 5 and self.endless_mode:
                return
            self.difficulty = 0
            self.refresh_cheat_panel()
            if level == 2:
                # Rebuild a fresh Level 2 instead of reusing an old cleared map.
                self.load_next_level_after_exit(2)
                self.start_new_game()
            elif level == 1:
                self.prepare_level1_from_menu()
                self.start_new_game()
            elif level == 3:
                # Level Select must begin at Level 3's own tutorial spawn.
                self.prepare_level3_from_menu()
                self.start_new_game()
            elif level == 4:
                self.prepare_level4_from_menu()
                self.start_new_game()
            elif level == 5:
                self.prepare_level5_from_menu()
                self.start_new_game()
            else:
                return

    def reset_level1_tutorial_for_new_run(self):
        """Restore all Level 1 tutorial state after visiting another level.

        Levels 2-5 deliberately mark the Level 1 tutorial unloaded and its
        enemy defeated.  Those flags, and the previous HUD animation offsets,
        must not carry into a fresh Level 1 run from the main menu.
        """
        self.tutorial_active = False  # add_tutorial_rooms enables it again.
        self.tutorial_unloaded = False
        self.tutorial_enemy_defeated = False
        self.tutorial_text_room = None
        self.tutorial_text_elapsed = 0.0
        self.tutorial_clock = 0.0
        self.tutorial_space_held = False
        self.canvas.itemconfigure(self.tutorial_text, text='', state='hidden')
        self.canvas.itemconfigure(self.tutorial_enemy_goal_text, state='hidden')
        for item in self.tutorial_enemy_arrows:
            self.canvas.itemconfigure(item, state='hidden')

        # The control icons/text are persistent Canvas objects. Reset their
        # animation coordinates to their original hidden-above-screen state,
        # rather than leaving them at their previous playthrough's offsets.
        top = max(32.0 * self.ui_scale, self.main_size * 0.075)
        hidden_offset = -(top + 285 * self.ui_scale)
        for room in (1, 2):
            previous_icon_offset = self.tutorial_panel_offsets.get(room, hidden_offset)
            previous_text_offset = self.tutorial_text_offsets.get(room, hidden_offset)
            for item in self.tutorial_icon_items[room]:
                self.canvas.move(item, 0, hidden_offset - previous_icon_offset)
                self.canvas.itemconfigure(item, state='hidden')
            text_item = self.tutorial_instruction_items[room]
            self.canvas.move(text_item, 0, hidden_offset - previous_text_offset)
            self.canvas.itemconfigure(text_item, text='', state='hidden')
            self.tutorial_panel_progress[room] = 0.0
            self.tutorial_panel_offsets[room] = hidden_offset
            self.tutorial_text_progress[room] = 0.0
            self.tutorial_text_offsets[room] = hidden_offset

        # Remove the last run's decorative tutorial scenery, which is not
        # managed by rebuild_world_visuals and would otherwise accumulate.
        for item, _, _ in self.tutorial_world_items:
            self.canvas.delete(item)
        self.tutorial_world_items = []
        self.tutorial_road_items = []
        self.tutorial_car_items = []

    def prepare_level1_from_menu(self):
        """Restore a fresh Level 1 map and tutorial from the main menu."""
        if self.current_level == 1:
            return
        self.restore_standard_player_view()
        self.reset_level1_tutorial_for_new_run()
        self.selected_level = 1
        self.current_level = 1
        self.clear_level3_custom_items()
        # Destroy Level 2-only drawings (the Canvas remains the same).
        for item in getattr(self, "level2_background_items", []):
            self.canvas.delete(item)
        for objects in getattr(self, "level2_wall_items", []):
            for item in objects:
                self.canvas.delete(item)
        for item in getattr(self, "level2_wall_band_items", []):
            self.canvas.delete(item)
        for objects in getattr(self, "level2_door_items", []):
            for item in objects:
                self.canvas.delete(item)
        for item, _, _ in getattr(self, "level2_elevator_items", []):
            self.canvas.delete(item)
        self.level2_background_items = []
        self.level2_wall_items = []
        self.level2_wall_band_items = []
        self.level2_door_items = []
        self.level2_elevator_items = []
        for item in getattr(self, "level2_ending_items", []):
            self.canvas.delete(item)
        self.level2_ending_items = []
        self.level2_ending_layer_groups = {"dark": [], "puddles": [], "tables": [], "rubble": [], "end": []}
        self.level2_custom_blockers = []
        self.level2_is_ending_layout = False
        for item in getattr(self, "level2_elevator_doors", []):
            self.canvas.delete(item)
        self.level2_elevator_doors = []
        self.level2_elevator_phase = None
        self.level2_door_blockers = []
        self.level2_loop_index = 0
        self.loop_progress_previous = None
        self.loop_progress_elapsed = 5.0
        self.loop_progress_count = 0
        self.loop_progress_suppressed = False
        self.difficulty_awarded_stages = set()
        self.full_health_streak = 0.0
        self.full_health_kill_units = 0
        self.cleared_stages.clear()
        self.generate_random_map()
        self.add_tutorial_rooms()
        for outer, inner in getattr(self, "enemy_shapes", []):
            self.canvas.delete(outer)
            self.canvas.delete(inner)
        self.enemies = []
        self.enemy_shapes = []
        self.create_enemies()
        self.create_checkpoint_visuals()
        self.create_tutorial_scenery()
        self.rebuild_world_visuals()
        self.active_enemy_stage_ids = set(range(STAGES_PER_CHECKPOINT))
        self.update_tutorial_text()
        self.update_enemy_bar()

    def clear_level3_custom_items(self):
        for item in getattr(self,"level5_boss_hud",[]):
            self.canvas.delete(item)
        self.level5_boss_hud=[]
        self.level5_boss=None
        self.level5_boss_explosions=[]
        # Clear cached Sentry protection links as well as particle effects.
        # A Level 4 reset discards the enemy list before calling this helper.
        for item in getattr(self, "sentry_guard_line_items", set()):
            self.canvas.delete(item)
        self.sentry_guard_line_items = set()
        # Prevent lingering death particles when Level 4 is restarted or
        # replaced by a different level.
        for fx in getattr(self, "sentry_death_effects", []):
            self.canvas.delete(fx["ring"])
            for debris in fx["debris"]:
                self.canvas.delete(debris["item"])
        self.sentry_death_effects = []
        for particle in getattr(self, "sentry_fx_particles", []):
            self.canvas.delete(particle["item"])
        self.sentry_fx_particles = []
        for entry in getattr(self, "level3_scene_items", []):
            item = entry.get("item")
            if item is not None:
                self.canvas.delete(item)
        for item in getattr(self, "level3_tutorial_items", []):
            self.canvas.delete(item)
        self.level3_scene_items = []
        self.level3_tutorial_items = []
        for item in getattr(self, "level5_background_items", []):
            self.canvas.delete(item)
        self.level5_wall_background_entries=[]
        self.level5_background_items = []
        self.level3_tutorial_left_button = None
        self.level3_tutorial_right_button = None
        self.level3_tutorial_red_circle = None
        self.level3_tutorial_blue_circle = None
        self.level3_tutorial_colorblind_hex = None
        self.level3_tutorial_colorblind_star = None
        self.level3_tutorial_message = None

    def create_level3_scene_rect(self, rect, fill="#4a4a4a", outline="#000000", width=None, tags=()):
        item = self.canvas.create_rectangle(-1000, -1000, -900, -900,
            fill=fill, outline=outline, width=max(1, int((3 if width is None else width) * self.ui_scale)))
        self.level3_scene_items.append({"item": item, "kind": "rect", "rect": rect, "tags": set(tags)})
        return item

    def create_level3_scene_polygon(self, points, fill="#494949", outline="#050505", width=3, tags=()):
        item = self.canvas.create_polygon(*([-1000, -1000] * len(points)),
            fill=fill, outline=outline, width=max(1, int(width * self.ui_scale)))
        self.level3_scene_items.append({"item": item, "kind": "polygon", "points": points, "tags": set(tags)})
        return item

    def create_level3_scene_oval(self, rect, fill="#080808", outline="", width=1, tags=()):
        item = self.canvas.create_oval(-1000, -1000, -900, -900,
            fill=fill, outline=outline, width=max(1, int(width * self.ui_scale)))
        self.level3_scene_items.append({"item": item, "kind": "oval", "rect": rect, "tags": set(tags)})
        return item

    def add_level1_rubble_barrier(self, block_rect, horizontal=True, tags=()):
        """Draw a Level-1-style rubble pile and return its blocking rect."""
        x1, y1, x2, y2 = block_rect
        across = (y2 - y1) if horizontal else (x2 - x1)
        depth = (x2 - x1) if horizontal else (y2 - y1)
        cx0, cy0 = rect_center(block_rect)
        for ox, oy, wfactor, hfactor, angle in LEVEL1_RUBBLE_SLAB_SPECS:
            dx, dy = ox * across, oy * depth
            if horizontal:
                bx, by = cx0 - dy, cy0 + dx
                rotation = math.radians(angle + 90)
            else:
                bx, by = cx0 + dx, cy0 + dy
                rotation = math.radians(angle)
            hw, hh = across * wfactor * .5, depth * hfactor * .5
            co, si = math.cos(rotation), math.sin(rotation)
            points = [(bx + px * co - py * si, by + px * si + py * co)
                      for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
            self.create_level3_scene_polygon(points, fill="#303030",
                outline="#050505", width=3, tags=set(tags))
        return block_rect

    def build_level3_t_ending(self, center_x, top, bottom, level4=False):
        """Create the Level 3 ending T-road and its Level 4 counterpart.

        The Level 3 T has 1200-unit-wide west/east arms, matching the
        north/south road, and longer dead ends.  Keep the Level 4 starting
        layout unchanged; it intentionally has a smaller crossroad.
        """
        cx = center_x
        road_width = LEVEL3_ROAD_SECTION_WIDTH
        left = cx - road_width * 0.5
        right = cx + road_width * 0.5

        if level4:
            # Preserve the original Level 4 entrance geometry.
            cross_y1, cross_y2 = top + 185.0, top + 635.0
            cross = (left - 180.0, cross_y1, right + 180.0, cross_y2)
            upper_stem = (left, cross_y2 - 40.0, right, top + 1140.0)
            lower_stem = (left, top + 1100.0, right, bottom + 35.0)
            left_block = (cross[0] + 110.0, cross_y1 + 5.0,
                          cross[0] + 230.0, cross_y2 - 5.0)
            right_block = (cross[2] - 230.0, cross_y1 + 5.0,
                           cross[2] - 110.0, cross_y2 - 5.0)
        else:
            # Full road-width (1200) side arms, 650 units past each edge.
            # The T stays within the 1800-unit-long ending road section.
            cross_y1 = top + 185.0
            cross_y2 = cross_y1 + road_width
            extension = 650.0
            cross = (left - extension, cross_y1,
                     right + extension, cross_y2)
            upper_stem = (left, cross_y2 - 40.0, right, top + 1550.0)
            lower_stem = (left, top + 1510.0, right, bottom + 35.0)
            # Keep the barricades inside the expanded camera view; floor
            # continues beyond them to make both fake roads visibly longer.
            # Extend their hitboxes slightly beyond both curb edges.
            left_block = (left - 255.0, cross_y1 - 16.0,
                          left - 105.0, cross_y2 + 16.0)
            right_block = (right + 105.0, cross_y1 - 16.0,
                           right + 255.0, cross_y2 + 16.0)

        # The smaller northern exit is kept separate from the 1200-wide T.
        small_width = 330.0  # Standard Level 1 / Level 4 entrance width.
        # Level 3: extend the small northern ending path 650 more units,
        # moving the completion marker forward with it. The additional floor
        # beyond the marker retains its original visual overrun.
        original_north_top = top - (650.0 if level4 else 225.0)
        forward_extension = 0.0 if level4 else 650.0
        north_top = (original_north_top if level4
                     else original_north_top - 1400.0 - forward_extension)
        north_end = (cross_y1 + 16.0) if level4 else (cross_y1 + 240.0)
        north = (cx - small_width/2, north_top,
                 cx + small_width/2, north_end)
        # The narrow approach lies *under* the T-road wherever they overlap.
        # This order controls both the terrain Canvas rectangles and the
        # level3_scene_items relayer (which raises them in creation order).
        floors = [north, lower_stem, upper_stem, cross]

        # Match the combat road's actual #5f5f5f surface, not the older
        # #484848 ending asphalt.  Level 4 retains its original palette.
        road_fill = "#484848" if level4 else "#5f5f5f"
        for floor in floors:
            # Only the narrow northern spur takes the Level 4 entrance's
            # sidewalk gray. The T-road retains its own #5f5f5f asphalt.
            self.create_level3_scene_rect(floor,
                fill=MAP_FLOOR_COLOR if floor == north else road_fill,
                outline="", width=1, tags={"floor_detail"})
            if not level4:
                self.decorate_level3_ground(floor, dark_surface=(floor != north))

        # Raised curb details.  West/east arm curbs follow the new width.
        self.create_level3_scene_rect((left,lower_stem[1],left+24,bottom),
                                      fill="#858585",outline="",tags={"floor_detail"})
        self.create_level3_scene_rect((right-24,lower_stem[1],right,bottom),
                                      fill="#858585",outline="",tags={"floor_detail"})
        self.create_level3_scene_rect((cross[0],cross_y1,cross[2],cross_y1+20),
                                      fill="#858585",outline="",tags={"floor_detail"})
        # A plain entrance spur has no contrasting road curb at its end.

        # Markings are placed in the portions of the junction where they
        # do not cut through the main east/west intersection.
        dash_positions = ((top+890,top+1270,top+1640) if level4
                          else (top+1495,top+1680))
        for yy in dash_positions:
            if yy + 105.0 < bottom:
                self.create_level3_scene_rect((cx-12,yy,cx+12,yy+105),
                    fill="#f2f2f2",outline="",tags={"floor_detail"})
        mark_y = ((cross_y1 + 207.0) if level4
                  else (cross_y1 + cross_y2)*0.5 - 10.0)
        for x in (cross[0]+150, cross[2]-350):
            self.create_level3_scene_rect((x,mark_y,x+200,mark_y+20),
                                          fill="#f2f2f2",outline="",tags={"floor_detail"})

        # Level 1's six rotated concrete pieces; each collider seals the
        # entire width of the branch even if the artwork has small gaps.
        blockers=[left_block,right_block]
        if level4:
            blockers.append((north[0]-12, top-215, north[2]+12, top-115))
        else:
            # Keep the terminal rubble ahead of the shifted orange marker,
            # at the same relative distance as before the extension.
            forward_block=(north[0]-12.0, original_north_top-1020.0-forward_extension,
                           north[2]+12.0, original_north_top-920.0-forward_extension)
            blockers.append(forward_block)
            self.level3_forward_blocker_rect = forward_block
        for bi,block in enumerate(blockers):
            x1,y1,x2,y2=block
            horizontal=bi<2
            across=y2-y1 if horizontal else x2-x1
            depth=x2-x1 if horizontal else y2-y1
            cx0,cy0=rect_center(block)
            for ox,oy,wfactor,hfactor,angle in LEVEL1_RUBBLE_SLAB_SPECS:
                dx,dy=ox*across,oy*depth
                if horizontal:
                    bx,by=cx0-dy,cy0+dx
                    rotation=math.radians(angle+90)
                else:
                    bx,by=cx0+dx,cy0+dy
                    rotation=math.radians(angle)
                hw,hh=across*wfactor*.5,depth*hfactor*.5
                co,si=math.cos(rotation),math.sin(rotation)
                points=[(bx+px*co-py*si,by+px*si+py*co)
                        for px,py in ((-hw,-hh),(hw,-hh),(hw,hh),(-hw,hh))]
                self.create_level3_scene_polygon(points,fill="#303030",
                    outline="#050505",width=3,tags={"ending_rubble"})

        # Move the exit forward (north) with the extra pathway length.
        exit_half_width = 114.0 * (small_width / 250.0)
        exit_region=(cx-exit_half_width,original_north_top+15-forward_extension,
                     cx+exit_half_width,original_north_top+233-forward_extension)
        self.create_level3_scene_rect(exit_region,fill="",outline="",
                                     width=0,tags={"ending_exit"})
        return floors,blockers,exit_region

    def update_level3_exit_animation(self, dt):
        """Move the player to the exit while returning to the ordinary camera/fog."""
        data = self.level3_exit_animation
        if data is None:
            return
        data["elapsed"] = min(2.4,data["elapsed"]+dt)
        fraction=data["elapsed"]/2.4
        ease=fraction*fraction*(3-2*fraction)
        lerp=lambda a,b:a+(b-a)*ease
        ex,ey=rect_center(self.level3_ending_exit_rect)
        self.player_x=lerp(data["player_x"],ex)
        self.player_y=lerp(data["player_y"],ey)
        self.level3_road_camera_x=lerp(data["camera_x"],ex)
        self.level3_road_camera_y=lerp(data["camera_y"],ey)
        self.apply_level3_viewport(lerp(data["width"],self.main_size),
                                   lerp(data["height"],self.main_size))
        self.world_to_pixel=lerp(data["scale"],self.ui_scale)
        self.level3_road_zoom=self.world_to_pixel/self.ui_scale
        self.player_center_x=self.level3_view_width*.5 + (
            self.player_x-self.level3_road_camera_x)*self.world_to_pixel
        self.player_center_y=self.level3_view_height*.5 + (
            self.player_y-self.level3_road_camera_y)*self.world_to_pixel
        self.sync_level3_player_camera(self.level3_road_zoom)
        # Match the fog mask to the shrinking viewport: don't draw a small
        # tutorial mask in the middle of an otherwise uncovered large window.
        use_original_fog = (fraction >= .85)
        self.canvas.itemconfigure(self.darkness_overlay,
            image=self.darkness_image if use_original_fog else self.level3_ending_fog_image,
            state="normal")
        self.canvas.coords(self.darkness_overlay,
                           self.level3_view_width*.5,self.level3_view_height*.5)
        if fraction >= 1.0:
            self.level3_exit_animation=None
            self.level3_road_active=False
            self.level3_camera_barrier_rects=[]
            self.begin_level_exit(4)

    def spawn_level3_tutorial_enemy(self, x, y, color_key, stage_id):
        enemy = {
            "kind": "tutorial", "base_hp": LEVEL3_TUTORIAL_BASE_HP,
            "max_hp": self.scaled_enemy_health(LEVEL3_TUTORIAL_BASE_HP),
            "hp": self.scaled_enemy_health(LEVEL3_TUTORIAL_BASE_HP),
            "alerted": False, "outside_time": 0.0, "attack": None,
            "attack_time": 0.0, "attack_cooldown": random.uniform(0.5, 1.1),
            "aim_x": 0.0, "aim_y": 0.0, "attack_dir": (1.0, 0.0),
            "dodge_left": 0, "dash_left": 0, "projectiles": [],
            "attack_warning": False, "x": x, "y": y, "vx": 0.0, "vy": 0.0,
            "move_time": 0.0, "next_burst": random.uniform(BURST_INTERVAL_MIN, BURST_INTERVAL_MAX),
            "stage": stage_id, "alive": True, "death_time": 0.0,
            "death_duration": ENEMY_DEATH_DURATION, "death_vx": 0.0, "death_vy": 0.0,
            "color_key": color_key, "cb_icon": None,
        }
        self.enemies.append(enemy)
        outer = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_OUTER, outline="", state="hidden")
        inner = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_INNER, outline="", state="hidden")
        self.enemy_shapes.append((outer, inner))

    def open_level3_right_path(self):
        if getattr(self, "level3_right_path_open", False):
            return
        self.level3_right_path_open = True
        blocker = getattr(self, "level3_right_blocker_rect", None)
        if blocker is not None:
            self.level2_custom_blockers = [rect for rect in self.level2_custom_blockers if rect != blocker]
        for entry in getattr(self, "level3_scene_items", []):
            if "right_blocker" in entry.get("tags", set()):
                self.canvas.itemconfigure(entry["item"], state="hidden")

    def update_level3_scene_items(self):
        for entry in getattr(self, "level3_scene_items", []):
            item = entry["item"]
            hidden = (("level4_unlocked_blocker" in entry["tags"])
                      or (bool({"right_blocker", "dark_until_open"} & entry["tags"])
                       and getattr(self, "level3_right_path_open", False))
                      or (bool({"road_back_barrier", "road_return_zone"} & entry["tags"])
                          and not getattr(self, "level3_road_active", False))
                      or entry.get("level5_depth_hidden", False)
                      or ("level5_exit_mesh" in entry["tags"]
                          and not getattr(self, "level5_exit_bridge_visible", False)))
            self.canvas.itemconfigure(item, state="hidden" if hidden else "normal")
            if entry["kind"] == "polygon":
                coords = []
                for wx, wy in entry["points"]:
                    sx, sy = self.world_to_screen(wx, wy)
                    coords.extend((sx, sy))
                self.canvas.coords(item, *coords)
            else:
                x1, y1, x2, y2 = entry["rect"]
                a, b = self.world_to_screen(x1, y1)
                c, d = self.world_to_screen(x2, y2)
                self.canvas.coords(item, a, b, c, d)

    def update_level3_tutorial_overlay(self):
        """Draw Level 3's mouse lesson, selected bullet color and click feedback.

        Keep the icon above world/fog layers and reuse the same Canvas items
        throughout play. The left and right mouse halves illuminate separately.
        In normal mode, small side circles show the selected red/blue ammo. In
        colorblind mode, larger orange and purple symbols replace the side dots.
        """
        visible = (self.current_level == 3
                   and not getattr(self, "in_menu", True)
                   and not getattr(self, "level3_right_path_open", False))
        items = self.level3_tutorial_items
        if not visible:
            for item in items:
                self.canvas.itemconfigure(item, state="hidden")
            return

        if not items:
            u = self.ui_scale
            mid = self.main_size / 2.0
            top = max(36.0 * u, self.main_size * 0.085)
            mx, my = mid, top + 64.0 * u
            stroke = max(3, int(round(5 * u)))

            end_angle = math.asin(6.0 / 53.0)
            def button_half(right):
                points = [(mx, my - 53*u)]
                finish = end_angle if right else math.pi - end_angle
                for step in range(1, 41):
                    angle = math.pi/2 + (finish - math.pi/2) * step/40
                    points.append((mx + 35*u*math.cos(angle),
                                   my - 53*u*math.sin(angle)))
                points.append((mx, my - 6*u))
                return self.canvas.create_polygon(
                    *[value for point in points for value in point],
                    fill="", outline="")

            left_button = button_half(False)
            right_button = button_half(True)

            indicator_radius = 14.0 * u
            indicator_offset = 80.0 * u
            indicator_y = my - 8.0 * u
            red_circle = self.canvas.create_oval(
                mx-indicator_offset-indicator_radius, indicator_y-indicator_radius,
                mx-indicator_offset+indicator_radius, indicator_y+indicator_radius,
                fill="", outline=COLOR_BULLET_RED, width=max(2, int(3*u)))
            blue_circle = self.canvas.create_oval(
                mx+indicator_offset-indicator_radius, indicator_y-indicator_radius,
                mx+indicator_offset+indicator_radius, indicator_y+indicator_radius,
                fill="", outline=COLOR_BULLET_BLUE, width=max(2, int(3*u)))

            outer = self.canvas.create_oval(
                mx-39*u, my-58*u, mx+39*u, my+58*u,
                fill="", outline="#d8d8d8", width=stroke)
            seam = self.canvas.create_line(
                mx-37*u, my-6*u, mx+37*u, my-6*u,
                fill="#d8d8d8", width=stroke)
            divider = self.canvas.create_line(
                mx, my-54*u, mx, my-6*u,
                fill="#d8d8d8", width=stroke)
            wheel = self.canvas.create_oval(
                mx-5*u, my-40*u, mx+5*u, my-22*u,
                fill="#d8d8d8", outline="", stipple="gray50")

            # Colorblind-only icons are placed left/right exactly like the
            # normal-mode circles; do not alter the normal dots themselves.
            cb_hex = self.canvas.create_polygon(
                *regular_polygon_points(mx-indicator_offset, indicator_y, 17.0*u, 6),
                fill="", outline=COLORBLIND_BULLET_RED,
                width=max(2, int(3*u)), state="hidden")
            cb_star = self.canvas.create_polygon(
                *four_point_star_points(mx+indicator_offset, indicator_y, 18.0*u, 6.5*u),
                fill="", outline=COLORBLIND_BULLET_BLUE,
                width=max(2, int(3*u)), state="hidden")

            # Mouse lesson text is below the top-screen mouse icons.
            label_y = my + 94.0*u
            shadow = self.canvas.create_text(
                mid+2*u, label_y+2*u, text="", fill="#151515",
                font=("Arial", max(16, int(24*u)), "bold"))
            label = self.canvas.create_text(
                mid, label_y, text="", fill="#f0f0f0",
                font=("Arial", max(16, int(24*u)), "bold"))

            items = [left_button, right_button, red_circle, blue_circle, cb_hex, cb_star,
                     outer, seam, divider, wheel, shadow, label]
            self.level3_tutorial_items = items
            self.level3_tutorial_left_button = left_button
            self.level3_tutorial_right_button = right_button
            self.level3_tutorial_red_circle = red_circle
            self.level3_tutorial_blue_circle = blue_circle
            self.level3_tutorial_colorblind_hex = cb_hex
            self.level3_tutorial_colorblind_star = cb_star
            self.level3_tutorial_message = label

        self.canvas.itemconfigure(
            self.level3_tutorial_left_button,
            fill="#f2f2f2" if getattr(self, "mouse_held", False) else "")
        self.canvas.itemconfigure(
            self.level3_tutorial_right_button,
            fill="#f2f2f2" if (getattr(self, "right_mouse_held", False)
                                   or getattr(self, "weapon_swap_remaining", 0.0) > 0)
                 else "")

        if self.colorblind_mode:
            self.canvas.itemconfigure(self.level3_tutorial_red_circle, state="hidden")
            self.canvas.itemconfigure(self.level3_tutorial_blue_circle, state="hidden")
            # Both shapes stay visible; only the currently selected ammo
            # type is filled, matching normal mode's indicator behavior.
            self.canvas.itemconfigure(self.level3_tutorial_colorblind_hex,
                state="normal", outline=COLORBLIND_BULLET_RED,
                fill=COLORBLIND_BULLET_RED if self.current_bullet_color == "red" else "")
            self.canvas.itemconfigure(self.level3_tutorial_colorblind_star,
                state="normal", outline=COLORBLIND_BULLET_BLUE,
                fill=COLORBLIND_BULLET_BLUE if self.current_bullet_color == "blue" else "")
        else:
            self.canvas.itemconfigure(self.level3_tutorial_colorblind_hex, state="hidden")
            self.canvas.itemconfigure(self.level3_tutorial_colorblind_star, state="hidden")
            self.canvas.itemconfigure(
                self.level3_tutorial_red_circle, state="normal", outline=COLOR_BULLET_RED,
                fill=COLOR_BULLET_RED if self.current_bullet_color == "red" else "")
            self.canvas.itemconfigure(
                self.level3_tutorial_blue_circle, state="normal", outline=COLOR_BULLET_BLUE,
                fill=COLOR_BULLET_BLUE if self.current_bullet_color == "blue" else "")

        message = self.tr("tutorial_swap")
        for item in items:
            if item not in (self.level3_tutorial_red_circle, self.level3_tutorial_blue_circle,
                            self.level3_tutorial_colorblind_hex, self.level3_tutorial_colorblind_star):
                self.canvas.itemconfigure(item, state="normal")
        self.canvas.itemconfigure(items[-2], text=message)
        self.canvas.itemconfigure(items[-1], text=message)
        for item in items:
            self.canvas.tag_raise(item)

    def level3_effect_scale(self):
        """Project bullets, dash ghosts, and particles at the current camera scale.

        Level 5 has a smoothly changing world-to-pixel scale on arena entry.
        A fixed UI scale makes its effects much larger than the player.
        """
        if self.current_level == 5:
            return self.world_to_pixel * self.camera_zoom
        return self.world_to_pixel if self.current_level == 3 else self.ui_scale

    def create_level3_progress_ui(self):
        """Single reusable 11-step road progress bar based on the reference art."""
        self.level3_progress_items = []
        def item(method, *args, **kwargs):
            result = method(*args, state="hidden", **kwargs)
            self.level3_progress_items.append(result)
            return result
        self.level3_progress_back = item(self.canvas.create_rectangle, 0,0,0,0,
            fill="#050505", outline="#050505", width=2)
        self.level3_progress_track = item(self.canvas.create_rectangle, 0,0,0,0,
            fill="#f71925", outline="")
        self.level3_progress_done = item(self.canvas.create_rectangle, 0,0,0,0,
            fill="#05a9f0", outline="")
        # The last segment is an orange destination, never a red combat segment.
        self.level3_progress_final = item(self.canvas.create_rectangle, 0,0,0,0,
            fill="#ff812b", outline="")
        self.level3_progress_ticks = [item(self.canvas.create_rectangle,0,0,0,0,
            fill="#050505",outline="") for _ in range(LEVEL3_ROAD_TOTAL_SECTIONS-1)]
        self.level3_progress_arrow = item(self.canvas.create_polygon,0,0,0,0,0,0,
            fill="#02b8ff",outline="#050505",width=max(2,int(3*self.ui_scale)))

    def update_level3_progress_ui(self):
        if not hasattr(self, "level3_progress_items"):
            return
        if (self.current_level != 3 or self.in_menu or
                not self.level3_road_active or self.endless_mode):
            # Endless mode replaces the entire vertical road meter with the
            # persistent, translated two-line round counter.
            for item in self.level3_progress_items:
                self.canvas.itemconfigure(item,state="hidden")
            return
        dt=max(0.0,min(self.frame_dt,0.05))
        self.level3_progress_intro=min(1.0,self.level3_progress_intro+dt/0.85)
        t=self.level3_progress_intro
        ease=1.0-(1.0-t)**3
        u=self.ui_scale
        width=self.level3_view_width
        height=self.level3_view_height
        panel_w=max(22.0,36.0*u)
        panel_h=min(460.0*u,height*.55)
        pad=max(16.0,23.0*u)
        left=width-pad-panel_w+(1.0-ease)*(panel_w+pad+80*u)
        right=left+panel_w
        y1=(height-panel_h)*.5
        y2=y1+panel_h
        border=max(4.0,5.0*u)
        self.canvas.coords(self.level3_progress_back,left-border,y1-border,
                           right+border,y2+border)
        self.canvas.coords(self.level3_progress_track,left,y1,right,y2)
        section_h=panel_h/LEVEL3_ROAD_TOTAL_SECTIONS
        # Animate the completed blue area AND arrow together with the 5-second
        # camera pan. The stage ID switches immediately for enemy preloading,
        # but visual progress must not jump before the camera has arrived.
        count=float(max(0,min(self.level3_road_stage,LEVEL3_ROAD_COMBAT_SECTIONS)))
        pan=getattr(self,"level3_pan",None)
        if pan is not None:
            previous=float(max(0,min(pan.get("previous_stage",self.level3_road_stage),
                                     LEVEL3_ROAD_COMBAT_SECTIONS)))
            portion=clamp(pan.get("elapsed",0.0)/max(.001,self.level3_pan_duration),0.0,1.0)
            smooth=portion*portion*(3.0-2.0*portion)
            count=previous+(count-previous)*smooth
        self.canvas.coords(self.level3_progress_done,left,y2-count*section_h,right,y2)
        self.canvas.coords(self.level3_progress_final,left,y1,right,y1+section_h)
        for index,tick in enumerate(self.level3_progress_ticks,1):
            yy=y2-index*section_h
            self.canvas.coords(tick,left,yy-max(2,2*u),left+panel_w*.42,yy+max(2,2*u))
        indicator_y=y2-(count+.5)*section_h
        arrow_size=max(13,16*u)
        arrow_x=left-max(14,18*u)
        self.canvas.coords(self.level3_progress_arrow,
            arrow_x-arrow_size,indicator_y-arrow_size*.75,
            arrow_x-arrow_size,indicator_y+arrow_size*.75,
            arrow_x+arrow_size*.12,indicator_y)
        for element in self.level3_progress_items:
            self.canvas.itemconfigure(element,state="normal")
            self.canvas.tag_raise(element)

    def prepare_level3_road_fog(self):
        """One small alpha mask enlarged once; reuse it for all road stages.

        The visible fog starts at 90% and ends at 110% of the portrait
        viewport's half-height, making only the outer screen edge dim.
        It replaces tutorial fog immediately when entering the main road.
        """
        if self.level3_road_fog_image is not None:
            return
        target_w,target_h=self.level3_target_window
        factor=5
        full_size=max(target_w,target_h)
        small_size=max(64,math.ceil(full_size/factor))
        clear_radius=(target_h*.5*.90)/factor
        end_radius=(target_h*.5*1.10)/factor
        small=make_radial_darkness_image(self.main_window,small_size,
            clear_radius,end_radius,max_alpha=244)
        self.level3_road_fog_image=small.zoom(factor,factor)

    def prepare_level3_ending_fog(self):
        """Cache the square ending fog using its new 1800x1800 viewport size.

        The regular road mask is 1500x1800, while this one is square and
        fades from 88% to 113% of the new viewport's half-width.
        """
        if self.level3_ending_fog_image is not None:
            return
        target_w, target_h = self.level3_ending_window
        factor = 5
        full_size = max(target_w, target_h)
        small_size = max(64, math.ceil(full_size / factor))
        small = make_radial_darkness_image(self.main_window, small_size,
            target_w * .5 * .88 / factor,
            target_w * .5 * 1.13 / factor, max_alpha=244)
        self.level3_ending_fog_image = small.zoom(factor, factor)

    def level3_ranged_attacks_suspended(self):
        """Prevent all new or continuing ranged attacks during stage camera pans."""
        return (self.current_level == 3 and self.level3_road_active
                and self.level3_pan is not None)

    def count_level3_road_enemies(self, stage_id, alive_only=False):
        """Count each three-member swarm pack as ONE logical road enemy.

        A pack is alive until its last member is defeated. This makes seven
        spawn slots per section correspond to seven enemies, not seven bodies.
        """
        units = set()
        for enemy in self.enemies:
            if enemy.get("stage") != stage_id:
                continue
            if alive_only and not enemy.get("alive", False):
                continue
            group_id = enemy.get("group_id")
            key = ("swarm", group_id) if enemy.get("kind") == "swarm" and group_id is not None else ("single", id(enemy))
            units.add(key)
        return len(units)

    def level3_road_attack_permissions(self):
        """Select up to three nearest melee UNITS; permit every ranged foe.

        Swarm packs rank as one melee unit, using their nearest living member
        to compute distance. The same three-second selection timer applies.
        """
        if self.current_level != 3 or not self.level3_road_active:
            return set(), set()
        stage_id = self.level3_road_sections[self.level3_road_stage]["stage_id"]
        living = [e for e in self.enemies if e.get("alive", False) and e.get("stage") == stage_id]
        def distance_squared(enemy):
            return (enemy["x"] - self.player_x)**2 + (enemy["y"] - self.player_y)**2

        close_groups = {}
        for enemy in living:
            if enemy.get("kind") not in ("close", "fencer", "swarm"):
                continue
            group_id = enemy.get("group_id")
            key = ("swarm", group_id) if enemy.get("kind") == "swarm" and group_id is not None else ("single", id(enemy))
            close_groups.setdefault(key, []).append(enemy)
        closest_groups = sorted(close_groups.values(), key=lambda members: min(distance_squared(e) for e in members))
        allowed_close = {id(e) for members in closest_groups[:LEVEL3_MAX_CLOSE_ATTACKERS] for e in members}
        allowed_ranged = {id(e) for e in living if e.get("kind") in ("ranged", "slasher")}
        return allowed_close, allowed_ranged

    def enforce_level3_attack_limits(self):
        """Refresh nearest melee groups every 3 s; never cap ranged count."""
        if self.current_level != 3 or not self.level3_road_active:
            return
        self.level3_attack_update_timer -= self.frame_dt
        # Ranged enemies must stop immediately on transition, not on the next
        # scheduled three-second ranking tick.
        if self.level3_pan is not None:
            self.level3_road_attack_ranged.clear()
            for enemy in self.enemies:
                if enemy.get("kind") in ("ranged", "slasher"):
                    enemy["attack"] = None
                    enemy["attack_time"] = 0.0
                    enemy["attack_hit_timer"] = 0.0
                    enemy.get("projectiles", []).clear()
        if self.level3_attack_update_timer > 0.0:
            return
        self.level3_attack_update_timer = 3.0
        if self.level3_pan is None:
            self.level3_road_attack_close, self.level3_road_attack_ranged = self.level3_road_attack_permissions()
        else:
            self.level3_road_attack_close, self.level3_road_attack_ranged = set(), set()
        for enemy in self.enemies:
            kind = enemy.get("kind")
            if kind not in ("close", "fencer", "swarm", "ranged", "slasher"):
                continue
            allowed = (self.level3_road_attack_close if kind in ("close", "fencer", "swarm")
                       else self.level3_road_attack_ranged)
            if id(enemy) not in allowed:
                enemy["attack"] = None
                enemy["attack_time"] = 0.0
                enemy["attack_hit_timer"] = 0.0
                enemy.get("projectiles", []).clear()
                enemy["l2_spin_pulses"] = []
                enemy["l2_dashing"] = 0.0

    def apply_level3_viewport(self, width, height):
        """Stretch Canvas/window and keep fixed HUD widgets inside its edges."""
        width=int(round(width));height=int(round(height))
        if (width,height)==(self.level3_view_width,self.level3_view_height):
            return
        if (width,height)!=(self.window_width,self.window_height):
            self.set_main_window_size(width,height)
            self.canvas.configure(width=width,height=height)
        self.level3_view_width=width
        self.level3_view_height=height
        right_pad=max(10,int(round(14*self.ui_scale)))
        font_h=max(16,int(round(24*self.ui_scale)))
        right=width-right_pad
        left=right-self.status_bar_width
        bottom=height-right_pad-font_h-max(8,int(round(10*self.ui_scale)))
        top=bottom-self.status_bar_height
        self.status_bar_left=left;self.status_bar_right=right
        self.status_bar_top=top;self.status_bar_bottom=bottom
        self.canvas.coords(self.status_bar_bg,left,top,right,bottom)
        self.canvas.coords(self.ammo_text,right,height-right_pad)
        self.canvas.coords(self.ammo_shadow,right+2,height-right_pad+2)
        cx=right-max(12,20*self.ui_scale)
        cy=top-max(15,22*self.ui_scale)
        radius=max(9,13*self.ui_scale)
        self.canvas.coords(self.hud_bullet_icon_hex,*regular_polygon_points(cx,cy,radius,6,0))
        self.canvas.coords(self.hud_bullet_icon_star,*four_point_star_points(cx,cy,radius,radius*0.40,0))
        # Enemy bar is regenerated each frame; hearts are based on saved positions.
        new_offset=height-self.main_size
        old_offset=getattr(self,"level3_hud_vertical_offset",0.0)
        diff=new_offset-old_offset
        if abs(diff)>.001:
            for item,base in self.combat_hud_heart_base.items():
                self.combat_hud_heart_base[item]=[v+(diff if j%2 else 0) for j,v in enumerate(base)]
        self.level3_hud_vertical_offset=new_offset
        if hasattr(self,"level3_complete_text"):
            self.canvas.coords(self.level3_complete_text,width/2,height/2)
        if self.death_overlays:
            self.canvas.coords(self.death_overlays[0],0,0,width,height)

    def reset_level3_viewport(self):
        if hasattr(self,"canvas") and hasattr(self,"status_bar_bg"):
            # Reset the Level 5 outside-void backdrop when switching levels.
            self.canvas.configure(bg=MAIN_BG)
            self.apply_level3_viewport(self.main_size,self.main_size)
            if hasattr(self,"darkness_image"):
                self.canvas.itemconfigure(self.darkness_overlay,image=self.darkness_image,state="normal")
                self.canvas.coords(self.darkness_overlay,self.main_size/2,self.main_size/2)
        self.level3_road_transition=0.0
        self.level3_progress_intro=0.0
        self.level3_pan=None

    def restore_standard_player_view(self):
        """Discard an old Level 3/5 camera scale before starting another level.

        Resizing the menu window alone does not update the combat viewport or
        resize the existing player sprites/gun/dash UI. Reset all three together
        so a previously zoomed-out arena cannot affect the next selected level.
        """
        self.reset_level3_viewport()
        self.level3_view_width = self.main_size
        self.level3_view_height = self.main_size
        self.canvas.configure(width=self.main_size, height=self.main_size)
        self.world_to_pixel = self.ui_scale
        self.camera_zoom = 1.0
        self.level3_road_zoom = 1.0
        self.player_center_x = self.main_size * 0.5
        self.player_center_y = self.main_size * 0.5
        self.sync_level3_player_camera(1.0)

    def level3_camera_barriers(self):
        """Two invisible, camera-following barriers across the full road.

        As shown by the red bands in the reference, each collider is exactly
        1500 world units wide and 100 high, extending beyond the 1200-unit
        road on both sides. The bands sit at the upper and lower ends of the
        visible road viewport, and move with camera pans and zooming.
        The blue region is the playable road between them; the indigo entry
        failsafe remains separate on the western connecting passage.
        """
        if self.current_level != 3 or not self.level3_road_active:
            return []
        center_x = self.level3_road_center_x
        center_y = self.level3_road_camera_y
        half_width = 750.0
        # While the viewport stretches to the 1500x1800 road design, the
        # collision bands stay on its ACTUAL visible top/bottom edges.
        half_view = self.level3_view_height / (2.0 * max(0.001, self.world_to_pixel))
        depth = 100.0
        return [
            (center_x-half_width, center_y-half_view,
             center_x+half_width, center_y-half_view+depth),
            (center_x-half_width, center_y+half_view-depth,
             center_x+half_width, center_y+half_view),
        ]

    def level3_player_walkable(self, x, y, radius):
        """Terrain collision plus camera-attached upper/lower screen barriers.

        If a five-second camera pan passes a stationary player, allow that
        player to move back *toward* the view's playable area. This avoids a
        soft lock without dragging or teleporting the player with the camera.
        """
        if not self.point_is_walkable(x, y, radius):
            return False
        if self.current_level != 3 or not self.level3_road_active:
            return True
        barriers = self.level3_camera_barrier_rects
        if len(barriers) != 2:
            return True
        top_limit = barriers[0][3] + radius
        bottom_limit = barriers[1][1] - radius
        # Stay inside the bands; if a pan left us outside, recovery is allowed.
        if y < top_limit and y < self.player_y - 0.0001:
            return False
        if y > bottom_limit and y > self.player_y + 0.0001:
            return False
        return True

    def push_player_into_level3_view(self, dt):
        """Push a lagging player toward the safe area between camera bands.

        The camera alone can move by 1800 units during a five-second pan. The
        player isn't carried with it; only an out-of-view player is gently
        pushed back by the moving top or bottom barrier. This happens every
        frame, even with no movement key pressed.
        """
        if not self.level3_road_active or self.death_phase is not None:
            return
        if len(self.level3_camera_barrier_rects) != 2:
            return
        top_strip, bottom_strip = self.level3_camera_barrier_rects
        margin = self.player_world_radius + 3.0
        top_limit = top_strip[3] + margin
        bottom_limit = bottom_strip[1] - margin
        if top_limit >= bottom_limit:
            return
        target = clamp(self.player_y, top_limit, bottom_limit)
        if abs(target - self.player_y) < 0.001:
            return
        # Faster than normal movement, so pushing still works if the user
        # holds a direction against the advancing camera boundary.
        push_speed = max(700.0, self.move_speed * 2.8)
        delta = clamp(target - self.player_y, -push_speed * dt, push_speed * dt)
        proposed_y = self.player_y + delta
        if self.point_is_walkable(self.player_x, proposed_y, self.player_world_radius):
            self.player_y = proposed_y

    def update_level3_road_loop(self):
        """Stream ten combat roads and the ending, or endless northbound roads.

        Camera pans take five seconds and never modify player coordinates.
        """
        if self.current_level != 3 or self.in_menu or not self.level3_road_sections:
            return
        first = self.level3_road_sections[0]["rect"]
        if (not self.level3_road_active and self.level3_right_path_open
                and self.player_x >= self.level3_road_entry_x
                and first[0] <= self.player_x <= first[2]
                and first[1] <= self.player_y <= first[3]):
            self.level3_road_active = True
            self.prepare_level3_road_fog()
            self.level3_progress_intro=0.0
            self.level3_road_stage = 0
            self.level3_checkpoint_stage = 0
            self.level2_custom_blockers=[b for b in self.level2_custom_blockers
                if b not in self.level3_entry_guards]
            self.level3_attack_update_timer=0.0
            self.level3_road_transition = 0.0
            self.level3_road_camera_x = self.player_x
            self.level3_road_camera_y = self.player_y
            if self.level3_road_barrier_rect not in self.level2_custom_blockers:
                self.level2_custom_blockers.append(self.level3_road_barrier_rect)
            self.player_x = max(self.player_x, self.level3_road_barrier_rect[2] + self.player_world_radius + 12)
            self.spawn_level3_road_section(0)
            if self.endless_mode:
                # Round 1 is the FIRST playable road section, not its first clear.
                self.level3_endless_section_count = 1
                self.announce_loop_progress(1)
            self.update_enemy_bar()

        if not self.level3_road_active:
            self.world_to_pixel = self.ui_scale
            self.player_center_x = self.main_size * 0.5
            self.player_center_y = self.main_size * 0.5
            self.level3_camera_barrier_rects = []
            # Retain the original tutorial fog.
            self.canvas.itemconfigure(self.darkness_overlay,
                image=self.darkness_image,state="normal")
            self.canvas.coords(self.darkness_overlay,self.main_size*.5,self.main_size*.5)
            self.sync_level3_player_camera(1.0)
            return

        # A triggered ending animates the player and camera toward the exit;
        # do not let the regular section tracker override these positions.
        if self.level3_exit_animation is not None:
            self.update_level3_exit_animation(min(0.05,max(0.0,self.frame_dt)))
            return

        # The ending's enlarged square viewport needs its own fog radius.
        # Both masks are generated lazily and reused on restart/respawn.
        in_ending = (not self.endless_mode and
                     self.level3_road_stage == LEVEL3_ROAD_COMBAT_SECTIONS)
        if in_ending:
            self.prepare_level3_ending_fog()
            active_fog = self.level3_ending_fog_image
        else:
            self.prepare_level3_road_fog()
            active_fog = self.level3_road_fog_image
        self.canvas.itemconfigure(self.darkness_overlay,
            image=active_fog,state="normal")
        self.canvas.coords(self.darkness_overlay,
            self.level3_view_width*.5,self.level3_view_height*.5)

        # Keep the death fade stationary until the checkpoint is restored.
        if self.death_phase is not None:
            return

        dt = min(0.05, max(0.0, self.frame_dt))
        self.level3_road_transition = min(1.0, self.level3_road_transition + dt / 1.8)
        fraction = self.level3_road_transition
        eased = fraction * fraction * (3.0 - 2.0 * fraction)
        road_w, road_h = self.level3_target_window
        if in_ending:
            self.level3_ending_resize_progress = min(1.0,
                self.level3_ending_resize_progress + dt / 2.0)
        else:
            self.level3_ending_resize_progress = 0.0
        end_t = self.level3_ending_resize_progress
        end_t = end_t * end_t * (3.0 - 2.0 * end_t)
        ending_w, ending_h = self.level3_ending_window
        target_w = road_w + (ending_w - road_w) * end_t
        target_h = road_h + (ending_h - road_h) * end_t
        width = self.main_size + (target_w - self.main_size) * eased
        height = self.main_size + (target_h - self.main_size) * eased
        self.apply_level3_viewport(width, height)
        view_w, view_h = self.level3_view_width, self.level3_view_height
        road_scale = min(road_w / 1500.0, road_h / 1800.0)
        end_scale = min(ending_w / 1800.0, ending_h / 1800.0)
        target_scale = road_scale + (end_scale - road_scale) * end_t
        scale = self.ui_scale + (target_scale - self.ui_scale) * eased
        self.world_to_pixel = scale
        self.level3_road_zoom = scale / self.ui_scale
        section = self.level3_road_sections[self.level3_road_stage]
        goal_x, goal_y = section["center"]

        if self.level3_pan is not None:
            pan = self.level3_pan
            pan["elapsed"] = min(self.level3_pan_duration, pan["elapsed"] + dt)
            amount = pan["elapsed"] / self.level3_pan_duration
            smooth = amount * amount * (3.0 - 2.0 * amount)
            self.level3_road_camera_x = pan["camera_x"] + (pan["next_camera_x"] - pan["camera_x"]) * smooth
            self.level3_road_camera_y = pan["camera_y"] + (pan["next_camera_y"] - pan["camera_y"]) * smooth
            # IMPORTANT: do not assign either player_x or player_y here.
            if pan["elapsed"] >= self.level3_pan_duration - 1e-6:
                # Keep the defeated bodies from the previous section visible
                # throughout the entire five-second camera movement. Remove
                # them only after the camera reaches the new road section.
                previous_stage = pan.get("previous_stage")
                if previous_stage is not None:
                    self.unload_level3_road_section(previous_stage, rebuild=False)
                # Keep the current road and exactly one road ahead loaded.
                following = self.level3_road_stage + 1
                if self.endless_mode or following <= LEVEL3_ROAD_COMBAT_SECTIONS:
                    self.load_level3_road_section(following, rebuild=False)
                self.rebuild_world_visuals()
                self.update_map_visuals()
                self.level3_pan = None
                self.level3_attack_update_timer = 0.0
                self.update_enemy_bar()
        else:
            if in_ending:
                # Follow northbound travel through the longer, narrow exit.
                # Start tracking well before the top camera barrier reaches the
                # player; keep the original T-junction camera until necessary.
                goal_y = min(goal_y, self.player_y + 215.0)
            mix = min(1.0, dt * 2.5)
            self.level3_road_camera_x += (goal_x - self.level3_road_camera_x) * mix
            self.level3_road_camera_y += (goal_y - self.level3_road_camera_y) * mix

        self.player_center_x = view_w * 0.5 + (self.player_x - self.level3_road_camera_x) * scale
        self.player_center_y = view_h * 0.5 + (self.player_y - self.level3_road_camera_y) * scale
        self.sync_level3_player_camera(self.level3_road_zoom)
        # Top and bottom full-width world barriers follow the camera on
        # every frame, including the entire five-second stage transition.
        self.level3_camera_barrier_rects = self.level3_camera_barriers()
        self.push_player_into_level3_view(dt)
        # The push can change only the player's Y position, not the camera.
        self.player_center_y = view_h * 0.5 + (self.player_y - self.level3_road_camera_y) * scale
        self.sync_level3_player_camera(self.level3_road_zoom)

        # The road fog always follows the camera viewport, never the player.
        self.canvas.coords(self.darkness_overlay,view_w*.5,view_h*.5)

        if self.player_inside_rect(self.level3_road_return_rect):
            self.player_x = self.level3_road_center_x
            self.player_y = self.level3_road_sections[0]["rect"][3] - 230.0
            self.dash_remaining = 0.0
            self.player_center_x = view_w * 0.5 + (self.player_x - self.level3_road_camera_x) * scale
            self.player_center_y = view_h * 0.5 + (self.player_y - self.level3_road_camera_y) * scale
            self.sync_level3_player_camera(self.level3_road_zoom)

        if self.level3_pan is not None or self.level3_road_transition < 1.0:
            return
        stage_id = section["stage_id"]
        spawned = self.level3_road_stage in self.level3_spawned_road_stages
        living = self.count_level3_road_enemies(stage_id, alive_only=True) > 0
        if in_ending:
            if (self.level3_ending_exit_rect is not None and
                    self.player_inside_rect(self.level3_ending_exit_rect)):
                self.level3_exit_animation={"elapsed":0.0,
                    "player_x":self.player_x,"player_y":self.player_y,
                    "camera_x":self.level3_road_camera_x,"camera_y":self.level3_road_camera_y,
                    "width":self.level3_view_width,"height":self.level3_view_height,
                    "scale":self.world_to_pixel}
                self.dash_remaining=0.0
                self.keys_down.clear()
                self.mouse_held=False
            return
        if not spawned or living:
            return
        # Only a fully cleared active section can advance the camera. In
        # Endless Mode section indices increase forever, without wrapping to
        # road zero or constructing the orange ending section.
        next_index = self.level3_road_stage + 1
        if not self.endless_mode and next_index > LEVEL3_ROAD_COMBAT_SECTIONS:
            return
        # A completed road cycle is a full group of combat sections, not each
        # individual road/camera pan. This also handles Endless Mode cycles.
        if next_index > 0 and next_index % LEVEL3_ROAD_COMBAT_SECTIONS == 0:
            self.award_clean_loop_difficulty()
        if self.endless_mode:
            self.level3_endless_section_count = next_index + 1
            self.level3_loop_round = (next_index // LEVEL3_ROAD_COMBAT_SECTIONS) + 1
            self.announce_loop_progress(self.level3_endless_section_count)
        self.ensure_level3_road_metadata(next_index)
        if next_index not in self.level3_loaded_sections:
            self.load_level3_road_section(next_index)
        next_center = self.level3_road_sections[next_index]["center"]
        self.level3_checkpoint_stage = next_index
        self.level3_pan = {"elapsed": 0.0,
            "camera_x": self.level3_road_camera_x,
            "camera_y": self.level3_road_camera_y,
            "next_camera_x": next_center[0], "next_camera_y": next_center[1],
            "previous_stage": self.level3_road_stage}
        self.level2_corpse_hazards.clear()
        self.level3_road_stage = next_index
        self.level3_attack_update_timer = 0.0
        self.level3_road_attack_close.clear()
        self.level3_road_attack_ranged.clear()
        if not (not self.endless_mode and next_index == LEVEL3_ROAD_COMBAT_SECTIONS):
            self.spawn_level3_road_section(next_index)
        self.update_enemy_bar()

    def ensure_level3_road_metadata(self, index):
        """Extend Level 3 northward without recycling its first ten roads."""
        while index >= len(self.level3_road_sections):
            i = len(self.level3_road_sections)
            bottom = 650.0 - i * LEVEL3_ROAD_SECTION_LENGTH
            top = bottom - LEVEL3_ROAD_SECTION_LENGTH
            rect = (1100.0, top, 2300.0, bottom)
            self.level3_road_sections.append({
                "index": i, "rect": rect, "center": rect_center(rect),
                "stage_id": 300+i})
            self.stage_definitions.append({
                "index": 300+i, "type": "road_mixed",
                "regions": [(rect[0]+150.0,top+210.0,rect[2]-150.0,bottom-210.0)],
                "enemy_count": LEVEL3_ROAD_ENEMIES_PER_SECTION,
                "unloaded": False})
        section = self.level3_road_sections[index]
        if self.endless_mode:
            # Repair the predeclared index-10 ending metadata as well as any
            # older checkpoint metadata reused after an endless-mode switch.
            # Every endless road, including Road 11+, uses its true center.
            section["center"] = rect_center(section["rect"])
        return section

    def load_level3_road_section(self, index, rebuild=True):
        """Load just one road's geometry, curbs, roadside city and blockers.

        The final T and its narrow orange exit are created only when reached.
        Endless mode treats every index, including 10+, as another combat road.
        """
        if index in self.level3_loaded_sections:
            return
        section = self.ensure_level3_road_metadata(index)
        old_scene = len(self.level3_scene_items)
        owner = f"level3_road_{index}"
        buildings, blockers = [], []
        is_ending = not self.endless_mode and index == LEVEL3_ROAD_COMBAT_SECTIONS
        left, top, right, bottom = section["rect"]
        cx = (left + right) * .5
        if is_ending:
            floors, end_blockers, exit_rect = self.build_level3_t_ending(
                cx, top, bottom, level4=False)
            self.level3_ending_blocker_rects = list(end_blockers)
            self.level3_ending_exit_rect = exit_rect
            blockers.extend(end_blockers)
            for floor in floors:
                self.floor_rects.append(floor)
                self.floor_owners.append(owner)
            # Reuse the same T-road building placement rules as the original
            # level, but only allocate their art/collision on section load.
            candidates = [
                (cx-545, top-1050, cx-220, top-690),
                (cx+225, top-1090, cx+545, top-705),
                (cx-560, top-635, cx-225, top-290),
                (cx+235, top-645, cx+565, top-310),
                (cx-560, top-245, cx-210, top+105),
                (cx+215, top-245, cx+570, top+110),
                (cx-1140, top+1435, cx-715, top+1755),
                (cx+710, top+1435, cx+1145, top+1755),
            ]
            for building in candidates:
                if (not any(rects_overlap(building, floor, padding=30.0)
                            for floor in self.floor_rects)
                    and not any(rects_overlap(building, other, padding=18.0)
                                for other in self.building_rects + buildings)):
                    buildings.append(building)
        else:
            self.floor_rects.append(section["rect"])
            self.floor_owners.append(owner)
            tags = {"floor_detail", f"level3_stream_road_{index}"}
            self.create_level3_scene_rect(section["rect"],
                fill="#5f5f5f", outline="", width=1, tags=tags)
            self.decorate_level3_ground(section["rect"], dark_surface=True,
                count_override=18)
            for edge in (left, right-30.0):
                self.create_level3_scene_rect((edge, top, edge+30.0, bottom),
                    fill="#878787", outline="", width=1, tags=tags)
            for offset in range(math.ceil(LEVEL3_ROAD_SECTION_LENGTH/265.0)):
                dash_y = top + 95.0 + offset*265.0
                if dash_y+168 <= bottom:
                    self.create_level3_scene_rect((cx-13.0, dash_y,
                        cx+13.0, dash_y+168.0),
                        fill="#f4f4f4", outline="", width=1, tags=tags)
            # Two rows of Level-1-style city blocks beside the asphalt.
            for side in (-1, 1):
                cursor = top + 65.0 + (42 if side==1 else 0)
                sizes = [(345,370),(430,270),(265,445),(390,310),(305,350)]
                for slot, (width,height) in enumerate(sizes):
                    if cursor + height > bottom - 55:
                        break
                    clearance = 68 + ((slot+int(side>0))%3)*24
                    building = ((left-clearance-width, cursor,
                                 left-clearance, cursor+height)
                        if side==-1 else (right+clearance, cursor,
                                          right+clearance+width, cursor+height))
                    if (not any(rects_overlap(building, floor, padding=15)
                                for floor in self.floor_rects)
                        and not any(rects_overlap(building, other, padding=22)
                                    for other in self.building_rects + buildings)):
                        buildings.append(building)
                    cursor += height + 55 + (slot%2)*35
        self.building_rects.extend(buildings)
        blockers.extend(buildings)
        self.level2_custom_blockers.extend(blockers)
        self.level3_loaded_sections[index] = {
            "owner": owner, "buildings": buildings, "blockers": blockers,
            "scenes": self.level3_scene_items[old_scene:],
            "ending": is_ending,
        }
        if rebuild:
            self.rebuild_world_visuals()
            self.update_map_visuals()

    def unload_level3_road_section(self, index, rebuild=True):
        """Discard finished road's enemies AND all terrain/scene assets."""
        assets = self.level3_loaded_sections.pop(index, None)
        self.unload_level3_road_enemies(index)
        self.level3_spawned_road_stages.discard(index)
        if assets is None:
            return
        owner = assets["owner"]
        kept = [(rect, floor_owner) for rect, floor_owner in
                zip(self.floor_rects, self.floor_owners) if floor_owner != owner]
        self.floor_rects = [r for r, _ in kept]
        self.floor_owners = [floor_owner for _, floor_owner in kept]
        removed_buildings = set(assets["buildings"])
        self.building_rects = [r for r in self.building_rects
                               if r not in removed_buildings]
        removed_blockers = set(assets["blockers"])
        self.level2_custom_blockers = [r for r in self.level2_custom_blockers
                                        if r not in removed_blockers]
        removed_scenes = {id(entry) for entry in assets["scenes"]}
        for entry in assets["scenes"]:
            self.canvas.delete(entry["item"])
        self.level3_scene_items = [entry for entry in self.level3_scene_items
                                   if id(entry) not in removed_scenes]
        if assets["ending"]:
            self.level3_ending_exit_rect = None
            self.level3_ending_blocker_rects = []
        for stage in self.stage_definitions:
            if stage.get("index") == 300+index:
                stage["unloaded"] = True
                break
        if rebuild:
            self.rebuild_world_visuals()
            self.update_map_visuals()

    def unload_level3_road_enemies(self, index):
        """Discard finished section corpses and effects to keep all road loops fast."""
        stage_id=self.level3_road_sections[index]["stage_id"]
        remaining_enemies=[]
        remaining_shapes=[]
        for enemy,shape in zip(self.enemies,self.enemy_shapes):
            if enemy.get("stage")==stage_id:
                for item in shape:
                    self.canvas.delete(item)
                if enemy.get("cb_icon") is not None:
                    self.canvas.delete(enemy["cb_icon"])
            else:
                remaining_enemies.append(enemy)
                remaining_shapes.append(shape)
        self.enemies=remaining_enemies
        self.enemy_shapes=remaining_shapes
        # Older swarm hazards must not damage players during the next stage.
        self.level2_corpse_hazards=[]

    def spawn_level3_road_section(self, index):
        """Seven logical enemies, with each swarm slot spawning THREE bodies.

        Limits per section (logical enemies, not swarm bodies):
        close=2, ranged=2, slasher=1, swarm packs=2, fencer=2.
        All five kinds appear at least once; two extra slots are selected
        from the four kinds allowed a second spawn.
        """
        if index in self.level3_spawned_road_stages:
            return
        self.level3_spawned_road_stages.add(index)
        section = self.level3_road_sections[index]
        stage_id = section["stage_id"]
        self.active_enemy_stage_ids = {stage_id}
        if index >= LEVEL3_ROAD_COMBAT_SECTIONS and not self.endless_mode:
            return

        limits = {"close": 2, "ranged": 2, "slasher": 1, "swarm": 2, "fencer": 2}
        kinds = list(limits) + random.sample(["close", "ranged", "swarm", "fencer"], 2)
        random.shuffle(kinds)
        assert len(kinds) == LEVEL3_ROAD_ENEMIES_PER_SECTION
        assert all(kinds.count(kind) <= maximum for kind, maximum in limits.items())

        left, top, right, bottom = section["rect"]
        mid_x = (left + right) / 2
        spawn_points = [
            (left + 310, top + 330), (right - 320, top + 380),
            (left + 365, top + 795), (right - 325, top + 870),
            (left + 310, top + 1230), (right - 335, top + 1330),
            (mid_x, top + 1550),
        ]
        random.shuffle(spawn_points)
        palette = ["red"] * 4 + ["blue"] * 3
        random.shuffle(palette)
        swarm_pack_index = 0
        for slot, (kind, (cx, cy)) in enumerate(zip(kinds, spawn_points)):
            color_key = palette[slot]
            if kind == "swarm":
                group_id = ("level3_swarm", index, swarm_pack_index)
                swarm_pack_index += 1
                # Original Level 2 triangular cluster: three bodies, one slot.
                positions = [(cx + 44.0, cy),
                             (cx - 22.0, cy + 38.105),
                             (cx - 22.0, cy - 38.105)]
            else:
                group_id = None
                positions = [(cx, cy)]

            for x, y in positions:
                base_hp = 3 if kind == "swarm" else 6
                enemy = {
                    "kind": kind,
                    "name": LEVEL1_ENEMY_NAMES.get(kind, kind.title()),
                    "base_hp": base_hp,
                    "max_hp": self.scaled_enemy_health(base_hp),
                    "hp": self.scaled_enemy_health(base_hp),
                    "alerted": False, "direct_alert": False,
                    "outside_time": 0.0, "attack": None, "attack_time": 0.0,
                    "attack_cooldown": random.uniform(.6, 1.5), "attack_hit_timer": 0.0,
                    "aim_x": 0.0, "aim_y": 0.0, "attack_dir": (1.0, 0.0),
                    "dodge_left": 0, "dash_left": 0, "projectiles": [],
                    "attack_warning": False,
                    "x": x, "y": y, "vx": 0.0, "vy": 0.0,
                    "move_time": 0.0,
                    "next_burst": random.uniform(BURST_INTERVAL_MIN, BURST_INTERVAL_MAX),
                    "stage": stage_id, "alive": True, "death_time": 0.0,
                    "death_duration": ENEMY_DEATH_DURATION,
                    "death_vx": 0.0, "death_vy": 0.0,
                    "color_key": color_key, "cb_icon": None,
                    "group_id": group_id,
                    "radius_scale": .74 if kind == "swarm" else 1.0,
                    "l2_timer": 0.0, "l2_phase": 0, "l2_marks": [],
                    "l2_particles": [], "l2_seed": random.random() * math.tau,
                }
                self.enemies.append(enemy)
                outer = self.canvas.create_oval(-1000, -1000, -900, -900,
                    fill=ENEMY_OUTER, outline="", state="hidden")
                inner = self.canvas.create_oval(-1000, -1000, -900, -900,
                    fill=ENEMY_INNER, outline="", state="hidden")
                self.enemy_shapes.append((outer, inner))

    def sync_level3_player_camera(self, zoom):
        """Keep the player and its dash indicator consistent with world scale."""
        if not hasattr(self,"player_outer"):
            return
        r=self.player_world_radius*self.world_to_pixel
        thickness=max(1.0,BASE_RING_THICKNESS*self.world_to_pixel)
        inner=max(1.0,r-thickness)
        px,py=self.player_center_x,self.player_center_y
        self.canvas.coords(self.player_outer,px-r,py-r,px+r,py+r)
        self.canvas.coords(self.player_inner,px-inner,py-inner,px+inner,py+inner)
        self.gun_length=BASE_PLAYER_RADIUS*2.15*self.world_to_pixel
        self.gun_width=max(2.0,BASE_PLAYER_RADIUS*0.58*self.world_to_pixel)
        self.dash_bar_width=max(10.0,58.0*self.world_to_pixel)
        self.dash_bar_height=max(2.0,6.0*self.world_to_pixel)
        gap=max(4.0,10.0*self.world_to_pixel)
        dash_left=px-self.dash_bar_width*0.5
        dash_right=px+self.dash_bar_width*0.5
        dash_top=py+r+gap
        self.dash_bar_left,self.dash_bar_right=dash_left,dash_right
        self.dash_bar_top=dash_top
        self.dash_bar_bottom=dash_top+self.dash_bar_height
        self.canvas.coords(self.dash_bar_bg,dash_left,dash_top,dash_right,self.dash_bar_bottom)

    def prepare_level3_from_menu(self, cleanup_only=False):
        """Prepare Level 3 or only discard the previous level's world graphics.

        Campaign switches to Levels 2, 4 and 5 previously built a complete
        Level 3 tutorial, spawned its enemies, rendered its map, and immediately
        deleted all of it.  cleanup_only keeps the same teardown without the
        expensive temporary Level 3 construction.
        """
        self.selected_level = 3
        self.current_level = 3
        self.level2_elevator_phase = None
        self.level2_is_ending_layout = False
        self.tutorial_active = False
        self.tutorial_unloaded = True
        self.tutorial_enemy_defeated = True
        self.ending_area = None
        self.ending_items = []
        self.checkpoints.clear()
        self.stage_definitions.clear()
        self.active_enemy_stage_ids.clear()
        self.spawnable_regions.clear()
        self.floor_decorations.clear()
        self.path_segments.clear()
        self.arena_rects.clear()
        self.special_regions.clear()
        self.clear_level3_custom_items()

        # Remove any old level's world and enemies before installing the scene.
        # Colorblind enemy symbols are separate Canvas items from their bodies.
        for prior_enemy in getattr(self, "enemies", []):
            for key in ("cb_icon", "invul_icon", "sentry_cannon_item"):
                if prior_enemy.get(key) is not None:
                    self.canvas.delete(prior_enemy[key])
        self.enemies.clear()
        for pair in getattr(self, "enemy_shapes", []):
            for item in pair:
                self.canvas.delete(item)
        self.enemy_shapes.clear()
        for name in ("level2_background_items", "level2_wall_band_items",
                     "level2_ending_items", "level2_elevator_doors"):
            for item in getattr(self, name, []):
                self.canvas.delete(item)
            setattr(self, name, [])
        for name in ("level2_wall_items", "level2_door_items"):
            for group in getattr(self, name, []):
                for item in group:
                    self.canvas.delete(item)
            setattr(self, name, [])
        for item, _, _ in getattr(self, "level2_elevator_items", []):
            self.canvas.delete(item)
        self.level2_elevator_items = []
        self.level2_wall_rects = []
        self.level2_door_visuals = []
        self.level2_background_rect = None
        for name in ("map_rect_items", "dark_pathway_effect_items", "floor_decoration_items"):
            for item in getattr(self, name, []):
                self.canvas.delete(item)
        for group in getattr(self, "building_items", []):
            for item in group:
                self.canvas.delete(item)
        self.map_rect_items = []
        self.dark_pathway_effect_items = []
        self.floor_decoration_items = []
        self.building_items = []

        if cleanup_only:
            # The destination level builds its own geometry and resets its
            # combat state. Reset the shared viewport now, without building
            # any temporary tutorial roads, enemies, or background objects.
            self.level3_road_active = False
            self.level3_pan = None
            self.level3_road_sections = []
            self.level3_loaded_sections = {}
            self.level3_road_stage = -1
            self.level3_exit_animation = None
            self.level3_ending_exit_rect = None
            self.level3_road_finish = False
            self.level2_corpse_hazards = []
            self.level3_border = ""
            self.reset_level3_viewport()
            self.world_to_pixel = self.ui_scale
            self.player_center_x = self.main_size * .5
            self.player_center_y = self.main_size * .5
            return

        # Match the supplied 1048 x 660 starting-area illustration.  Level 3
        # deliberately uses fixed geometry; only the normal buildings use the
        # shared Level 1 four-layer/parallax renderer.
        # Two world units per image pixel preserve the original player scale.
        def p(x, y):
            return ((x - 555.0) * 2.0, (y - 379.0) * 2.0)

        def r(x1, y1, x2, y2):
            return (*p(x1, y1), *p(x2, y2))

        def polygon(points, **kwargs):
            return self.create_level3_scene_polygon([p(x, y) for x, y in points], **kwargs)

        def rect(x1, y1, x2, y2, **kwargs):
            return self.create_level3_scene_rect(r(x1, y1, x2, y2), **kwargs)

        # All three corridors are wider than in the previous revision:
        # west = 148 px, north = 162 px, east = 163 px (reference-image units).
        # The corridor geometry remains continuous at all intersections.
        self.floor_rects = [
            r(-1000, 352, 548, 500),  # wider western spawn approach
            r(548, 217, 808, 546),    # larger junction and tutorial courtyard
            r(548, -850, 710, 217),   # wider, extended northern false passage
            r(808, 217, 1108, 380),   # direct connection: no long empty approach
        ]
        self.floor_owners = ["level3_left", "level3_yard", "level3_top",
                             "level3_right"]
        self.level3_decoration_seed = random.getrandbits(64)
        for floor in self.floor_rects:
            self.decorate_level3_ground(floor, dark_surface=False)

        # Ten 1200 x 1800 combat sections plus one empty ending road.
        # The east tutorial passage ends at world x=1106; the road begins
        # at x=1100, leaving a six-unit overlap and NO intermediate corridor.
        road_l, road_r=1100.0,2300.0
        road_bottom,road_length=650.0,LEVEL3_ROAD_SECTION_LENGTH
        self.level3_road_active=False
        self.level3_road_stage=-1
        self.level3_spawned_road_stages=set()
        # Starting/restarting Level 3 must not inherit kill counts from a prior run.
        self.level3_defeat_units = 0
        self.level3_counted_swarm_groups.clear()
        self.level3_loop_round = 1
        self.level3_endless_section_count = 0
        self.level3_road_center_x=(road_l+road_r)*0.5
        self.level3_road_camera_x=self.player_x
        self.level3_road_camera_y=self.player_y
        self.level3_road_zoom=1.0
        self.level3_road_finish=False
        self.level3_ending_resize_progress=0.0
        self.level3_progress_intro=0.0
        self.level3_road_attack_close=set()
        self.level3_road_attack_ranged=set()
        self.level2_corpse_hazards=[]
        self.level3_road_transition=0.0
        self.level3_pan=None
        self.level3_checkpoint_stage=0
        self.level3_camera_barrier_rects=[]
        self.level_completed=False
        self.level3_road_entry_x=road_l+76.0
        # Barrier is flush against the left ROAD EDGE, not protruding into
        # the 1200-wide road. The return zone sits left of the barrier.
        self.level3_road_barrier_rect=(road_l-54.0,-324.0,road_l+5.0,2.0)
        self.level3_road_return_rect=(road_l-325.0,-334.0,road_l-57.0,12.0)
        # Two STATIC, full-road crossing strips keep players between the
        # top/bottom of the entry sensor until the road encounter starts.
        self.level3_entry_guards=[(road_l-30.0,-425.0,road_r+30.0,-325.0),
                                  (road_l-30.0,70.0,road_r+30.0,170.0)]
        self.level3_attack_update_timer=0.0
        self.level3_exit_animation=None
        self.level3_road_sections=[]
        # All section indices are metadata only. Geometry is streamed into the
        # world for two adjacent sections at a time, including the ending.
        self.level3_loaded_sections = {}
        self.level3_forward_blocker_rect = None
        self.level3_ending_exit_rect = None
        self.level3_ending_blocker_rects = []
        for i in range(LEVEL3_ROAD_TOTAL_SECTIONS):
            bottom=road_bottom-i*road_length
            top=bottom-road_length
            area=(road_l,top,road_r,bottom)
            # The shifted camera center belongs ONLY to the normal-mode
            # ending's T junction. In Endless Mode road 11 (index 10) is
            # an ordinary 1800-unit road; shifting its camera 350 units
            # further north breaks the regular 1800-unit pan and can make
            # the upcoming streamed road appear missing/offscreen.
            stage_center=((self.level3_road_center_x, top+550.0)
                          if not self.endless_mode and i>=LEVEL3_ROAD_COMBAT_SECTIONS
                          else rect_center(area))
            section={"index":i,"rect":area,"center":stage_center,
                     "stage_id":300+i}
            self.level3_road_sections.append(section)
            self.stage_definitions.append({"index":300+i,
                "type":"road_mixed" if (i<LEVEL3_ROAD_COMBAT_SECTIONS or self.endless_mode) else "road_ending",
                "regions":[(road_l+150.0,top+210.0,road_r-150.0,bottom-210.0)],
                "enemy_count":LEVEL3_ROAD_ENEMIES_PER_SECTION if i<LEVEL3_ROAD_COMBAT_SECTIONS else 0,
                "unloaded":False})
        self.generated_path_width=326.0

        # These use Level 1's four-layer/parallax building renderer, but are
        # deliberately set BACK from the corridor boundary by 22-28 px.
        # The large entrance building is a separate, fixed structure.
        normal_buildings = [
            (0, 115, 118, 328),
            (734, 43, 878, 190),
            (898, 22, 1032, 190),
            (832, 405, 1020, 546),
            (-260, 526, 200, 825),
            (218, 570, 524, 850),
            (553, 570, 808, 860),
            # West: buildings stay above/below the widened street, not on it.
            (-1000, 75, -670, 328),
            (-640, 30, -300, 328),
            (-1000, 526, -630, 850),
            (-600, 526, -300, 855),
            # North: 24 px of clear space between buildings and the road.
            (210, -850, 524, -485),
            (210, -465, 524, -100),
            (734, -850, 948, -485),
            (734, -465, 948, -105),
            # East: 25 px of clear space above and below the road.
            (1056, -125, 1570, 190),
            (1590, -160, 2140, 190),
            (2160, -130, 2720, 190),
            (2740, -160, 3370, 190),
            (1056, 405, 1570, 790),
            (1590, 405, 2140, 790),
            (2160, 405, 2720, 790),
            (2740, 405, 3370, 790),
        ]
        # Mixed-size Level-1-style buildings on BOTH sides of the combat roads.
        # Each row is deliberately staggered, leaving gaps between roofs.
        regular_world_buildings=[r(*b) for b in normal_buildings
            if not any(rects_overlap(r(*b),s["rect"],padding=60.0)
                       for s in self.level3_road_sections)]
        # Roadside buildings and the ending T-junction are added only when
        # their road section is loaded. In endless mode the northbound road
        # grows indefinitely and an ending section is never instantiated.
        self.building_rects = regular_world_buildings

        # Darken the abandoned branches past the rubble, not the accessible
        # area before them. The eastern darkness clears when the lock opens.
        floor_tags = {"floor_detail"}
        rect(-1000, 352, 175, 500, fill="#585858", outline="", width=1,
             tags=floor_tags)
        rect(548, -850, 710, 46, fill="#585858", outline="", width=1,
             tags=floor_tags)
        rect(1050, 217, 1108, 380, fill="#606060", outline="", width=1,
             tags={"floor_detail", "dark_until_open"})

        # Each road's asphalt, curb and center markings will be streamed in
        # with the road itself. Avoid drawing a ten-section-long static strip.

        # The checkpoint-like one-way entrance stripe appears after entering.
        gate = self.level3_road_barrier_rect
        self.create_level3_scene_rect(gate, fill="#ffe600", outline="#050505",
             width=3, tags={"road_back_barrier"})
        for i in range(8):
            b_y = gate[1] + i*(gate[3]-gate[1])/8
            self.create_level3_scene_polygon([
                (gate[0]-1,b_y), (gate[2]+1,b_y+33.0),
                (gate[2]+1,b_y+51.0), (gate[0]-1,b_y+18.0)],
                fill="#0a0a0a", outline="", width=1,
                tags={"road_back_barrier"})
        self.create_level3_scene_rect(self.level3_road_return_rect,
            fill="", outline="", width=0,
            tags={"road_return_zone"})

        # Leave a clear black border between the unique entrance building and
        # BOTH adjoining street walls: 30 px above the west street's north
        # edge (y=352), and 28 px left of the northern corridor (x=548).
        # Keep the entrance geometry and dark-grey palette consistent by
        # compressing the original decorative x-coordinates proportionally.
        large_building = (140, -28, 520, 322)
        rear = {"large_building"}
        base_x = 140.0
        width_ratio = (520.0 - base_x) / (548.0 - base_x)
        def building_rect(x1, y1, x2, y2, **kwargs):
            return rect(base_x + (x1 - base_x) * width_ratio, y1 - 30,
                        base_x + (x2 - base_x) * width_ratio, y2 - 30,
                        **kwargs)

        # Keep the whole entrance structure recessed behind the street wall.
        # Use the same wall gray as the first raised layer on Level 1 buildings.
        rect(*large_building, fill=BUILDING_MID_COLOR, outline="#050505", width=3, tags=rear)
        building_rect(151, 15, 537, 262, fill="#222222", outline="", width=1, tags=rear)
        building_rect(163, 28, 525, 245, fill="#292929", outline="", width=1, tags=rear)
        building_rect(176, 41, 512, 231, fill="#333333", outline="", width=1, tags=rear)
        # Two-panel entrance stays centered on its own front facade.
        building_rect(140, 260, 287, 352, fill=BUILDING_MID_COLOR, outline="", width=1, tags=rear)
        building_rect(422, 260, 548, 352, fill=BUILDING_MID_COLOR, outline="", width=1, tags=rear)
        building_rect(287, 258, 422, 352, fill="#101010", outline="", width=1, tags=rear)
        building_rect(292, 266, 353, 352, fill="#343434", outline="", width=1, tags=rear)
        building_rect(359, 266, 417, 352, fill="#343434", outline="", width=1, tags=rear)
        building_rect(353, 266, 359, 352, fill="#000000", outline="", width=1, tags=rear)

        # Blue/purple outline remains a floor marker, not a collision box.
        self.level3_goal_target_rect = r(879, 253, 960, 332)
        rect(879, 254, 960, 332, fill="", outline="", width=0,
             tags={"floor_detail"})

        # Match the ACTUAL Level 1 checkpoint debris renderer: six separate,
        # angled charcoal concrete plates, not a solid or monolithic backing.
        # Keep their original normalized sizes, offsets, angles and outlines.
        # East/west paths simply rotate the same Level 1 debris group 90 degrees.
        # These colliders extend beyond both sides of the actual road to seal it.
        spawn_left_rubble = r(164, 344, 225, 508)
        top_rubble = r(542, 42, 716, 104)
        self.level3_right_blocker_rect = r(982, 211, 1044, 386)
        self.level3_right_path_open = False
        self.level2_custom_blockers = (self.building_rects + [
            r(*large_building), spawn_left_rubble,
            top_rubble, self.level3_right_blocker_rect,
        ] + self.level3_entry_guards + self.level3_ending_blocker_rects)

        def level1_checkpoint_rubble(rect_pixels, horizontal=False, tags=()):
            """Replicate Level 1's six-piece checkpoint blockade exactly.

            rect_pixels spans the corridor across its width and along its
            depth. The standard Level 1 artwork crosses a vertical street;
            turn the whole group 90 degrees for horizontal streets instead
            of stretching its slabs in the wrong direction.
            """
            x1, y1, x2, y2 = rect_pixels
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            across = (y2 - y1) if horizontal else (x2 - x1)
            depth = (x2 - x1) if horizontal else (y2 - y1)
            for ox, oy, width_scale, height_scale, angle in LEVEL1_RUBBLE_SLAB_SPECS:
                # Same 6 slab offsets/sizes as Game.create_checkpoint_visuals.
                u = ox * across
                v = oy * depth
                if horizontal:
                    px, py = cx - v, cy + u
                    degrees = angle + 90.0
                else:
                    px, py = cx + u, cy + v
                    degrees = angle
                half_w = across * width_scale / 2.0
                half_h = depth * height_scale / 2.0
                radians = math.radians(degrees)
                co, si = math.cos(radians), math.sin(radians)
                corners = [
                    (px + dx * co - dy * si, py + dx * si + dy * co)
                    for dx, dy in ((-half_w, -half_h), (half_w, -half_h),
                                   (half_w, half_h), (-half_w, half_h))
                ]
                polygon(corners, fill="#303030", outline="#050505",
                        width=3, tags=tags)

        # One authentic Level 1 debris group per blocked passage.
        level1_checkpoint_rubble((164, 352, 225, 500), horizontal=True)
        level1_checkpoint_rubble((548, 46, 710, 100))
        level1_checkpoint_rubble((982, 217, 1044, 380), horizontal=True,
                                 tags={"right_blocker"})

        self.level3_spawn_point = p(374, 416)
        self.player_x, self.player_y = self.level3_spawn_point
        if hasattr(self,"canvas") and hasattr(self,"status_bar_bg"):
            self.reset_level3_viewport()
        self.level3_road_camera_x, self.level3_road_camera_y = self.level3_spawn_point
        self.world_to_pixel = self.ui_scale
        self.player_center_x = self.main_size/2.0
        self.player_center_y = self.main_size/2.0
        self.level3_tutorial_stage_ids = {-31, -32}
        self.active_enemy_stage_ids = set(self.level3_tutorial_stage_ids)
        self.spawn_level3_tutorial_enemy(*p(754, 477), "red", -31)
        self.spawn_level3_tutorial_enemy(*p(597, 135), "blue", -32)

        self.map_rect_items = [self.canvas.create_rectangle(
            -1000, -1000, -900, -900, fill=MAP_FLOOR_COLOR, outline="")
            for _ in self.floor_owners]
        self.dark_pathway_effect_items = [self.canvas.create_rectangle(
            -1000, -1000, -900, -900, fill=POST_CHECKPOINT_FLOOR_COLOR,
            outline="", state="hidden") for _ in self.floor_owners]
        self.floor_decoration_items = []
        self.level3_border = ""
        self.load_level3_road_section(0, rebuild=False)
        self.load_level3_road_section(1, rebuild=False)
        self.rebuild_world_visuals()
        # Road fog is prepared lazily on entry rather than on the title screen.
        self.update_map_visuals()
        self.update_enemy_bar()

    def decorate_level3_ground(self, rect, dark_surface=True, count_override=None):
        """Random Level 1-style cosmetic markings on Level 3's walkable ground.

        A run-specific seed preserves the same details if the same streamed
        road is reloaded; all shapes use the standard scene/floor_detail layer
        so road unloading removes them without affecting gameplay geometry.
        """
        x1, y1, x2, y2 = rect
        width, height = x2 - x1, y2 - y1
        if width < 90.0 or height < 90.0:
            return
        count = (max(2, min(18, int(width * height / 120000.0)))
                 if count_override is None else max(0, int(count_override)))
        seed = getattr(self, "level3_decoration_seed", 0)
        rng = random.Random(f"level3_ground_{seed}_{x1:.2f}_{y1:.2f}_{x2:.2f}_{y2:.2f}")
        cracks = ("#494949", "#515151", "#707070") if dark_surface else ("#747474", "#797979", "#707070")
        patches = ("#535353", "#575757", "#696969") if dark_surface else ("#7d7d7d", "#828282", "#767676")
        marks = ("#737373", "#797979", "#696969") if dark_surface else ("#969696", "#9d9d9d", "#848484")
        tags = {"floor_detail", "level3_ground_decoration"}
        for _ in range(count):
            cx = rng.uniform(x1 + 28.0, x2 - 28.0)
            cy = rng.uniform(y1 + 28.0, y2 - 28.0)
            kind = rng.choices(("crack", "patch", "mark"), weights=(50, 32, 18), k=1)[0]
            if kind == "crack":
                angle = rng.uniform(0.0, math.tau)
                length = rng.uniform(24.0, 58.0)
                bend = rng.uniform(-0.65, 0.65)
                sx, sy = cx - math.cos(angle)*length*.5, cy - math.sin(angle)*length*.5
                mx, my = cx + math.cos(angle+bend)*length*.10, cy + math.sin(angle+bend)*length*.10
                ex, ey = cx + math.cos(angle)*length*.5, cy + math.sin(angle)*length*.5
                thickness = rng.uniform(2.0, 4.0)
                color = rng.choice(cracks)
                for ax, ay, bx, by in ((sx, sy, mx, my), (mx, my, ex, ey)):
                    dx, dy = bx - ax, by - ay
                    span = math.hypot(dx, dy) or 1.0
                    ox, oy = -dy/span * thickness*.5, dx/span * thickness*.5
                    self.create_level3_scene_polygon(
                        ((ax+ox,ay+oy),(bx+ox,by+oy),
                         (bx-ox,by-oy),(ax-ox,ay-oy)),
                        fill=color, outline="", width=1, tags=tags)
            elif kind == "patch":
                rx, ry = rng.uniform(12.0, 34.0), rng.uniform(7.0, 22.0)
                self.create_level3_scene_oval((cx-rx, cy-ry, cx+rx, cy+ry),
                    fill=rng.choice(patches), outline="", tags=tags)
            else:
                horizontal = rng.choice((True, False))
                half_length, half_width = rng.uniform(15.0, 34.0), rng.uniform(3.0, 7.0)
                detail = ((cx-half_length, cy-half_width, cx+half_length, cy+half_width)
                          if horizontal else
                          (cx-half_width, cy-half_length, cx+half_width, cy+half_length))
                self.create_level3_scene_rect(detail, fill=rng.choice(marks),
                    outline="", width=1, tags=tags)

    def add_level4_rear_t_road(self, center_x, rear_start):
        """Continue the Level 3 final T-road beneath Level 4's start room.

        Use the EXACT proportions of the Level 3 ending T: 1200-wide main
        street and arms, 650-unit lateral extensions, 24-unit curbs, same
        six-piece rubble piles, and the 250-wide north spur. Only the road's
        location and the starter-side blocked neck differ.
        """
        cx = float(center_x)
        road_width = LEVEL3_ROAD_SECTION_WIDTH
        half = road_width * .5
        left, right = cx-half, cx+half
        # The north spur overlaps the Level-4 entrance path without placing
        # a rubble collider on the player's spawn location.
        top = rear_start + 220.0
        bottom = top + 1800.0
        cross_y1 = top + 185.0
        cross_y2 = cross_y1 + road_width
        cross = (left-650.0, cross_y1, right+650.0, cross_y2)
        upper = (left, cross_y2-40.0, right, top+1550.0)
        lower = (left, top+1510.0, right, bottom+35.0)
        north_half = 165.0
        north = (cx-north_half, rear_start-80.0, cx+north_half, cross_y1+16.0)
        floors = (lower, upper, cross, north)
        self.floor_rects.extend(floors)
        self.floor_owners.extend(('level4_rear_road',)*len(floors))
        for rect in floors:
            self.create_level3_scene_rect(rect,
                fill=MAP_FLOOR_COLOR if rect == north else '#5f5f5f',
                outline='', width=1, tags={'floor_detail'})
            self.decorate_level4_level1_path(rect)
        # Same decoration as build_level3_t_ending(level4=False).
        for rect in ((left,lower[1],left+24.0,bottom),
                     (right-24.0,lower[1],right,bottom),
                     (cross[0],cross_y1,cross[2],cross_y1+20.0)):
            self.create_level3_scene_rect(rect,fill='#858585',outline='',tags={'floor_detail'})
        # Keep the replica's connecting spur visually identical to Level 4.
        for y in (top+1495.0,top+1680.0):
            if y+105.0 < bottom:
                self.create_level3_scene_rect((cx-12.0,y,cx+12.0,y+105.0),
                    fill='#f2f2f2',outline='',tags={'floor_detail'})
        mark_y=(cross_y1+cross_y2)*.5-10.0
        for x in (cross[0]+150.0,cross[2]-350.0):
            self.create_level3_scene_rect((x,mark_y,x+200.0,mark_y+20.0),
                fill='#f2f2f2',outline='',tags={'floor_detail'})
        left_block=(left-255.0,cross_y1-16.0,left-105.0,cross_y2+16.0)
        right_block=(right+105.0,cross_y1-16.0,right+255.0,cross_y2+16.0)
        # The neck barrier spans the whole narrow spur but sits well BEHIND
        # the spawn; the main road is visible beyond it, matching Level 3.
        neck_block=(cx-177.0,rear_start+105.0,cx+177.0,rear_start+205.0)
        for block,horizontal in ((left_block,True),(right_block,True),
                                 (neck_block,False)):
            self.level2_custom_blockers.append(block)
            self.level4_bullet_blockers.append(block)
            self.add_level1_rubble_barrier(block,horizontal=horizontal,
                tags={'ending_rubble'})
        self.level4_rear_blocker_rect=neck_block
        self.level4_rear_t_floors=floors
        self.level4_rear_side_blockers=(left_block,right_block)

    def level4_level1_path(self, center_x, start_y, end_y, width=330.0):
        """Create the exact straight corridor geometry used by Level 1.

        Level 1 uses corridor_from_anchor(), an asphalt-gray 300..360 world
        unit passage, without curbs or road lane markings. Level 4 keeps a
        fixed 330-unit instance so its blue markers and rubble still align.
        """
        direction = (0, -1) if end_y < start_y else (0, 1)
        rect, _ = corridor_from_anchor(center_x, start_y, direction,
                                       abs(end_y - start_y), width)
        return rect

    def decorate_level4_level1_path(self, rect, count_override=None):
        """Scatter Level 1-style cracks, patches and faded paint on Level 4 floors.

        The shapes are cosmetic and world-anchored, so they unload with their
        source area. Arena/room callers can request more details than paths.
        """
        x1, y1, x2, y2 = rect
        if x2 - x1 < 90 or y2 - y1 < 90:
            return
        count = (max(2, min(7, int(max(x2-x1, y2-y1) / 150.0)))
                 if count_override is None else max(0, int(count_override)))
        # Independent per-run RNG: layouts vary between playthroughs but
        # decoration never changes enemy selection or sentry attacks.
        session_seed = getattr(self, "level4_decoration_seed", 0)
        rng = random.Random(f"level4_path_{session_seed}_{x1:.2f}_{y1:.2f}_{x2:.2f}_{y2:.2f}")
        for _ in range(count):
            cx = rng.uniform(x1+28, x2-28)
            cy = rng.uniform(y1+28, y2-28)
            kind = rng.choices(("crack", "patch", "mark"), (50,32,18), k=1)[0]
            if kind == "crack":
                angle = rng.uniform(0, math.tau)
                length = rng.uniform(24, 58)
                bend = rng.uniform(-.65, .65)
                mx = cx + math.cos(angle+bend)*length*.10
                my = cy + math.sin(angle+bend)*length*.10
                x0 = cx-math.cos(angle)*length*.5
                y0 = cy-math.sin(angle)*length*.5
                xf = cx+math.cos(angle)*length*.5
                yf = cy+math.sin(angle)*length*.5
                color = rng.choice(("#747474", "#797979", "#707070"))
                thickness = rng.uniform(2.0,4.0)
                # A thin polygon uses Level 3's world-scene position update
                # while looking like the two-segment crack in Level 1.
                for ax,ay,bx,by in ((x0,y0,mx,my),(mx,my,xf,yf)):
                    dx,dy = bx-ax,by-ay
                    size = math.hypot(dx,dy) or 1.0
                    px,py = -dy/size*thickness*.5,dx/size*thickness*.5
                    self.create_level3_scene_polygon(
                        ((ax+px,ay+py),(bx+px,by+py),
                         (bx-px,by-py),(ax-px,ay-py)),
                        fill=color,outline="",width=1,
                        tags={"floor_detail","level4_level1_path_decoration"})
            elif kind == "patch":
                rx, ry = rng.uniform(12,34), rng.uniform(7,22)
                self.create_level3_scene_oval((cx-rx,cy-ry,cx+rx,cy+ry),
                    fill=rng.choice(("#7d7d7d","#828282","#767676")),
                    outline="",tags={"floor_detail","level4_level1_path_decoration"})
            else:
                horiz = rng.choice((True,False))
                half_length = rng.uniform(15,34)
                half_width = rng.uniform(3,7)
                mark = ((cx-half_length,cy-half_width,cx+half_length,cy+half_width)
                        if horiz else
                        (cx-half_width,cy-half_length,cx+half_width,cy+half_length))
                self.create_level3_scene_rect(mark,
                    fill=rng.choice(("#969696","#9d9d9d","#848484")),
                    outline="",width=1,tags={"floor_detail","level4_level1_path_decoration"})

    def add_level4_level1_pathside_buildings(self, rect):
        """Fill exposed edges like Level 1 without covering floor or gates."""
        x1,y1,x2,y2=rect
        if y2-y1 < 250.0 or x2-x1 > 400.0:
            return []
        rng=random.Random(f"level4_city_{x1:.2f}_{y1:.2f}_{y2:.2f}")
        placed=[]
        for side in (-1,1):
            cursor=y1+45.0
            while cursor+120.0 <= y2-35.0:
                frontage=min(rng.uniform(185.0,300.0),y2-35.0-cursor)
                depth=rng.uniform(220.0,310.0)
                clearance=22.0
                candidate=((x1-clearance-depth,cursor,x1-clearance,cursor+frontage)
                           if side<0 else
                           (x2+clearance,cursor,x2+clearance+depth,cursor+frontage))
                if (not any(rects_overlap(candidate,floor,padding=5.0)
                            for floor in self.floor_rects)
                    and not any(rects_overlap(candidate,building,padding=8.0)
                                for building in self.building_rects)):
                    self.building_rects.append(candidate)
                    placed.append(candidate)
                cursor+=frontage+8.0
        return placed

    def spawn_level4_arena_pack(self, arena):
        stage_id = arena["stage_id"]
        cx, cy = arena["center"]
        self.active_enemy_stage_ids = {stage_id}
        self.spawn_sentry_enemy(cx, cy, stage_id)
        layout = [(cx-210.0, cy+210.0, "close", "red"),
                  (cx+215.0, cy+205.0, "fencer", "blue"),
                  (cx, cy-250.0, "swarm", random.choice(["red","blue"]))]
        swarm_gid=("level4_swarm", stage_id)
        # The three supporting enemy TYPES are close, fencer and a swarm
        # pack. A swarm slot represents THREE physical enemies sharing one
        # group ID (and remains one logical HUD entry).
        for px, py, kind, color_key in layout:
            if kind == "swarm":
                positions = [(px + 44.0, py),
                             (px - 22.0, py + 38.105),
                             (px - 22.0, py - 38.105)]
            else:
                positions = [(px, py)]
            for px_member, py_member in positions:
                base_hp = 3 if kind == "swarm" else 6
                enemy = {
                "kind": kind,
                "name": LEVEL1_ENEMY_NAMES.get(kind, kind.title()),
                "base_hp": base_hp,
                "max_hp": self.scaled_enemy_health(base_hp),
                "hp": self.scaled_enemy_health(base_hp),
                "alerted": False, "direct_alert": False, "outside_time": 0.0,
                "attack": None, "attack_time": 0.0,
                "attack_cooldown": random.uniform(.6, 1.5), "attack_hit_timer": 0.0,
                "aim_x": 0.0, "aim_y": 0.0, "attack_dir": (1.0, 0.0),
                "dodge_left": 0, "dash_left": 0, "projectiles": [],
                "attack_warning": False, "x": px_member, "y": py_member, "vx": 0.0, "vy": 0.0,
                "move_time": 0.0, "next_burst": random.uniform(BURST_INTERVAL_MIN, BURST_INTERVAL_MAX),
                "stage": stage_id, "alive": True, "death_time": 0.0,
                "death_duration": ENEMY_DEATH_DURATION, "death_vx": 0.0, "death_vy": 0.0,
                "color_key": color_key, "cb_icon": None,
                "group_id": swarm_gid if kind=="swarm" else None,
                "radius_scale": .74 if kind == "swarm" else 1.0,
                "l2_timer": 0.0, "l2_phase": 0, "l2_marks": [],
                "l2_particles": [], "l2_seed": random.random() * math.tau,
                }
                self.enemies.append(enemy)
                outer = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_OUTER, outline="", state="hidden")
                inner = self.canvas.create_oval(-1000, -1000, -900, -900, fill=ENEMY_INNER, outline="", state="hidden")
                self.enemy_shapes.append((outer, inner))

    def build_level4_chain_arenas(self, room_left=None, room_top=None, room_right=None,
                                 room_bottom=None, hall_half=165.0):
        """Four staggered 1200x1200 arenas per combat loop.

        The FIRST arena is reached by a straight 330-wide north passage
        from the previous ending gate (or from the opening room). The middle
        arenas shift 750-770 units sideways; the LAST arena has its own
        straight north exit, blue clear region and a Level-1 rubble gate.
        Next-loop geometry is generated only after that gate is activated.
        """
        old_floor_count = len(self.floor_rects)
        old_building_count = len(self.building_rects)
        self.level4_new_level1_paths = []
        old_center = getattr(self, "level4_last_center", (0.0, 280.0))
        current_loop = getattr(self, "level4_loop_round", 1)
        self.level4_arenas = []
        # Keep the first north passage centered on the PREVIOUS area's exit;
        # only the middle sections stagger sideways, as in the reference.
        horizontal_steps = (0.0, 755.0, -765.0, 750.0)
        arena_half = LEVEL4_ARENA_SIZE * 0.5
        previous = old_center
        for index, dx in enumerate(horizontal_steps):
            vertical_step = (1850.0 + (500.0 if current_loop > 1 else 0.0)) if index == 0 else 990.0
            cx, cy = previous[0] + dx, previous[1] - vertical_step
            rect = (cx-arena_half, cy-arena_half, cx+arena_half, cy+arena_half)
            stage_id = 400 + current_loop * LEVEL4_ARENAS_PER_LOOP + index + 1
            arena = {"stage_id": stage_id, "center": (cx, cy), "rect": rect,
                     "loop": current_loop, "number": index+1}
            self.level4_arenas.append(arena)
            self.level4_all_arenas.append(arena)
            self.floor_rects.append(rect)
            self.floor_owners.append("level4_loop")
            if index == 0:
                # Extend the SOUTH end backwards into the old arena. That
                # floor belongs to the NEW loop and survives unloading the
                # previous loop. In particular it supports the moved return
                # stripe and leaves visible corridor behind it.
                old_top = previous[1] - (500.0 if current_loop == 1 else arena_half)
                next_bottom = rect[3]
                straight = self.level4_level1_path(
                    cx,old_top+35.0+LEVEL4_REAR_PATH_EXTENSION,
                    next_bottom-35.0,width=hall_half*2.0)
                self.floor_rects.append(straight)
                self.floor_owners.append("level4_connector")
                self.level4_new_level1_paths.append(straight)
                if current_loop == 1:
                    self.level4_first_connector = straight
                    self.level4_loop_entry_point = (cx, old_top-100.0)
                    self.level4_first_arena_entry_point = (cx, next_bottom-35.0)
            else:
                previous_rect = (previous[0]-arena_half, previous[1]-arena_half,
                                 previous[0]+arena_half, previous[1]+arena_half)
                overlap_left = max(previous_rect[0],rect[0])
                overlap_right = min(previous_rect[2],rect[2])
                if overlap_right-overlap_left < 180.0:
                    raise AssertionError("Level 4 arena connection too narrow")
                join_x = (overlap_left+overlap_right)*0.5
                join_y = (previous_rect[1]+rect[3])*0.5
                connector=(join_x-102.0,join_y-180.0,
                           join_x+102.0,join_y+180.0)
                self.floor_rects.append(connector)
                self.floor_owners.append("level4_connector")
            previous = (cx,cy)

        self.level4_last_center = previous
        # A straight northern EXIT corridor on the fourth arena, matching
        # the opening room's north passage. Its gate is a separate collider.
        last = self.level4_arenas[-1]
        cx, cy=last["center"]
        arena_top=last["rect"][1]
        exit_floor = self.level4_level1_path(
            cx,arena_top+25.0,arena_top-1500.0,width=hall_half*2.0)
        self.floor_rects.append(exit_floor)
        self.floor_owners.append("level4_loop_exit")
        self.level4_new_level1_paths.append(exit_floor)
        # Blue end/start marker and breakable rubble both move 500 units
        # forward, retaining the same clearance to each other.
        # Only the final NORMAL-mode loop has its shared exit/ending-start
        # marker shifted 500 units SOUTH. Endless Mode's loop markers stay put.
        end_start_shift = (LEVEL4_END_START_BACK_SHIFT
                           if current_loop == LEVEL4_TOTAL_LOOPS and not self.endless_mode
                           else 0.0)
        blue_rect=(cx-116.0,arena_top-890.0+end_start_shift,
                   cx+116.0,arena_top-700.0+end_start_shift)
        blocker_rect=(cx-hall_half-12.0,arena_top-1030.0,
                      cx+hall_half+12.0,arena_top-930.0)
        self.level4_current_loop_gate = {
            "loop":current_loop,"stage_id":last["stage_id"],
            "blue_rect":blue_rect,"blocker_rect":blocker_rect,
            "open":False,"activated":False,"tags":f"level4_loop_gate_{current_loop}",
        }
        self.level4_loop_gates.append(self.level4_current_loop_gate)

        for arena in self.level4_arenas:
            l,t,r,b=arena["rect"]
            candidates=((l-355.0,t+35.0,l-55.0,t+405.0),
                        (l-385.0,t+485.0,l-60.0,b-65.0),
                        (r+60.0,t+50.0,r+370.0,t+410.0),
                        (r+65.0,t+485.0,r+395.0,b-70.0))
            for building in candidates:
                if (not any(rects_overlap(building,floor,padding=15.0)
                            for floor in self.floor_rects)
                    and not any(rects_overlap(building,existing,padding=18.0)
                                for existing in self.building_rects)):
                    self.building_rects.append(building)
        for path in self.level4_new_level1_paths:
            self.add_level4_level1_pathside_buildings(path)
        self.level4_new_floor_rects=self.floor_rects[old_floor_count:]
        self.level4_new_building_rects=self.building_rects[old_building_count:]

    def add_level4_generated_scenery(self):
        """Render only the new map geometry, with matching solid collisions."""
        for rect in self.level4_new_building_rects:
            self.level2_custom_blockers.append(rect)
        for rect in self.level4_new_floor_rects:
            self.create_level3_scene_rect(rect, fill=MAP_FLOOR_COLOR,
                                          outline="", width=1, tags={"floor_detail"})
        # Every playable arena, connector and path receives the same Level 1
        # debris/paint details. Large 1200x1200 arenas get more than corridors.
        arena_ids = {id(arena["rect"]) for arena in self.level4_arenas}
        for rect in self.level4_new_floor_rects:
            if id(rect) in arena_ids:
                self.decorate_level4_level1_path(rect, count_override=20)
            else:
                self.decorate_level4_level1_path(rect)
        for arena in self.level4_arenas:
            cx, cy = arena["center"]
            wall = (cx - 100.0, cy - 100.0, cx + 100.0, cy + 100.0)
            self.level2_custom_blockers.append(wall)
            self.create_level3_scene_rect(wall, fill="#000000", outline="",
                                          width=1, tags={"floor_detail"})
        gate=self.level4_current_loop_gate
        self.level2_custom_blockers.append(gate["blocker_rect"])
        self.level4_bullet_blockers.append(gate["blocker_rect"])
        self.create_level3_scene_rect(gate["blue_rect"],fill="",outline="",
            width=0,tags={"level4_end_region"})
        self.add_level1_rubble_barrier(gate["blocker_rect"],horizontal=False,
            tags={gate["tags"],"level4_loop_rubble"})
        self.rebuild_world_visuals()
        self.update_map_visuals()

    def snapshot_level4_assets(self, floors=0, buildings=0, scenes=0,
                               blockers=0, bullet_blockers=0, stage_ids=()):
        """Capture exact world objects of one loop for safe stage unloading.

        Hold the original tuple and Canvas-entry identities so overlaps with
        subsequent loops cannot accidentally remove their new geometry.
        """
        return {
            "floors": list(self.floor_rects[floors:]),
            "buildings": list(self.building_rects[buildings:]),
            "scenes": list(self.level3_scene_items[scenes:]),
            "blockers": list(self.level2_custom_blockers[blockers:]),
            "bullet_blockers": list(self.level4_bullet_blockers[bullet_blockers:]),
            "stages": set(stage_ids),
        }

    def spawn_level4_entrance_marker(self, ending=False, shared_end_region=None):
        """Place a start marker on the exact same spot as the last loop's end.

        The original starter-to-loop-1 transition has no previous combat exit,
        so it keeps its own entrance marker. For every later loop (including
        the final ending area), the exit rectangle itself becomes the new
        starting/checkpoint rectangle. The return stripe sits BEHIND the
        marker on the south end of the same straight passage.
        """
        if shared_end_region is not None:
            rect = tuple(shared_end_region)
            cx = (rect[0] + rect[2]) * 0.5
            # Set the one-way stripe farther behind the shared blue exit/
            # entry region, but still inside the new area's retained path.
            stripe = (cx-177.0, rect[3]+75.0+LEVEL4_STRIPE_REAR_SHIFT,
                      cx+177.0, rect[3]+120.0+LEVEL4_STRIPE_REAR_SHIFT)
        elif ending:
            cx, cy = self.level4_last_center
            rect = (cx-145.0, cy-1240.0, cx+145.0, cy-1100.0)
            stripe = (cx-177.0, cy-1030.0+LEVEL4_STRIPE_REAR_SHIFT,
                      cx+177.0, cy-985.0+LEVEL4_STRIPE_REAR_SHIFT)
        else:
            cx, cy = self.level4_arenas[0]["center"]
            bottom = self.level4_arenas[0]["rect"][3]
            rect = (cx-145.0, bottom+100.0, cx+145.0, bottom+280.0)
            stripe = (cx-177.0, bottom+375.0+LEVEL4_STRIPE_REAR_SHIFT,
                      cx+177.0, bottom+420.0+LEVEL4_STRIPE_REAR_SHIFT)
        self.level4_loop_start_region = rect
        self.level4_loop_start_stripe = stripe
        self.create_level3_scene_rect(rect, fill="", outline="",
                                      width=0, tags={"level4_loop_start_region"})
        return rect

    def create_level4_return_stripe(self, rect):
        """Level 1-style yellow/black slanted, solid return barrier."""
        # Only one stripe exists after old geometry has been unloaded.
        x1, y1, x2, y2 = rect
        entries_before = len(self.level3_scene_items)
        self.create_level3_scene_rect(rect, fill="#ffe600", outline="#080808",
                                      width=2, tags={"level4_one_way_stripe", "floor_detail"})
        width = x2-x1
        band = width/13.0  # seven dark stripes, equally spaced yellow gaps
        slant = min((y2-y1)*.27, 13.0)
        for index in range(7):
            sx = x1+index*2*band
            ex = min(x2, sx+band)
            pts = [(sx,y1),(ex,y1),(min(x2,ex+slant),y2),(min(x2,sx+slant),y2)]
            self.create_level3_scene_polygon(pts,fill="#090909",outline="",width=1,
                tags={"level4_one_way_stripe","floor_detail"})
        self.level2_custom_blockers.append(rect)
        self.level4_bullet_blockers.append(rect)
        assets = getattr(self,"level4_active_assets",None)
        if assets is not None:
            assets["scenes"].extend(self.level3_scene_items[entries_before:])
            assets["blockers"].append(rect)
            assets["bullet_blockers"].append(rect)

    def unload_level4_assets(self, assets):
        """Delete every map, enemy and effect belonging to the previous area."""
        if not assets:
            return
        ids={id(rect) for rect in assets["floors"]}
        kept=[(rect,owner) for rect,owner in zip(self.floor_rects,self.floor_owners)
              if id(rect) not in ids]
        self.floor_rects=[rect for rect,_ in kept]
        self.floor_owners=[owner for _,owner in kept]
        ids={id(rect) for rect in assets["buildings"]}
        self.building_rects=[rect for rect in self.building_rects if id(rect) not in ids]
        for target, key in ((self.level2_custom_blockers,"blockers"),
                            (self.level4_bullet_blockers,"bullet_blockers")):
            ids={id(rect) for rect in assets[key]}
            target[:]=[rect for rect in target if id(rect) not in ids]
        removed={id(entry) for entry in assets["scenes"]}
        for entry in assets["scenes"]:
            self.canvas.delete(entry["item"])
        self.level3_scene_items=[entry for entry in self.level3_scene_items if id(entry) not in removed]
        stages=assets["stages"]
        survivors=[]; survivor_shapes=[]
        for enemy,shapes in zip(self.enemies,self.enemy_shapes):
            if enemy.get("stage") not in stages:
                survivors.append(enemy);survivor_shapes.append(shapes)
                continue
            for item in shapes:
                self.canvas.delete(item)
            for key in ("cb_icon","invul_icon","sentry_cannon_item"):
                if enemy.get(key) is not None:
                    self.canvas.delete(enemy[key])
        self.enemies,self.enemy_shapes=survivors,survivor_shapes
        self.active_enemy_stage_ids.difference_update(stages)
        self.level4_all_arenas=[arena for arena in self.level4_all_arenas
                                if arena["stage_id"] not in stages]
        self.level4_loop_gates=[gate for gate in self.level4_loop_gates
                                if gate["stage_id"] not in stages]
        # A prior loop's corpses, attack marks, particles and rubble fragments
        # must not linger into the newly activated loop.
        self.level2_corpse_hazards.clear()
        for effect in getattr(self,"level4_gate_effects",[]):
            for piece in effect["pieces"]:
                self.canvas.delete(piece["entry"]["item"])
        self.level4_gate_effects.clear()
        for effect in getattr(self,"sentry_death_effects",[]):
            self.canvas.delete(effect["ring"])
            for piece in effect["debris"]:
                self.canvas.delete(piece["item"])
        self.sentry_death_effects=[]
        for particle in getattr(self,"sentry_fx_particles",[]):
            self.canvas.delete(particle["item"])
        self.sentry_fx_particles=[]
        for item in getattr(self,"sentry_guard_line_items",set()):
            self.canvas.delete(item)
        self.sentry_guard_line_items=set()
        for item in getattr(self,"enemy_attack_items",[]):
            self.canvas.delete(item)
        self.enemy_attack_items=[]
        for item in getattr(self,"level2_attack_items",[]):
            self.canvas.delete(item)
        self.level2_attack_items=[]
        for projectile in getattr(self,"bullet_projectiles",[]):
            for key in ("item","base_item"):
                if projectile.get(key) is not None:
                    self.canvas.delete(projectile[key])
        self.bullet_projectiles=[]
        for tracer in getattr(self,"bullet_tracers",[]):
            if tracer.get("item") is not None:self.canvas.delete(tracer["item"])
        self.bullet_tracers=[]
        self.rebuild_world_visuals()
        self.update_map_visuals()

    def finish_level4_retained_path_buildings(self):
        """Populate new corridors after old-area buildings have been unloaded.

        The rearward corridor overlaps the preceding loop while it is being
        generated. Avoiding those old buildings at generation time is correct,
        but leaves empty roadside gaps once the old loop is unloaded. Fill the
        now-exposed road edges, and register the new solids with the current
        loop so they are cleaned up on the next transition.
        """
        assets = getattr(self, "level4_active_assets", None)
        if not assets:
            return
        placed = []
        for rect in assets["floors"]:
            if rect == getattr(self, "level4_ending_walled_path", None):
                continue  # No buildings beside the northern Level 2 walls.
            if rect == getattr(self, "level4_ending_city_path", None):
                # Match the initial placement: the wall's wide side wings
                # need clear space at the start of the city half.
                rect = (rect[0], rect[1] + 135.0, rect[2], rect[3])
            width = rect[2] - rect[0]
            length = rect[3] - rect[1]
            if 320.0 <= width <= 340.0 and length >= 650.0:
                placed.extend(self.add_level4_level1_pathside_buildings(rect))
        if not placed:
            return
        assets["buildings"].extend(placed)
        assets["blockers"].extend(placed)
        self.level2_custom_blockers.extend(placed)
        self.rebuild_world_visuals()

    def complete_level4_area_transition(self, force=False):
        """Commit the new checkpoint on entering its start; retire the last loop."""
        pending=getattr(self,"level4_pending_transition",None)
        if pending is None:
            return False
        rect=pending["region"]
        cx,cy=rect_center(rect)
        # Include a short margin above the entry to tolerate a dash across it.
        reached=self.player_inside_rect(rect) or (
            abs(self.player_x-cx)<=145.0 and
            rect[1]-220.0 <= self.player_y <= rect[3])
        if not (reached or force):
            return False
        if force:
            self.player_x,self.player_y=cx,cy
        self.level4_checkpoint_point=(cx,cy)
        self.level4_checkpoint_loop=pending["loop"]
        old=pending["previous"]
        self.level4_pending_transition=None
        self.unload_level4_assets(old)
        # New long connectors should retain city blocks even where they used
        # to overlap the geometry of the just-unloaded combat loop.
        self.finish_level4_retained_path_buildings()
        self.create_level4_return_stripe(pending["stripe"])
        self.update_map_visuals()
        return True

    def generate_next_level4_loop(self, shared_end_region=None):
        """Generate the next four arenas at the instant the old gate unlocks.

        In later combat loops the blue exit and the following blue starting
        checkpoint are the SAME spot, not two separate triggers along the road.
        """
        previous=self.level4_active_assets
        old=(len(self.floor_rects),len(self.building_rects),
             len(self.level3_scene_items),len(self.level2_custom_blockers),
             len(self.level4_bullet_blockers))
        self.build_level4_chain_arenas(hall_half=165.0)
        self.add_level4_generated_scenery()
        region=self.spawn_level4_entrance_marker(shared_end_region=shared_end_region)
        stages={arena["stage_id"] for arena in self.level4_arenas}
        self.level4_active_assets=self.snapshot_level4_assets(*old,stage_ids=stages)
        self.level4_pending_transition={"previous":previous,"region":region,
            "stripe":self.level4_loop_start_stripe,"loop":self.level4_loop_round}
        for arena in self.level4_arenas:
            self.spawn_level4_arena_pack(arena)
        self.active_enemy_stage_ids={self.level4_arenas[0]["stage_id"]}
        self.update_map_visuals()

    def create_level2_style_boundary(self, rect, edges=("left", "right", "top", "bottom"),
                                     south_doorway=None, tags=(), colors=None,
                                     flush_side_top=False, miter_side_top=False, miter_side_bottom=False):
        """Draw Level 2's seven 12-unit wall-depth bands in world coordinates.

        The bands are OUTSIDE the walkable floor and use Level 2's exact
        inner-to-outer gray palette. A southern doorway leaves the path-to-room
        join completely open rather than drawing a wall across the entrance.
        Canvas scene ownership ensures Level 4's streaming cleanup works.
        `flush_side_top` trims each side band at the same starting Y.
        `miter_side_top` instead joins each side band to the matching hole-rim
        band at the corresponding inset. This forms a nested square corner
        instead of two disconnected rectangular wall ends.
        """
        x1, y1, x2, y2 = rect
        colors = LEVEL2_WALL_BAND_COLORS if colors is None else colors
        for index, color in enumerate(colors):
            near, far = 12.0 * index, 12.0 * (index + 1)
            areas = []
            side_top = y1 + near if miter_side_top else (y1 if flush_side_top else y1 - far)
            side_bottom = y2-near if miter_side_bottom else y2+far
            if "left" in edges:
                areas.append((x1-far, side_top, x1-near, side_bottom))
            if "right" in edges:
                areas.append((x2+near, side_top, x2+far, side_bottom))
            if "top" in edges:
                areas.append((x1-near, y1-far, x2+near, y1-near))
            if "bottom" in edges:
                if south_doorway is None:
                    areas.append((x1-near, y2+near, x2+near, y2+far))
                else:
                    door_l, door_r = south_doorway
                    areas.extend(((x1-near, y2+near, door_l, y2+far),
                                  (door_r, y2+near, x2+near, y2+far)))
            for area in areas:
                if area[2] > area[0] and area[3] > area[1]:
                    self.create_level3_scene_rect(area, fill=color,
                        outline="", width=1,
                        tags=set(tags) | {"floor_detail", "level2_style_wall"})

    def create_level2_style_floor(self, rect, tags=()):
        """Level 2's gray floor and world-aligned diagonal crosshatch.

        Clip the 168-unit-pitch X-shaped grid to the requested floor rectangle
        so it does not extend over Level 4's roadside city or beyond Level 5's
        room walls. These scene items follow the existing camera and layering.
        """
        x1, y1, x2, y2 = rect
        floor_tags = set(tags) | {"floor_detail", "level2_style_floor"}
        self.create_level3_scene_rect(rect, fill=LEVEL2_FLOOR_COLOR,
            outline="", width=1, tags=floor_tags)

        pitch = 168.0  # Match generate_level2_map()'s normal floor grid.
        half_thickness = 1.5  # Level 2's three-unit-wide grid lines.
        for slope in (1.0, -1.0):
            limits = [x - slope*y for x in (x1, x2) for y in (y1, y2)]
            start = math.floor(min(limits) / pitch)
            stop = math.ceil(max(limits) / pitch)
            for index in range(start, stop + 1):
                intercept = index * pitch  # x - slope*y = intercept
                intersections = []
                for y in (y1, y2):
                    x = intercept + slope*y
                    if x1 - 1e-6 <= x <= x2 + 1e-6:
                        intersections.append((clamp(x, x1, x2), y))
                for x in (x1, x2):
                    y = (x - intercept) / slope
                    if y1 - 1e-6 <= y <= y2 + 1e-6:
                        intersections.append((x, clamp(y, y1, y2)))
                unique = []
                for point in intersections:
                    if not any(math.dist(point, old) < 1e-5 for old in unique):
                        unique.append(point)
                if len(unique) < 2:
                    continue
                a, b = max(((a, b) for i, a in enumerate(unique)
                            for b in unique[i+1:]),
                           key=lambda pair: math.dist(*pair))
                dx, dy = b[0] - a[0], b[1] - a[1]
                length = math.hypot(dx, dy)
                if length <= 1e-5:
                    continue
                ox, oy = -dy / length * half_thickness, dx / length * half_thickness
                self.create_level3_scene_polygon(
                    ((a[0]+ox, a[1]+oy), (b[0]+ox, b[1]+oy),
                     (b[0]-ox, b[1]-oy), (a[0]-ox, a[1]-oy)),
                    fill=LEVEL2_FLOOR_GRID_COLOR, outline="", width=1,
                    tags=floor_tags | {"level2_style_floor_grid"})

    # ------------------------------------------------------------
    # Level 5 boss. Its AI is independent of regular enemy AI:
    # Grid/Cut can overlap a dash, but Splatter freezes dashing.
    # All attack geometry is stored in WORLD units.
    # ------------------------------------------------------------
    def level5_arena_contains(self, x, y, margin=0.0):
        cx, cy = self.level5_arena_center
        half = LEVEL5_ARENA_SIZE * 0.5
        straight = half - LEVEL5_CORNER_CUT
        dx, dy = abs(x-cx), abs(y-cy)
        return (dx <= half-margin and dy <= half-margin and
                (dx <= straight-margin or dy <= straight-margin))

    def level5_boss_random_point(self, margin=105.0):
        cx, cy = self.level5_arena_center
        half = LEVEL5_ARENA_SIZE * 0.5-margin
        for _ in range(100):
            x, y = cx+random.uniform(-half,half), cy+random.uniform(-half,half)
            if self.level5_arena_contains(x,y,margin):
                return x,y
        return cx,cy

    def level5_boss_scaled_values(self):
        """Difficulty-scaled boss attacks, with capped continuous and step changes.

        D is the player's current difficulty. 'Every n D' means one full
        increment per n difficulty levels. Truncation toward zero makes the
        positive and negative difficulty steps symmetrical.
        """
        d = self.difficulty
        step = lambda interval: math.trunc(d / interval)
        return {
            'dash_cooldown': clamp(2.0 - d * 0.1, 0.5, 5.0),
            'splatter_count': int(clamp(8 + step(8) * 3, 5, 14)),
            'splatter_size': clamp(150 + 5 * d, 80, 400),
            'grid_count': int(clamp(10 + step(2), 5, 15)),
            'cut_count': int(clamp(3 + step(7), 1, 5)),
            'cut_width': clamp(120 + d * 10, 50, 350),
            'smash_radius': clamp(175 + d * 5, 100, 300),
            # Color phases and attack warning times are continuous with D.
            'color_vulnerable_duration': clamp(4.0 - d * 0.05, 3.0, 7.0),
            'color_purple_duration': clamp(4.0 + d * 0.05, 1.0, 5.0),
            'grid_warning_time': clamp(3.0 - d * 0.05, 2.0, 5.0),
            'splatter_warning_time': clamp(2.0 - d * 0.05, 1.0, 5.0),
            # Negative adjustment ADDed to the current difficulty for boss summons.
            'summon_difficulty': int(clamp(-5 + step(3), -10, 0)),
        }

    def create_level5_boss(self):
        cx, cy = self.level5_arena_center
        enemy = {
            'kind':'level5_boss','stage':'level5_boss','x':cx,'y':cy-300.0,
            'hp':100,'max_hp':100,'base_hp':100,'alive':True,
            'alerted':False,'direct_alert':False,'outside_time':0.0,
            'attack':None,'attack_time':0.0,'attack_cooldown':0.0,
            'attack_hit_timer':0.0,'attack_dir':(1.0,0.0),
            'aim_x':cx,'aim_y':cy,'projectiles':[],
            'vx':0.0,'vy':0.0,'move_time':0.0,'next_burst':0.0,
            'death_time':0.0,'death_duration':0.0,'death_vx':0.0,'death_vy':0.0,
            'color_key':None,'boss_color':None,'boss_vuln_time':0.0,
            'boss_cycle_index':0,'boss_cycle_elapsed':0.0,
            'boss_dash':None,'boss_dash_delay':0.45,'boss_special_lock':0.0,
            'boss_splatter':None,'boss_splatter_cd':8.0,
            'boss_grid':None,'boss_grid_cd':5.5,
            'boss_cut':None,'boss_cut_cd':10.0,
            'boss_smash':None,'boss_smash_cd':16.0,'boss_spawn_sequence':0,
            'boss_smash_waiting':False,'boss_smash_regen_elapsed':0.0,
            'boss_smash_regen_partial':0.0,
            'boss_radius':70.0,'radius_scale':70.0/BASE_ENEMY_RADIUS,
        }
        self.enemies.append(enemy)
        self.level5_boss = enemy
        self.level5_boss_explosions=[]
        self.enemy_shapes.append((
            self.canvas.create_oval(-1000,-1000,-900,-900,fill='#a020f0',outline='',state='hidden'),
            self.canvas.create_oval(-1000,-1000,-900,-900,fill='#731dc3',outline='',state='hidden')))
        # Boss HUD: backing, remaining HP, phase orb/symbol, and quarter-HP marks.
        # Kept separate from the normal wave counter, which Level 5 hides.
        self.level5_boss_hud_slide = 0.0
        self.level5_boss_hud = [
            self.canvas.create_rectangle(0,0,0,0,fill='#161021',outline='#a020f0',width=2,state='hidden'),
            self.canvas.create_rectangle(0,0,0,0,fill='#731dc3',outline='',state='hidden'),
            self.canvas.create_oval(0,0,0,0,fill='#a020f0',outline='',state='hidden'),
            self.canvas.create_polygon(0,0,0,0,0,0,fill='',outline='',state='hidden'),
            self.canvas.create_text(0,0,text='X',fill='#ffffff',
                font=('Arial',max(15,int(22*self.ui_scale)),'bold'),state='hidden')]
        # Tick marks are independent of the remaining-health fill, so they
        # stay anchored at 25%, 50%, and 75% as the bar slides into place.
        for _ in (0.25, 0.50, 0.75):
            self.level5_boss_hud.append(self.canvas.create_line(
                0,0,0,0,fill='#22172f',width=max(2,int(3*self.ui_scale)),state='hidden'))

    def level5_boss_hud_phase(self, boss):
        if any(e is not boss and e.get('alive',False) for e in self.enemies):
            return 'white', '#ffffff'
        key=boss.get('boss_color')
        return (key, self.weapon_color_value(key)) if key in ('red','blue') else ('purple','#a020f0')

    def update_level5_boss_hud(self):
        items=getattr(self,'level5_boss_hud',[])
        if not items:return
        boss=getattr(self,'level5_boss',None)
        visible=(self.current_level==5 and boss is not None and
                 getattr(self,'level5_arena_entered',False))
        if not visible:
            for item in items:self.canvas.itemconfigure(item,state='hidden')
            self.level5_boss_hud_slide=0.0
            return
        self.level5_boss_hud_slide=min(1.0,self.level5_boss_hud_slide+self.frame_dt/.85)
        s=self.level5_boss_hud_slide
        eased=s*s*(3.0-2.0*s)
        w=self.level3_view_width
        u=self.ui_scale
        bar_w=min(400*u,w*.59)
        x1,x2=(w-bar_w)*.5,(w+bar_w)*.5
        h=23*u
        y1=max(28.0,32*u)-(h+65*u)*(1.0-eased)
        y2=y1+h
        kind,color=self.level5_boss_hud_phase(boss)
        self.canvas.coords(items[0],x1,y1,x2,y2)
        self.canvas.coords(items[1],x1+2,y1+2,
                           x1+2+(bar_w-4)*clamp(boss['hp']/boss['max_hp'],0,1),y2-2)
        self.canvas.itemconfigure(items[0],outline=color,state='normal')
        # Green fill signals active Smash regeneration; keep the phase-colored
        # frame and left indicator unchanged for vulnerability information.
        regenerating = (boss.get('boss_smash_waiting',False) and
                        boss.get('boss_smash_regen_elapsed',0.0)>20.0 and
                        boss['hp']<boss['max_hp'] and
                        bool(self.level5_boss_spawn_slots()))
        self.canvas.itemconfigure(items[1],fill='#32d34e' if regenerating else color,
                                  state='normal')
        for index, fraction in enumerate((0.25, 0.50, 0.75), start=5):
            tick_x=x1+2+(bar_w-4)*fraction
            self.canvas.coords(items[index],tick_x,y1+2,tick_x,y2-2)
            self.canvas.itemconfigure(items[index],state='normal',
                width=max(2,int(round(3*u))))
        r=14*u
        icon_x=x1-r-10*u
        icon_y=(y1+y2)*.5
        self.canvas.coords(items[2],icon_x-r,icon_y-r,icon_x+r,icon_y+r)
        if not self.colorblind_mode:
            self.canvas.itemconfigure(items[2],fill=color,outline='#191322',state='normal')
            self.canvas.itemconfigure(items[3],state='hidden')
            self.canvas.itemconfigure(items[4],state='hidden')
        else:
            self.canvas.itemconfigure(items[2],state='hidden')
            if kind in ('red','blue'):
                points=(regular_polygon_points(icon_x,icon_y,r,6) if kind=='red'
                        else four_point_star_points(icon_x,icon_y,r,r*.40))
                self.canvas.coords(items[3],*points)
                self.canvas.itemconfigure(items[3],fill='',outline=color,
                    width=max(2,int(3*u)),state='normal')
                self.canvas.itemconfigure(items[4],state='hidden')
            else:
                self.canvas.itemconfigure(items[3],state='hidden')
                self.canvas.coords(items[4],icon_x,icon_y)
                self.canvas.itemconfigure(items[4],fill=color,state='normal')
        for item in items:self.canvas.tag_raise(item)

    def level5_boss_spawn_slots(self):
        """Live summon groups: a three-body Swarm counts as ONE slot."""
        groups={}
        for enemy in self.enemies:
            gid=enemy.get('boss_spawn_group')
            if gid is not None and enemy.get('alive',False):
                groups.setdefault(gid, []).append(enemy)
        return groups

    def level5_boss_spawn_smash_allies(self, boss, origin_x, origin_y):
        """Summon up to three Level-1/2 groups, capped at three live slots.

        Health and attacks use (current difficulty + capped summon modifier)
        captured at spawn time. Swarms have three independently damageable
        members while occupying one protected-boss slot.
        """
        active_groups = self.level5_boss_spawn_slots()
        room = max(0, 3 - len(active_groups))
        # Every Smash summon occupies a unique enemy-type slot. An entire
        # three-member Swarm counts as one type and one summon slot.
        occupied_types = {member[0]['kind'] for member in active_groups.values()}
        available_types = [kind for kind in ('close','ranged','swarm','slasher','fencer')
                           if kind not in occupied_types]
        summon_types = random.sample(available_types, min(3, room, len(available_types)))
        # This capped value is a MODIFIER, not an absolute enemy difficulty.
        # Snapshot the sum once so every member of this summon wave gets the
        # same effective difficulty even if global difficulty changes later.
        summon_modifier = self.level5_boss_scaled_values()['summon_difficulty']
        fixed_difficulty = self.difficulty + summon_modifier
        for index, kind in enumerate(summon_types):
            group_id=('level5_smash',boss['boss_spawn_sequence'])
            boss['boss_spawn_sequence']+=1
            base=3 if kind=='swarm' else 6
            # Scale HP using the snapshotted effective summon difficulty.
            hp=max(1,min(9,base+math.trunc(fixed_difficulty/5)))
            color=random.choice(('red','blue'))
            angle=random.uniform(0,math.tau)+index*math.pi
            gx=origin_x+math.cos(angle)*150.0
            gy=origin_y+math.sin(angle)*150.0
            if not self.level5_arena_contains(gx,gy,90.0):
                # Find a legal 150-unit radial spawn location even when Smash
                # lands near one of the arena's clipped corners.
                for offset in range(32):
                    trial=angle+offset*math.tau/32
                    px=origin_x+math.cos(trial)*150.0
                    py=origin_y+math.sin(trial)*150.0
                    if self.level5_arena_contains(px,py,90.0):
                        gx,gy=px,py
                        break
                else:
                    gx,gy=self.level5_boss_random_point(100.0)
            members=3 if kind=='swarm' else 1
            for member in range(members):
                a=member*math.tau/3
                x=gx+(math.cos(a)*32.0 if members==3 else 0.0)
                y=gy+(math.sin(a)*32.0 if members==3 else 0.0)
                if not self.level5_arena_contains(x,y,36.0):x,y=gx,gy
                enemy={
                    'kind':kind,'stage':'level5_smash',
                    'group_id':group_id,'boss_spawn_group':group_id,
                    'boss_spawn_difficulty':fixed_difficulty,
                    'base_hp':base,'hp':hp,'max_hp':hp,
                    'color_key':color,'alive':True,'alerted':True,
                    'direct_alert':True,'outside_time':0.0,
                    'attack':None,'attack_time':0.0,
                    'attack_cooldown':random.uniform(.45,1.2),
                    'attack_warning':False,'attack_hit_timer':0.0,
                    'attack_dir':(1.0,0.0),'aim_x':x,'aim_y':y,
                    'projectiles':[],'x':x,'y':y,'vx':0.0,'vy':0.0,
                    'move_time':0.0,'next_burst':0.0,
                    'death_time':0.0,'death_duration':ENEMY_DEATH_DURATION,
                    'death_vx':0.0,'death_vy':0.0,
                    'radius_scale':0.74 if kind=='swarm' else 1.0,
                    'l2_timer':0.0,'l2_phase':0,'l2_marks':[],
                    'l2_particles':[],'l2_seed':random.random()*math.tau,
                    'l2_spin_pulses':[],'l2_burning_projectiles':[],
                }
                self.enemies.append(enemy)
                outer=self.canvas.create_oval(-1000,-1000,-900,-900,
                    fill='#bb89ff',outline='',state='hidden')
                inner=self.canvas.create_oval(-1000,-1000,-900,-900,
                    fill='#763ca8',outline='',state='hidden')
                self.enemy_shapes.append((outer,inner))

    def level5_boss_choose_smash_escape_target(self,boss):
        """Choose the Smash escape route before its warning is displayed."""
        ox,oy=boss['x'],boss['y']
        target=None
        for _ in range(60):
            x,y=self.level5_boss_random_point(85.0)
            if math.hypot(x-ox,y-oy)>=380.0:
                target=(x,y)
                break
        if target is None:
            target=self.level5_arena_center
        return target

    def level5_boss_start_smash(self,boss):
        """Warn for 2s with the Smash circle AND its upcoming escape path."""
        boss['boss_smash']={'phase':'warning','elapsed':0.0,
            'x':boss['x'],'y':boss['y'],'particle_timer':0.0,
            'radius':self.level5_boss_scaled_values()['smash_radius'],
            'escape_target':self.level5_boss_choose_smash_escape_target(boss)}
        boss['boss_smash_cd']=0.0
        # Never start a normal dash during the stationary windup.
        boss['boss_dash']=None

    def level5_boss_smash_escape(self,boss,target=None):
        """Dash along the ALREADY highlighted route as Smash lands."""
        ox,oy=boss['x'],boss['y']
        if target is None:
            target=self.level5_boss_choose_smash_escape_target(boss)
        boss['boss_dash']={'phase':'moving','elapsed':0.0,
            'start':(ox,oy),'target':target,'last':(ox,oy),'smash_escape':True}

    def level5_boss_select_dash(self, boss):
        ox, oy = boss['x'],boss['y']
        destination = None
        best = (ox, oy)
        best_distance = 0.0
        # A normal dash should span at least 750 world units whenever the
        # cut-corner arena can accommodate that distance.
        for _ in range(100):
            x,y = self.level5_boss_random_point(85.0)
            distance = math.hypot(x-ox,y-oy)
            if distance > best_distance:
                best, best_distance = (x,y), distance
            if distance >= 750.0:
                destination=(x,y);break
        if destination is None:
            # Robust fallback in case no random sample was sufficiently far.
            cx,cy=self.level5_arena_center
            for row in range(7):
                for col in range(7):
                    x=cx-LEVEL5_ARENA_SIZE*.5+(col+.5)*300.0
                    y=cy-LEVEL5_ARENA_SIZE*.5+(row+.5)*300.0
                    if self.level5_arena_contains(x,y,85.0):
                        distance=math.hypot(x-ox,y-oy)
                        if distance > best_distance:
                            best,best_distance=(x,y),distance
            destination=best
        boss['boss_dash']={'phase':'warning','elapsed':0.0,'start':(ox,oy),
                           'target':destination,'last':(ox,oy)}

    def level5_boss_choose_grid(self, parity):
        cx,cy=self.level5_arena_center
        half=LEVEL5_ARENA_SIZE*.5
        candidates=[]
        for row in range(7):
            for col in range(7):
                if (row in (0,6) and col in (0,6)) or (row+col)%2 != parity:
                    continue
                candidates.append((cx-half+(col+.5)*300.0,
                                   cy-half+(row+.5)*300.0))
        return random.sample(candidates,self.level5_boss_scaled_values()['grid_count'])

    def level5_boss_choose_cut(self):
        cx,cy = self.level5_arena_center
        direction=random.uniform(0.0,math.tau)
        radius=random.uniform(0.0,600.0)
        offset_angle=random.uniform(0.0,math.tau)
        return {'x':cx+math.cos(offset_angle)*radius,
                'y':cy+math.sin(offset_angle)*radius,'angle':direction,
                'elapsed':0.0,'impact_fx':False}

    def level5_boss_start_splatter(self,boss):
        # Snapshot the warning duration along with attack size/count: the
        # projectiles and visual highlights must always use the same timing.
        stats=self.level5_boss_scaled_values()
        warning_time=stats['splatter_warning_time']
        places=[]
        for _ in range(stats['splatter_count']):
            size=stats['splatter_size']
            x,y=self.level5_boss_random_point(max(85.0,size*.5+25.0))
            places.append({'x':x,'y':y,'shape':random.choice(('circle','triangle','square')),
                           'size':size,'angle':random.uniform(0.0,math.tau),
                           'start':warning_time+len(places)*.15,'flight':.55,'fx':False})
        boss['boss_splatter']={'elapsed':0.0,'targets':places,'warning_time':warning_time}
        boss['boss_splatter_cd']=15.0

    def level5_boss_spark(self,x,y,color,count=8,spread=110.0,size_scale=1.0):
        # World-anchored, lightweight particles: do not move with camera.
        for _ in range(count):
            angle=random.random()*math.tau
            speed=random.uniform(60.0,spread)
            r=max(1.4,random.uniform(3.0,6.5)*size_scale*self.level3_effect_scale())
            sx,sy=self.world_to_screen(x,y)
            item=self.canvas.create_oval(sx-r,sy-r,sx+r,sy+r,fill=color,outline='')
            duration=random.uniform(.22,.48)
            self.particles.append({'item':item,'world_x':x,'world_y':y,
                'vx':math.cos(angle)*speed,'vy':math.sin(angle)*speed,
                'radius':r,'time':duration,'duration':duration,
                'start_color':color,'fade_color':'#26112f',
                'enemy_attack_particle':True})

    def level5_boss_explode(self,x,y,color,radius,large=False):
        """Sentry-style expanding ring and scattering debris, anchored in world space."""
        self.level5_boss_explosions.append({'x':x,'y':y,'color':color,
            'radius':radius,'elapsed':0.0,'duration':.70 if large else .52})
        pieces=46 if large else 23
        for _ in range(pieces):
            theta=random.random()*math.tau
            rr=random.uniform(10.0,radius*.35)
            self.level5_boss_spark(x+math.cos(theta)*rr,y+math.sin(theta)*rr,
                color,2,430.0 if large else 250.0,size_scale=2.2 if large else 1.7)

    def level5_boss_segment_hit(self,x1,y1,x2,y2,r):
        px,py=self.player_x,self.player_y
        vx,vy=x2-x1,y2-y1
        length2=vx*vx+vy*vy
        t=clamp(((px-x1)*vx+(py-y1)*vy)/length2,0.0,1.0) if length2>1e-8 else 0.0
        return math.hypot(px-(x1+t*vx),py-(y1+t*vy)) <= r+self.player_world_radius

    def update_level5_boss(self):
        if self.respawn_enemy_ignore_remaining > 0.0:
            return
        if self.current_level!=5:return
        boss=getattr(self,'level5_boss',None)
        if boss is None or not boss.get('alive') or not self.level5_arena_entered:return
        if self.level5_entry_transition is not None or self.death_phase is not None:return
        boss['alerted']=True
        dt=self.frame_dt
        boss['vx']=boss['vy']=0.0
        boss['move_time']=0.0
        boss['boss_guarded']=any(e is not boss and e.get('alive',False) for e in self.enemies)
        # Red/blue: clamp(4 - D*0.05, 3, 7) seconds.
        # Purple: clamp(4 + D*0.05, 1, 5) seconds.
        # Re-evaluate when difficulty changes, and preserve overshoot across phases.
        stats=self.level5_boss_scaled_values()
        boss['boss_cycle_elapsed']+=dt
        while True:
            duration=(stats['color_vulnerable_duration'] if boss['boss_cycle_index']==0
                      else stats['color_purple_duration'])
            if boss['boss_cycle_elapsed']<duration:
                break
            boss['boss_cycle_elapsed']-=duration
            boss['boss_cycle_index']=(boss['boss_cycle_index']+1)%2
            boss['boss_color']=None
        if boss['boss_cycle_index']==0:
            if boss['boss_color'] not in ('red','blue'):
                boss['boss_color']=random.choice(('red','blue'))
        else:
            boss['boss_color']=None
        boss['color_key']=boss['boss_color']
        # Existing active explosion rings have a short screen-independent life.
        for fx in list(self.level5_boss_explosions):
            fx['elapsed']+=dt
            if fx['elapsed']>=fx['duration']:
                self.level5_boss_explosions.remove(fx)
        # A Smash stays on hold until all summons have been defeated.
        if boss.get('boss_smash_waiting'):
            if not self.level5_boss_spawn_slots():
                boss['boss_smash_waiting']=False
                boss['boss_smash_cd']=15.0
                boss['boss_smash_regen_elapsed']=0.0
                boss['boss_smash_regen_partial']=0.0
            else:
                previous=boss['boss_smash_regen_elapsed']
                boss['boss_smash_regen_elapsed']+=dt
                if boss['boss_smash_regen_elapsed']>20.0:
                    boss['boss_smash_regen_partial']+=max(0.0,
                        boss['boss_smash_regen_elapsed']-max(previous,20.0))
                    heals=int(boss['boss_smash_regen_partial'])
                    if heals:
                        boss['hp']=min(boss['max_hp'],boss['hp']+heals)
                        boss['boss_smash_regen_partial']-=heals
        for key in ('boss_splatter_cd','boss_cut_cd','boss_dash_delay',
                    'boss_special_lock','boss_smash_cd'):
            boss[key]=max(0.0,boss.get(key,0.0)-dt)

        # Grid repeats indefinitely. The next warning begins as soon as the
        # prior set lands: active damage and the next highlight coexist.
        grid=boss.get('boss_grid')
        if grid is None:
            parity=random.randint(0,1)
            grid={'sets':[{'elapsed':0.0,'marks':self.level5_boss_choose_grid(parity),
                           'parity':parity,'fx':False,'spark_timer':0.0,
                           'warning_time':stats['grid_warning_time']}],
                  'next_parity':1-parity,'round':0}
            boss['boss_grid']=grid
        new_sets=[]
        for current in grid['sets']:
            old=current['elapsed']
            current['elapsed']+=dt
            warning_time=current['warning_time']
            if old<warning_time<=current['elapsed']+1e-9:
                parity=grid['next_parity']
                grid['next_parity']=1-parity
                grid['round']+=1
                new_sets.append({'elapsed':max(0.0,current['elapsed']-warning_time),
                    'marks':self.level5_boss_choose_grid(parity),
                    'parity':parity,'fx':False,'spark_timer':0.0,
                    'warning_time':self.level5_boss_scaled_values()['grid_warning_time']})
            if warning_time<=current['elapsed']+1e-9<warning_time+1.0:
                if not current['fx']:
                    for x,y in current['marks']:
                        self.level5_boss_spark(x,y,'#b562e8',19,230,size_scale=2.1)
                    current['fx']=True
                current['spark_timer']+=dt
                if current['spark_timer']>=.12:
                    current['spark_timer']-=.12
                    for x,y in current['marks']:
                        self.level5_boss_spark(x+random.uniform(-120,120),
                            y+random.uniform(-120,120),'#b562e8',3,170,size_scale=1.65)
                if any(abs(self.player_x-x)<=140+self.player_world_radius and
                       abs(self.player_y-y)<=140+self.player_world_radius
                       for x,y in current['marks']):
                    self.kill_player(source=boss)
        grid['sets']=[s for s in grid['sets']
                      if s['elapsed']<s['warning_time']+1.0]+new_sets

        # Cut operates independently of Grid and can coexist with a dash.
        cuts=boss.get('boss_cut')
        if cuts is not None:
            cuts['elapsed']+=dt
            if (len(cuts['strikes'])<cuts['count'] and
                    cuts['elapsed']>=len(cuts['strikes'])*1.5):
                cuts['strikes'].append(self.level5_boss_choose_cut())
            for strike in cuts['strikes']:
                strike['elapsed']+=dt
                if 1.5<=strike['elapsed']<2.5:
                    ux,uy=math.cos(strike['angle']),math.sin(strike['angle'])
                    if not strike['impact_fx']:
                        # A strong impact burst running along the slash's length.
                        for j in range(-7,8):
                            self.level5_boss_spark(strike['x']+j*135*ux,
                                strike['y']+j*135*uy,'#bf41e6',9,220,size_scale=2.0)
                        strike['impact_fx']=True
                    strike['spark_timer']=strike.get('spark_timer',0.0)+dt
                    if strike['spark_timer']>=.1:
                        strike['spark_timer']-=.1
                        travel=clamp((strike['elapsed']-1.5),0,1)
                        # A moving orb following the slash, like the Slasher's
                        # red mover, with a short purple particle wake.
                        pos=(travel*2-1)*2000.0
                        x=strike['x']+ux*pos;y=strike['y']+uy*pos
                        self.level5_boss_spark(x,y,'#bf41e6',9,180,size_scale=1.75)
                    if self.point_in_oriented_rect(self.player_x,self.player_y,
                            strike['x'],strike['y'],strike['angle'],4000.0,cuts['width'],
                            extra=self.player_world_radius):
                        self.kill_player(source=boss)
            if cuts['elapsed']>=(cuts['count']-1)*1.5+2.5:
                boss['boss_cut']=None
        elif boss['boss_cut_cd']<=0.0:
            stats=self.level5_boss_scaled_values()
            boss['boss_cut']={'elapsed':0.0,'strikes':[self.level5_boss_choose_cut()],
                             'count':stats['cut_count'],'width':stats['cut_width']}
            boss['boss_cut_cd']=10.0

        # Splatter is stationary for its full warning, 8 flights and impacts.
        splat=boss.get('boss_splatter')
        if splat is not None:
            splat['elapsed']+=dt
            t=splat['elapsed']
            for target in splat['targets']:
                start,flight=target['start'],target['flight']
                if start+flight<=t<start+flight+.5:
                    if not target['fx']:
                        self.level5_boss_explode(target['x'],target['y'],
                            '#a97eff',target['size']*.5)
                        target['fx']=True
                    if (math.hypot(self.player_x-target['x'],
                            self.player_y-target['y'])
                            <=target['size']*.5+self.player_world_radius):
                        self.kill_player(source=boss)
            if t>=splat['warning_time']+(len(splat['targets'])-1)*.15+.55+.5:
                boss['boss_splatter']=None

        # Smash warning is stationary. Land an explosion, summon up to 3
        # groups (capped at 3 live), and escape immediately.
        smash=boss.get('boss_smash')
        if smash is not None:
            smash['elapsed']+=dt
            if smash["phase"]=="warning" and smash["elapsed"]+1e-9>=2.0:
                smash['phase']='damage';smash['elapsed']-=2.0
                self.level5_boss_explode(smash['x'],smash['y'],
                    '#a97eff',smash['radius'],large=True)
                self.level5_boss_spawn_smash_allies(boss,smash['x'],smash['y'])
                boss['boss_smash_waiting']=True
                boss['boss_smash_regen_elapsed']=0.0
                boss['boss_smash_regen_partial']=0.0
                self.level5_boss_smash_escape(boss,smash['escape_target'])
            if smash['phase']=='damage':
                smash['particle_timer']+=dt
                if smash['particle_timer']>=.13:
                    smash['particle_timer']-=.13
                    for _ in range(12):
                        a=random.uniform(0,math.tau);radius=random.uniform(0,smash['radius'])
                        self.level5_boss_spark(smash['x']+math.cos(a)*radius,
                            smash['y']+math.sin(a)*radius,'#a97eff',
                            2,140,size_scale=1.6)
                if math.hypot(self.player_x-smash['x'],
                        self.player_y-smash['y'])<=smash['radius']+self.player_world_radius:
                    self.kill_player(source=boss)
                if smash['elapsed']>=2.0:boss['boss_smash']=None

        # Stationary attacks take priority over starting a new normal dash.
        # They cannot overlap each other, but neither suppresses Grid/Cut.
        if boss['boss_splatter'] is None and boss['boss_smash'] is None and boss['boss_dash'] is None:
            if boss['boss_special_lock']<=0.0:
                if boss['boss_smash_cd']<=0.0 and not boss['boss_smash_waiting']:
                    self.level5_boss_start_smash(boss)
                elif boss['boss_splatter_cd']<=0.0:
                    self.level5_boss_start_splatter(boss)

        dash=boss.get('boss_dash')
        stationary=(boss['boss_splatter'] is not None or
                    (boss['boss_smash'] is not None and boss['boss_smash']['phase']=='warning'))
        if not stationary:
            if dash is None:
                if (boss['boss_dash_delay']<=0.0 and boss['boss_special_lock']<=0.0 and
                    boss['boss_splatter_cd']>0.0 and
                    boss['boss_smash'] is None):
                    self.level5_boss_select_dash(boss)
            else:
                dash['elapsed']+=dt
                if dash['phase']=='warning' and dash['elapsed']>=1.5:
                    dash['phase']='moving';dash['elapsed']=0.0
                    dash['last']=(boss['x'],boss['y'])
                elif dash['phase']=='moving':
                    t=clamp(dash['elapsed']/.5,0.0,1.0)
                    x0,y0=boss['x'],boss['y']
                    tx=dash['start'][0]+(dash['target'][0]-dash['start'][0])*t
                    ty=dash['start'][1]+(dash['target'][1]-dash['start'][1])*t
                    distance=math.hypot(tx-x0,ty-y0)
                    steps=max(1,math.ceil(distance/10.0))
                    allowed=True
                    for step in range(1,steps+1):
                        a=step/steps
                        px=x0+(tx-x0)*a;py=y0+(ty-y0)*a
                        if not self.level5_arena_contains(px,py,70.0):
                            allowed=False;break
                        boss['x'],boss['y']=px,py
                    if self.level5_boss_segment_hit(x0,y0,boss['x'],boss['y'],70.0):
                        self.kill_player(source=boss)
                    if not allowed or t>=1.0:
                        boss['boss_dash']=None
                        cooldown=self.level5_boss_scaled_values()['dash_cooldown']
                        boss['boss_dash_delay']=cooldown
                        boss['boss_special_lock']=cooldown

    def draw_level5_boss_attacks(self):
        # Reset categories on every draw, including before the encounter.
        self.level5_boss_warning_layers = {}
        if self.current_level!=5:return
        boss=getattr(self,'level5_boss',None)
        if boss is None or not boss.get('alive') or not self.level5_arena_entered:return
        scale=self.world_to_pixel*self.camera_zoom
        # Each boss warning is tracked separately so overlapping telegraphs
        # have a fixed priority, independent of attack/update order.
        self.level5_boss_warning_layers = {
            name: [] for name in ("grid", "cut", "smash", "splatter", "dash")
        }
        def register(item,warning=False):
            self.enemy_attack_items.append(item)
            if isinstance(warning, str) and warning in self.level5_boss_warning_layers:
                self.level5_boss_warning_layers[warning].append(item)
            return item
        def poly(points,color,stipple='gray50',warning=False):
            coords=[]
            for x,y in points:
                sx,sy=self.world_to_screen(x,y);coords.extend((sx,sy))
            return register(self.canvas.create_polygon(*coords,fill=color,
                outline='',stipple=stipple),warning)
        def rect(x,y,size,color,stipple='gray50',warning=False):
            half=size*.5
            xa,ya=self.world_to_screen(x-half,y-half)
            xb,yb=self.world_to_screen(x+half,y+half)
            return register(self.canvas.create_rectangle(xa,ya,xb,yb,
                fill=color,outline='',stipple=stipple),warning)
        def circle(x,y,size,color,stipple='gray50',warning=False):
            """Draw a 360-degree cone as a filled, stippled polygon.

            Tkinter's oval stipple is unreliable on some Windows renderers;
            polygon stippling works for both Smash and round Splatter areas.
            Damage areas and warnings use gray50 (50% visible).
            """
            sx, sy = self.world_to_screen(x, y)
            radius = size * .5 * scale
            points = [sx, sy]
            for step in range(49):
                angle = math.tau * step / 48
                points.extend((sx + math.cos(angle) * radius,
                               sy + math.sin(angle) * radius))
            return register(self.canvas.create_polygon(*points,
                fill=color, outline='', stipple=stipple), warning)
        def shape(x,y,size,kind,color,angle=0.0,stipple='gray50',warning=False):
            if kind=='circle':return circle(x,y,size,color,stipple,warning)
            if kind=='triangle':
                r=size*.64
                angles=(angle-math.pi/2,angle+math.pi/6,angle+5*math.pi/6)
                points=[(x+math.cos(a)*r,y+math.sin(a)*r) for a in angles]
            else:
                r=size*.5
                ca,sa=math.cos(angle),math.sin(angle)
                points=[(x+u*ca-v*sa,y+u*sa+v*ca)
                        for u,v in ((-r,-r),(r,-r),(r,r),(-r,r))]
            return poly(points,color,stipple,warning)
        def beam(x,y,angle,length,width,color,stipple='gray50',warning=False):
            ux,uy=math.cos(angle),math.sin(angle);vx,vy=-uy,ux
            return poly([(x+sx*ux*length/2+sy*vx*width/2,
                          y+sx*uy*length/2+sy*vy*width/2)
                        for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))],
                        color,stipple,warning)
        dash=boss.get('boss_dash')
        if dash is not None:
            ax,ay=dash['start'];bx,by=dash['target']
            length=math.hypot(bx-ax,by-ay)
            if length>.001:
                is_warning=dash['phase']=='warning'
                beam((ax+bx)*.5,(ay+by)*.5,math.atan2(by-ay,bx-ax),
                    length,140.0,'#a020f0' if is_warning else '#8d19d5',
                    'gray50' if is_warning else '',
                    'dash' if is_warning else False)
        splat=boss.get('boss_splatter')
        if splat is not None:
            t=splat['elapsed']
            for target in splat['targets']:
                start,flight=target['start'],target['flight']
                # The large randomly rotated landing shape is a warning. Its
                # small flying decoration uses separate dark-purple artwork.
                if t<start+flight:
                    shape(target['x'],target['y'],target['size'],target['shape'],
                          '#653cf9',target['angle'],warning='splatter')
                if start<=t<start+flight:
                    p=clamp((t-start)/flight,0,1)
                    circle(boss['x']+(target['x']-boss['x'])*p,
                        boss['y']+(target['y']-boss['y'])*p,
                        38.0,'#332157',stipple='')
                if start+flight<=t<start+flight+.5:
                    shape(target['x'],target['y'],target['size'],target['shape'],
                          '#a97eff',target['angle'],stipple='gray50')
        grid=boss.get('boss_grid')
        if grid is not None:
            for current in grid['sets']:
                active=current['elapsed']+1e-9>=current['warning_time']
                for x,y in current['marks']:
                    rect(x,y,280.0,'#b562e8' if active else '#b88dd2',
                         'gray50',warning='grid' if not active else False)
        cuts=boss.get('boss_cut')
        if cuts is not None:
            for strike in cuts['strikes']:
                if strike['elapsed']>=2.5:continue
                active=strike['elapsed']>=1.5
                beam(strike['x'],strike['y'],strike['angle'],4000.0,cuts['width'],
                    '#bf41e6' if active else '#ce90f4',
                    'gray50',warning='cut' if not active else False)
                if active:
                    progress=clamp(strike['elapsed']-1.5,0,1)
                    ux,uy=math.cos(strike['angle']),math.sin(strike['angle'])
                    location=(progress*2-1)*2000.0
                    circle(strike['x']+ux*location,strike['y']+uy*location,
                        52.0,'#ed9dff',stipple='')
        smash=boss.get('boss_smash')
        if smash is not None:
            active=smash['phase']=='damage'
            circle(smash['x'],smash['y'],smash['radius']*2,
                '#a97eff' if active else '#653cf9',
                'gray50',warning='smash' if not active else False)
            if not active:
                # Telegraph the escape dash DURING the circular Smash warning.
                # Use the exact destination the boss will dash toward when the
                # Smash lands, with the same 140-unit width as normal dashes.
                bx,by=smash['escape_target']
                ax,ay=smash['x'],smash['y']
                length=math.hypot(bx-ax,by-ay)
                if length>.001:
                    beam((ax+bx)*.5,(ay+by)*.5,math.atan2(by-ay,bx-ax),
                        length,140.0,'#a020f0','gray50',warning='dash')
        # Opaque, expanding impact rings like Sentry explosions, at world
        # positions so camera motion cannot pull the effect along with it.
        for fx in self.level5_boss_explosions:
            t=clamp(fx['elapsed']/fx['duration'],0.0,1.0)
            sx,sy=self.world_to_screen(fx['x'],fx['y'])
            rad=(fx['radius']*(.20+.80*t))*scale
            item=register(self.canvas.create_oval(sx-rad,sy-rad,sx+rad,sy+rad,
                fill='',outline=blend_color(fx['color'],'#332157',t*.75),
                width=max(2,int((9-6*t)*scale))))
        # Existing ally links. Boss is shielded whenever any one is alive.
        for ally in self.enemies:
            if ally is boss or not ally.get('alive',False):continue
            x0,y0=self.world_to_screen(boss['x'],boss['y'])
            x1,y1=self.world_to_screen(ally['x'],ally['y'])
            register(self.canvas.create_line(x0,y0,x1,y1,fill='#a020f0',
                width=max(2,int(5.0*scale))))
        # Explicit warning priority is applied in ensure_attack_effect_layers()
        # AFTER all summoned enemy attacks have also been drawn.

    def raise_level5_attack_highlights(self):
        """Raise non-Grid telegraphs in priority order.

        Grid warnings are deliberately NOT raised here: the final attack
        effect pass places them just above the world, below every damage area.
        Higher warnings retain Cut < Smash < Splatter < Dash < summons.
        """
        if self.current_level != 5 or not getattr(self, 'level5_arena_entered', False):
            return
        layers = getattr(self, 'level5_boss_warning_layers', {})
        for group in ('cut', 'smash', 'splatter', 'dash'):
            for item in layers.get(group, ()):
                self.canvas.tag_raise(item)
        # Level 1 Brawler/Ranger warnings and Level 2 Swarm/Slasher/Fencer
        # warnings all belong to the boss's summoned allies.
        for item in getattr(self, 'level5_spawned_highlight_items', ()):
            self.canvas.tag_raise(item)
        for item in getattr(self, 'level2_effect_layers', {}).get('highlight', ()):
            self.canvas.tag_raise(item)

    def level5_boss_ray_square_hit(self, sx, sy, dx, dy, cx, cy, half):
        """Exact ray/axis-aligned 140x140 boss hitbox in screen pixels."""
        low,high=0.0,float('inf')
        for origin,direction,center in ((sx,dx,cx),(sy,dy,cy)):
            if abs(direction)<1e-9:
                if abs(origin-center)>half:return None
                continue
            a=(center-half-origin)/direction;b=(center+half-origin)/direction
            low=max(low,min(a,b));high=min(high,max(a,b))
            if high<low:return None
        return low if high>=0.0 else None

    def level5_cutcorner_outline(self, size, cut, outside_offset=0.0):
        """Closed, stepped corner outline for the arena and hole wall rings.

        `outside_offset` expands the hole boundary without filling the four
        square corner recesses. Every ring has the same twelve-sided silhouette.
        """
        cx, cy = self.level5_arena_center
        side = size * .5 + outside_offset
        return [
            (cx-side+cut, cy-side), (cx+side-cut, cy-side),
            (cx+side-cut, cy-side+cut), (cx+side, cy-side+cut),
            (cx+side, cy+side-cut), (cx+side-cut, cy+side-cut),
            (cx+side-cut, cy+side), (cx-side+cut, cy+side),
            (cx-side+cut, cy+side-cut), (cx-side, cy+side-cut),
            (cx-side, cy-side+cut), (cx-side+cut, cy-side+cut),
        ]

    def level5_arena_outline(self):
        """Clockwise 2100 x 2100 platform with 300 x 300 square cut corners."""
        return self.level5_cutcorner_outline(LEVEL5_ARENA_SIZE, LEVEL5_CORNER_CUT)

    def create_level5_mesh_path(self, rect, exit_bridge=False):
        """Open lattice bridge, with independent entrance and northern exit geometry."""
        x1, y1, x2, y2 = rect
        entries = []
        mesh_tags = {"floor_detail", "level5_mesh"}
        if exit_bridge:
            mesh_tags.add("level5_exit_mesh")
        def add_rect(area, color):
            self.create_level3_scene_rect(area, fill=color, outline="", width=1,
                tags=mesh_tags)
            entries.append(self.level3_scene_items[-1])
        def add_poly(points, color):
            self.create_level3_scene_polygon(points, fill=color, outline="", width=1,
                tags=mesh_tags)
            entries.append(self.level3_scene_items[-1])

        # Leave the mesh transparent: the black hole must show THROUGH it.
        # The floor collider remains, but its Canvas rectangle has no fill.
        # Two alternating 45-degree families, clipped at the physical bridge edges.
        pitch = 90.0
        half_thickness = 2.0  # Four-unit-wide diagonals instead of ten.
        for slope in (1.0, -1.0):
            limits = [x - slope*y for x in (x1, x2) for y in (y1, y2)]
            for index in range(math.floor(min(limits)/pitch), math.ceil(max(limits)/pitch)+1):
                intercept = index*pitch
                ends = []
                for y in (y1,y2):
                    x = intercept+slope*y
                    if x1 <= x <= x2:
                        ends.append((x,y))
                for x in (x1,x2):
                    y=(x-intercept)/slope
                    if y1 <= y <= y2:
                        ends.append((x,y))
                if len(ends)<2:
                    continue
                a,b=max(((a,b) for i,a in enumerate(ends) for b in ends[i+1:]),
                        key=lambda pair: math.dist(*pair))
                length=math.dist(a,b)
                if length<.01:
                    continue
                ox=-(b[1]-a[1])*half_thickness/length
                oy=(b[0]-a[0])*half_thickness/length
                add_poly(((a[0]+ox,a[1]+oy),(b[0]+ox,b[1]+oy),
                          (b[0]-ox,b[1]-oy),(a[0]-ox,a[1]-oy)),"#989898")
        # All four sides have slim outlines, including the top and bottom.
        # Draw last to keep the edge joins clean over the lattice diagonals.
        rail = 8.0
        add_rect((x1, y1, x1+rail, y2), "#8b8b8b")
        add_rect((x2-rail, y1, x2, y2), "#8b8b8b")
        add_rect((x1, y1, x2, y1+rail), "#8b8b8b")
        add_rect((x1, y2-rail, x2, y2), "#8b8b8b")
        if exit_bridge:
            self.level5_exit_mesh_scene_entries = entries
        else:
            self.level5_mesh_scene_entries = entries

    def move_level5_mesh(self, delta_y):
        """Retract the physical bridge and all its decorative Canvas geometry."""
        x1,y1,x2,y2=self.level5_mesh_rect
        self.level5_mesh_rect=(x1,y1+delta_y,x2,y2+delta_y)
        self.floor_rects[self.level5_mesh_floor_index]=self.level5_mesh_rect
        for entry in self.level5_mesh_scene_entries:
            if entry["kind"] == "polygon":
                entry["points"]=[(x,y+delta_y) for x,y in entry["points"]]
            else:
                x1,y1,x2,y2=entry["rect"]
                entry["rect"]=(x1,y1+delta_y,x2,y2+delta_y)

    def move_level5_exit_mesh(self, delta_y):
        """Slide northern bridge DOWN into the hole without moving the entrance bridge."""
        x1,y1,x2,y2=self.level5_exit_mesh_rect
        self.level5_exit_mesh_rect=(x1,y1+delta_y,x2,y2+delta_y)
        self.floor_rects[self.level5_exit_mesh_floor_index]=self.level5_exit_mesh_rect
        for entry in self.level5_exit_mesh_scene_entries:
            if entry["kind"] == "polygon":
                entry["points"]=[(x,y+delta_y) for x,y in entry["points"]]
            else:
                x1,y1,x2,y2=entry["rect"]
                entry["rect"]=(x1,y1+delta_y,x2,y2+delta_y)

    def unlock_level5_exit(self):
        """The bridge lowers only on boss defeat, never when the arena is entered."""
        if self.current_level != 5 or getattr(self,"level5_exit_bridge_visible",False):
            return
        self.level5_exit_bridge_visible=True
        self.level5_exit_bridge_elapsed=0.0
        self.level5_exit_bridge_open=False
        # At victory, ease from the midpoint camera back to the player's normal
        # overworld view and resume ordinary follow behavior.
        self.level5_exit_camera_pan_elapsed = 0.0
        self.level5_exit_camera_follow_blend = 0.0
        self.level5_exit_zoom_from_view = self.level3_view_width
        self.level5_exit_zoom_from_scale = self.world_to_pixel
        self.level5_exit_zoom_to_view = self.main_size
        self.level5_exit_zoom_to_scale = 1.0

    def update_level5_exit(self):
        """Update northern bridge, then detect entry into the final region."""
        if self.current_level != 5 or self.death_phase is not None:
            return
        if getattr(self,"level5_exit_bridge_visible",False) and not self.level_completed:
            self.level5_exit_camera_pan_elapsed = min(
                LEVEL5_EXIT_CAMERA_PAN_DURATION,
                self.level5_exit_camera_pan_elapsed + self.frame_dt)
            t = self.level5_exit_camera_pan_elapsed / LEVEL5_EXIT_CAMERA_PAN_DURATION
            ease = t*t*(3.0-2.0*t)
            self.level5_exit_camera_follow_blend = ease
            if self.level5_entry_transition is None:
                from_view = getattr(self, 'level5_exit_zoom_from_view', self.level3_view_width)
                to_view = getattr(self, 'level5_exit_zoom_to_view', self.main_size)
                pixels = int(round(from_view + (to_view - from_view) * ease))
                self.apply_level3_viewport(pixels, pixels)
                from_scale = getattr(self, 'level5_exit_zoom_from_scale', self.world_to_pixel)
                to_scale = getattr(self, 'level5_exit_zoom_to_scale', 1.0)
                self.world_to_pixel = from_scale + (to_scale - from_scale) * ease
                self.camera_zoom = 1.0
                self.update_level5_camera()
        if getattr(self,"level5_exit_bridge_visible",False) and not self.level5_exit_bridge_open:
            old=self.level5_exit_bridge_elapsed
            self.level5_exit_bridge_elapsed=min(LEVEL5_EXIT_BRIDGE_LOWER_DURATION,
                old+self.frame_dt)
            t=self.level5_exit_bridge_elapsed/LEVEL5_EXIT_BRIDGE_LOWER_DURATION
            ease=t*t*(3.0-2.0*t)
            self.move_level5_exit_mesh(LEVEL5_EXIT_BRIDGE_RETRACT*(ease-self.level5_exit_bridge_ease))
            self.level5_exit_bridge_ease=ease
            if t>=1.0:
                self.level5_exit_bridge_open=True
                # Snap to the exact target so subsequent collisions have no drift.
                correction=self.level5_exit_bridge_target_rect[1]-self.level5_exit_mesh_rect[1]
                if abs(correction)>1e-7:
                    self.move_level5_exit_mesh(correction)
        if (self.level5_exit_bridge_open and not self.level_completed
                and self.level5_entry_transition is None):
            x1,y1,x2,y2=self.level5_exit_region
            if x1<=self.player_x<=x2 and y1<=self.player_y<=y2:
                self.begin_level5_completion()

    def configure_level5_cutscene_scene(self, width, height):
        """Lay out the ending cutscene to match the supplied still image."""
        self.level5_cutscene_width = width
        self.level5_cutscene_height = height
        w, h = width, height
        scale_x = w / 1200.0
        scale_y = h / 1600.0
        self.canvas.coords(self.level5_cutscene_bg, 0, 0, w, h)
        self.canvas.itemconfigure(self.level5_cutscene_bg, fill="#000000")

        # Smooth stepped nighttime gradient, exactly #000000 to #222222.
        band_count = len(self.level5_cutscene_sky_bands)
        for i, item in enumerate(self.level5_cutscene_sky_bands):
            strength = i / max(1, band_count - 1)
            shade = round(0x22 * strength)
            y1 = h * i / band_count
            y2 = h * (i + 1) / band_count
            self.canvas.coords(item, 0, y1, w, y2)
            self.canvas.itemconfigure(item, fill=f"#{shade:02x}{shade:02x}{shade:02x}", state='normal')

        # Crescent moon starts above the screen and descends fully into view
        # over the buildings' 2-second downward pan. Keep its final circle
        # comfortably inside the portrait viewport on any screen size.
        moon_r = min(42 * self.ui_scale, w * 0.08, h * 0.08)
        moon_cx = min(w - moon_r - 8.0, max(moon_r + 8.0, w * 0.78))
        self.level5_cutscene_moon_target_y = max(moon_r + 10.0, h * 0.15)
        self.level5_cutscene_moon_start_y = -moon_r * 2.1
        self.level5_cutscene_moon_travel = (self.level5_cutscene_moon_target_y
                                           - self.level5_cutscene_moon_start_y)
        self.canvas.coords(self.level5_cutscene_moon,
            moon_cx - moon_r, self.level5_cutscene_moon_start_y - moon_r,
            moon_cx + moon_r, self.level5_cutscene_moon_start_y + moon_r)
        self.canvas.itemconfigure(self.level5_cutscene_moon, fill="#f0df00", state='normal')
        hollow_offset = moon_r * 0.42
        self.canvas.coords(self.level5_cutscene_moon_hollow,
            moon_cx - moon_r + hollow_offset,
            self.level5_cutscene_moon_start_y - moon_r * 0.98,
            moon_cx + moon_r + hollow_offset,
            self.level5_cutscene_moon_start_y + moon_r * 0.98)
        self.canvas.itemconfigure(self.level5_cutscene_moon_hollow, fill="#070707", state='normal')

        self.level5_cutscene_city_items = []
        self.level5_cutscene_building_items = []

        def place_building(item, x, top_y, width_px, color):
            y2 = h + 220 * scale_y
            self.canvas.coords(item, x, top_y, x + width_px, y2)
            self.canvas.itemconfigure(item, fill=color, state='normal')

        # Back row: dark silhouettes behind the front buildings.
        # These positions are tuned to the provided end-screen still.
        back_specs = [
            (-35 * scale_x, 590 * scale_y, 235 * scale_x, "#2c2c2c"),
            (245 * scale_x, 525 * scale_y, 290 * scale_x, "#2f2f2f"),
            (560 * scale_x, 545 * scale_y, 295 * scale_x, "#313131"),
            (840 * scale_x, 505 * scale_y, 280 * scale_x, "#363636"),
            (1110 * scale_x, 610 * scale_y, 135 * scale_x, "#3a3a3a"),
        ]
        active_back = []
        for idx, item in enumerate(self.level5_cutscene_back_buildings):
            if idx < len(back_specs):
                x, top, width_px, color = back_specs[idx]
                place_building(item, x, top, width_px, color)
                active_back.append(item)
            else:
                self.canvas.itemconfigure(item, state='hidden')

        # Middle row silhouettes.
        mid_specs = [
            (70 * scale_x, 660 * scale_y, 270 * scale_x, "#383838"),
            (655 * scale_x, 610 * scale_y, 325 * scale_x, "#3c3c3c"),
        ]
        active_mid = []
        for idx, item in enumerate(self.level5_cutscene_mid_buildings):
            if idx < len(mid_specs):
                x, top, width_px, color = mid_specs[idx]
                place_building(item, x, top, width_px, color)
                active_mid.append(item)
            else:
                self.canvas.itemconfigure(item, state='hidden')

        # Front row: the three visible buildings from the supplied still.
        front_specs = [
            (-10 * scale_x, 810 * scale_y, 340 * scale_x, "#4a4a4a"),
            (395 * scale_x, 945 * scale_y, 455 * scale_x, "#4a4a4a"),
            (965 * scale_x, 760 * scale_y, 275 * scale_x, "#4a4a4a"),
        ]
        active_front = []
        for idx, item in enumerate(self.level5_cutscene_front_buildings):
            if idx < len(front_specs):
                x, top, width_px, color = front_specs[idx]
                place_building(item, x, top, width_px, color)
                active_front.append(item)
            else:
                self.canvas.itemconfigure(item, state='hidden')

        # Front-row windows: left 3x2, center 4x2, right 2x2.
        win_index = 0
        def place_window_grid(build_x, build_top, cols, rows, margin_x, margin_y, win_w, win_h, gap_x, gap_y):
            nonlocal win_index
            for row in range(rows):
                for col in range(cols):
                    item = self.level5_cutscene_windows[win_index]
                    wx1 = build_x + margin_x + col * (win_w + gap_x)
                    wy1 = build_top + margin_y + row * (win_h + gap_y)
                    self.canvas.coords(item, wx1, wy1, wx1 + win_w, wy1 + win_h)
                    self.canvas.itemconfigure(item, fill="#000000", state='normal')
                    win_index += 1

        # Use 60x60 windows as requested before, scaled to the final end screen.
        win_w = 60 * scale_x
        win_h = 60 * scale_y
        place_window_grid(-10 * scale_x, 810 * scale_y, 3, 2,
                          30 * scale_x, 42 * scale_y, win_w, win_h,
                          26 * scale_x, 24 * scale_y)
        place_window_grid(395 * scale_x, 945 * scale_y, 4, 2,
                          42 * scale_x, 40 * scale_y, win_w, win_h,
                          28 * scale_x, 24 * scale_y)
        place_window_grid(965 * scale_x, 760 * scale_y, 2, 2,
                          36 * scale_x, 46 * scale_y, win_w, win_h,
                          28 * scale_x, 28 * scale_y)
        for item in self.level5_cutscene_windows[win_index:]:
            self.canvas.itemconfigure(item, state='hidden')

        # Final building stacking order: far back -> middle -> front -> windows.
        self.level5_cutscene_city_items = active_back + active_mid + active_front + list(self.level5_cutscene_windows[:win_index])
        self.level5_cutscene_building_items = list(self.level5_cutscene_city_items)

        # Smaller helicopter silhouette based on the provided helicopter image.
        # Use the same reference proportions, but scaled down to sit on the
        # middle building roof exactly like the screenshot.
        model_w = 622.0
        model_h = 300.0
        heli_scale = min(w * 0.17 / model_w, h * 0.085 / model_h)
        heli_width = model_w * heli_scale
        origin_x = w * 0.5 - heli_width * 0.5
        center_building_roof = 945 * scale_y
        origin_y = center_building_roof - model_h * heli_scale - 16.0 * scale_y
        fill = "#b0b0b0"

        def heli_rect(item, x1, y1, x2, y2):
            self.canvas.coords(item,
                origin_x + x1 * heli_scale, origin_y + y1 * heli_scale,
                origin_x + x2 * heli_scale, origin_y + y2 * heli_scale)
            self.canvas.itemconfigure(item, fill=fill, outline="", state="normal")

        heli_rect(self.level5_cutscene_heli_tail_fin, 0, 95, 66, 221)
        heli_rect(self.level5_cutscene_heli_tail, 65, 138, 193, 221)
        heli_rect(self.level5_cutscene_heli_body, 193, 78, 514, 299)
        heli_rect(self.level5_cutscene_heli_cockpit, 400, 78, 622, 299)
        heli_rect(self.level5_cutscene_heli_skid_left, 353, 36, 412, 78)
        heli_rect(self.level5_cutscene_heli_rotor, 158, 0, 606, 36)
        for item in (self.level5_cutscene_heli_skid_right,
                     self.level5_cutscene_heli_strut_l1,
                     self.level5_cutscene_heli_strut_l2,
                     self.level5_cutscene_heli_strut_r1,
                     self.level5_cutscene_heli_strut_r2):
            self.canvas.itemconfigure(item, state="hidden")
        self.level5_cutscene_heli_items = [
            self.level5_cutscene_heli_tail_fin,
            self.level5_cutscene_heli_tail,
            self.level5_cutscene_heli_body,
            self.level5_cutscene_heli_cockpit,
            self.level5_cutscene_heli_skid_left,
            self.level5_cutscene_heli_rotor,
        ]

        self.level5_cutscene_text_visible = False
        self.level5_cutscene_text_target = (w * 0.5, h * 0.48)
        self.level5_cutscene_text_start = (w * 0.5, -120 * scale_y)
        # Smaller third line below the title and final time. Wrap it so the
        # exact English sentence fits the narrow portrait end-cutscene view.
        self.level5_cutscene_hint_target = (w * 0.5, h * 0.67)
        self.level5_cutscene_hint_start = (w * 0.5, -35 * scale_y)
        complete_message = self.level5_complete_message()
        self.canvas.coords(self.level5_complete_text, *self.level5_cutscene_text_start)
        self.canvas.itemconfigure(self.level5_complete_text,
                                  text=complete_message, justify="center", state='hidden')
        self.canvas.coords(self.level5_unlock_hint_text, *self.level5_cutscene_hint_start)
        self.canvas.itemconfigure(self.level5_unlock_hint_text,
                                  text=self.tr("level_select_unlocked_hint"),
                                  width=w * 0.86, state='hidden')

    def level5_complete_message(self):
        """Only completed full playthroughs show the localized ending text."""
        if not self.full_playthrough:
            return ""
        message = self.tr("game_complete")
        if self.run_final_seconds is not None:
            message += f"\n{self.tr('total_time')} {self.format_game_time(self.run_final_seconds)}"
        return message

    def move_level5_cutscene_items(self, items, dx, dy):
        for item in items:
            self.canvas.move(item, dx, dy)

    def begin_level5_completion(self):
        """Fade completely to black BEFORE changing the portrait camera.

        Once fully black, resize to the 1200x1600-unit ending view and
        reveal the animated city cutscene behind the opaque overlay.
        """
        if self.current_level != 5 or self.level_completed or not self.level5_exit_bridge_open:
            return
        self.level_completed = True
        if self.full_playthrough and self.run_start_time is not None:
            self.run_final_seconds = max(0.0, time.perf_counter() - self.run_start_time)
        # Record completion at the exit trigger, before the end cutscene begins.
        self.log_playthrough_event("COMPLETEGAME")
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        fit = min(1.0, (self.screen_w-80.0)/LEVEL5_FINISH_VIEW_WIDTH,
                  (self.screen_h-80.0)/LEVEL5_FINISH_VIEW_HEIGHT)
        fit = max(0.1, fit)
        width = max(240, int(round(LEVEL5_FINISH_VIEW_WIDTH*fit)))
        height = max(320, int(round(LEVEL5_FINISH_VIEW_HEIGHT*fit)))
        cx = (self.level5_exit_region[0]+self.level5_exit_region[2])*.5
        cy = (self.level5_exit_region[1]+self.level5_exit_region[3])*.5
        self.level5_finish_transition = {
            "phase": "fade_to_black", "elapsed": 0.0,
            "start_w": self.level3_view_width, "start_h": self.level3_view_height,
            "end_w": width, "end_h": height,
            "start_scale": self.world_to_pixel,
            "end_scale": width / LEVEL5_FINISH_VIEW_WIDTH,
            "start_camera": (self.level5_camera_center_x,self.level5_camera_center_y),
            "end_camera": (cx,cy),
        }
        self.canvas.itemconfigure(self.level5_cutscene_bg, state="hidden")
        self.canvas.itemconfigure(self.level5_complete_text, state="hidden")
        self.canvas.itemconfigure(self.level5_unlock_hint_text, state="hidden")
        self.set_fade_alpha(0.0)

    def update_level5_completion(self):
        transition = getattr(self, "level5_finish_transition", None)
        if (self.current_level != 5 or transition is None
                or getattr(self, "return_menu_transition", None) is not None):
            # The menu return owns the fade once it begins. Otherwise this
            # cutscene's return phase could keep the menu black during fade-in.
            return
        phase = transition["phase"]
        if phase == "fade_to_black":
            transition["elapsed"] = min(LEVEL5_FINISH_FADE_TO_BLACK_DURATION,
                                        transition["elapsed"] + self.frame_dt)
            t = transition["elapsed"] / LEVEL5_FINISH_FADE_TO_BLACK_DURATION
            ease = t*t*(3.0-2.0*t)
            # Do not touch the viewport, world scale or camera until fully black.
            self.set_fade_alpha(ease)
            if t >= 1.0:
                self.set_fade_alpha(1.0)
                transition["phase"] = "zoom_while_black"
                transition["elapsed"] = 0.0
        elif phase == "zoom_while_black":
            transition["elapsed"] = min(LEVEL5_FINISH_ZOOM_DURATION,
                                        transition["elapsed"] + self.frame_dt)
            t = transition["elapsed"] / LEVEL5_FINISH_ZOOM_DURATION
            ease = t*t*(3.0-2.0*t)
            def lerp(a, b):
                return a + (b-a)*ease
            w = int(round(lerp(transition["start_w"],transition["end_w"])))
            h = int(round(lerp(transition["start_h"],transition["end_h"])))
            self.apply_level3_viewport(w, h)
            self.world_to_pixel = lerp(transition["start_scale"],transition["end_scale"])
            self.camera_zoom = 1.0
            self.level5_camera_center_x = lerp(transition["start_camera"][0],transition["end_camera"][0])
            self.level5_camera_center_y = lerp(transition["start_camera"][1],transition["end_camera"][1])
            self.update_level5_camera()
            # Keep the entire scene covered, including while the window resizes.
            self.set_fade_alpha(1.0)
            if t >= 1.0:
                self.level5_game_complete = True
                self.configure_level5_cutscene_scene(w, h)
                self.canvas.itemconfigure(self.level5_cutscene_bg,state="normal")
                self.canvas.itemconfigure(self.level5_cutscene_moon,state="normal")
                self.canvas.itemconfigure(self.level5_cutscene_moon_hollow,state="normal")
                transition["phase"] = "fade_in_scene"
                transition["elapsed"] = 0.0
        elif phase == "fade_in_scene":
            transition["elapsed"] = min(LEVEL5_CUTSCENE_FADE_IN_DURATION,
                                        transition["elapsed"] + self.frame_dt)
            t = transition["elapsed"] / LEVEL5_CUTSCENE_FADE_IN_DURATION
            ease = t*t*(3.0-2.0*t)
            self.set_fade_alpha(1.0-ease)
            if t >= 1.0:
                self.set_fade_alpha(0.0)
                transition["phase"] = "hold"
                transition["elapsed"] = 0.0
        elif phase == "hold":
            transition["elapsed"] += self.frame_dt
            if transition["elapsed"] >= 1.0:
                transition["phase"] = "animate_scene"
                transition["elapsed"] = 0.0
                transition["heli_last_progress"] = 0.0
                transition["city_last_progress"] = 0.0
        elif phase == "animate_scene":
            # Helicopter waits 1 second overall via the hold phase, then flies upward
            # fully out of frame over 5 seconds. Buildings also wait 1 second overall,
            # then move down and leave the screen over 2 seconds.
            transition["elapsed"] += self.frame_dt
            w = getattr(self, 'level5_cutscene_width', self.level3_view_width)
            h = getattr(self, 'level5_cutscene_height', self.level3_view_height)
            # Helicopter motion: 5 seconds straight upward.
            heli_t = min(1.0, transition["elapsed"] / 5.0)
            heli_ease = heli_t * heli_t * (3.0 - 2.0 * heli_t)
            heli_delta = heli_ease - transition.get("heli_last_progress", 0.0)
            transition["heli_last_progress"] = heli_ease
            self.move_level5_cutscene_items(self.level5_cutscene_heli_items, 0.0, -(h * 0.95) * heli_delta)
            # Buildings and moon move downward over 2 seconds.
            city_t = min(1.0, transition["elapsed"] / 2.0)
            city_ease = city_t * city_t * (3.0 - 2.0 * city_t)
            city_delta = city_ease - transition.get("city_last_progress", 0.0)
            transition["city_last_progress"] = city_ease
            self.move_level5_cutscene_items(self.level5_cutscene_city_items, 0.0, (h * 1.08) * city_delta)
            # Move both shapes together; finish with the entire crescent visible.
            self.move_level5_cutscene_items(
                [self.level5_cutscene_moon, self.level5_cutscene_moon_hollow],
                0.0, self.level5_cutscene_moon_travel * city_delta)
            if self.full_playthrough:
                if city_t >= 1.0 and not transition.get("text_started", False):
                    transition["text_started"] = True
                    self.canvas.itemconfigure(self.level5_complete_text, state='normal')
                    self.canvas.itemconfigure(self.level5_unlock_hint_text, state='normal')
                    self.canvas.coords(self.level5_complete_text, *getattr(self, 'level5_cutscene_text_start', (w*0.5, -120)))
                    self.canvas.coords(self.level5_unlock_hint_text, *getattr(self, 'level5_cutscene_hint_start', (w*0.5, -35)))
                    transition["phase"] = "text_in"
                    transition["text_elapsed"] = 0.0
            elif heli_t >= 1.0:
                # Level Select plays the complete five-second flyaway, but
                # never displays "Game Complete!" or a completion time.
                self.canvas.itemconfigure(self.level5_complete_text, state='hidden')
                self.canvas.itemconfigure(self.level5_unlock_hint_text, state='hidden')
                transition["phase"] = "return_to_menu"
                transition["elapsed"] = 0.0
        elif phase == "text_in":
            # Continue helicopter movement while the text drops in from the top.
            w = getattr(self, 'level5_cutscene_width', self.level3_view_width)
            h = getattr(self, 'level5_cutscene_height', self.level3_view_height)
            transition["elapsed"] += self.frame_dt
            # Continue helicopter upward until total 5 seconds has elapsed.
            heli_t = min(1.0, transition["elapsed"] / 5.0)
            heli_ease = heli_t * heli_t * (3.0 - 2.0 * heli_t)
            heli_delta = heli_ease - transition.get("heli_last_progress", 0.0)
            transition["heli_last_progress"] = heli_ease
            self.move_level5_cutscene_items(self.level5_cutscene_heli_items, 0.0, -(h * 0.95) * heli_delta)
            # Text drop-in animation.
            transition["text_elapsed"] = min(1.0, transition.get("text_elapsed", 0.0) + self.frame_dt)
            t = transition["text_elapsed"] / 1.0
            ease = t * t * (3.0 - 2.0 * t)
            sx, sy = getattr(self, 'level5_cutscene_text_start', (w*0.5, -120))
            tx, ty = getattr(self, 'level5_cutscene_text_target', (w*0.5, h*0.5))
            self.canvas.coords(self.level5_complete_text, sx + (tx - sx) * ease, sy + (ty - sy) * ease)
            hsx, hsy = self.level5_cutscene_hint_start
            htx, hty = self.level5_cutscene_hint_target
            self.canvas.coords(self.level5_unlock_hint_text,
                               hsx + (htx - hsx) * ease, hsy + (hty - hsy) * ease)
            if t >= 1.0 and heli_t >= 1.0:
                transition["phase"] = "text"
                transition["elapsed"] = 0.0
        elif phase == "text":
            # Show the final full-run result briefly after the helicopter
            # finishes leaving the screen, then return automatically.
            transition["elapsed"] += self.frame_dt
            if transition["elapsed"] >= 3.0:
                # Mark Level Select permanently unlocked when the complete
                # campaign's ending cutscene has finished.
                if self.full_playthrough:
                    self.unlock_level_select()
                transition["phase"] = "return_to_menu"
                transition["elapsed"] = 0.0
        elif phase == "return_to_menu":
            transition["elapsed"] = min(0.85, transition["elapsed"] + self.frame_dt)
            self.set_fade_alpha(transition["elapsed"] / 0.85)
            if transition["elapsed"] >= 0.85:
                self.set_fade_alpha(1.0)
                self.begin_return_to_main_menu(already_black=True)

    def level5_midpoint_camera_target(self):
        """Halfway between player and the arena center, in world units."""
        cx, cy = self.level5_arena_center
        return ((self.player_x+cx)*0.5, (self.player_y+cy)*0.5)

    def update_level5_camera(self):
        """Track the player/arena midpoint after the smooth entry animation."""
        if self.current_level != 5 or not getattr(self,"level5_arena_entered",False):
            return
        if (getattr(self, "level5_entry_transition", None) is None
                and getattr(self, "level5_finish_transition", None) is None
                and not getattr(self, "level5_game_complete", False)):
            midpoint_x, midpoint_y = self.level5_midpoint_camera_target()
            blend = getattr(self, "level5_exit_camera_follow_blend", 0.0)
            self.level5_camera_center_x = midpoint_x+(self.player_x-midpoint_x)*blend
            self.level5_camera_center_y = midpoint_y+(self.player_y-midpoint_y)*blend
        cam_x = self.level5_camera_center_x
        cam_y = self.level5_camera_center_y
        scale = self.world_to_pixel * self.camera_zoom
        self.player_center_x = self.level3_view_width*.5 + (self.player_x-cam_x)*scale
        self.player_center_y = self.level3_view_height*.5 + (self.player_y-cam_y)*scale
        self.sync_level3_player_camera(self.world_to_pixel)

    def update_level5_arena_depth(self):
        """Expose only the facing arena wall segments, with joined corners.

        Previously, seven complete shifted platform silhouettes stacked at
        the bridge junction, creating staircase-shaped wall ends. A band is
        now a quad between two parallax outlines, and non-facing edges do not
        render. This leaves a continuous graduated wall, not stray slabs.
        """
        if self.current_level != 5:
            return
        cx, cy = self.level5_arena_center
        nx=clamp((self.player_x-cx)/LEVEL5_ARENA_SIZE*.85,-1.0,1.0)
        ny=clamp((self.player_y-cy)/LEVEL5_ARENA_SIZE*.85,-1.0,1.0)
        points = self.level5_arena_polygon
        for entry, band, edge in self.level5_depth_entries:
            a, b = points[edge], points[(edge+1) % len(points)]
            dx, dy = b[0]-a[0], b[1]-a[1]
            # The polygon is clockwise in screen (Y-down) coordinates.
            # Only a wall facing toward the parallax displacement is exposed.
            exposed = (dy*nx-dx*ny) > 0.00001
            entry["level5_depth_hidden"] = not exposed
            near, far = band*18.0, (band+1)*18.0
            entry["points"] = ((a[0]+nx*near,a[1]+ny*near),
                               (b[0]+nx*near,b[1]+ny*near),
                               (b[0]+nx*far,b[1]+ny*far),
                               (a[0]+nx*far,a[1]+ny*far))

    def enter_level5_arena(self):
        """Begin the entry animation without snapping geometry or the camera."""
        if self.current_level != 5 or self.level5_arena_entered:
            return
        self.level5_arena_entered = True
        self.level5_boss_hud_slide=0.0
        boss = getattr(self, "level5_boss", None)
        if boss is not None and boss.get("alive", False):
            boss["alerted"] = True
        cx, cy = self.level5_arena_center
        # A 2500x2500 world-unit view, fitted onto the monitor.
        view_pixels = min(self.screen_w-80, self.screen_h-80,
                          max(self.main_size, int(round(1080*self.ui_scale))))
        view_pixels = max(300, int(view_pixels))
        self.level5_arena_arrival = (cx, cy+600.0)
        self.level5_entry_transition = {
            "elapsed": 0.0,
            "duration": LEVEL5_ENTRY_TRANSITION_DURATION,
            "from_player": (self.player_x, self.player_y),
            "to_player": self.level5_arena_arrival,
            "from_camera": (self.player_x, self.player_y),
            "to_camera": ((cx+self.level5_arena_arrival[0])*.5,
                          (cy+self.level5_arena_arrival[1])*.5),
            "from_view": self.level3_view_width,
            "to_view": view_pixels,
            "from_scale": self.world_to_pixel,
            "to_scale": view_pixels/LEVEL5_CAMERA_WORLD_SIZE,
            "last_ease": 0.0,
        }
        self.level5_camera_center_x = self.player_x
        self.level5_camera_center_y = self.player_y
        # The distance fog is removed on entry, while the geometry and the
        # viewport animate together over the next 1.6 seconds.
        self.canvas.itemconfigure(self.darkness_overlay, state="hidden")
        self.update_level5_camera()

    def update_level5_entry(self):
        if self.current_level != 5 or self.death_phase is not None:
            return
        transition = getattr(self, "level5_entry_transition", None)
        if transition is not None:
            transition["elapsed"] = min(transition["duration"],
                                        transition["elapsed"]+self.frame_dt)
            t = transition["elapsed"]/transition["duration"]
            ease = t*t*(3.0-2.0*t)  # Smoothstep: zero velocity at both ends.
            def interpolate(a, b):
                return a+(b-a)*ease
            self.player_x = interpolate(transition["from_player"][0],
                                        transition["to_player"][0])
            self.player_y = interpolate(transition["from_player"][1],
                                        transition["to_player"][1])
            self.move_level5_mesh(LEVEL5_MESH_RETRACT*(ease-transition["last_ease"]))
            transition["last_ease"] = ease
            pixels = int(round(interpolate(transition["from_view"], transition["to_view"])))
            self.apply_level3_viewport(pixels, pixels)
            self.world_to_pixel = interpolate(transition["from_scale"],
                                              transition["to_scale"])
            self.camera_zoom = 1.0
            self.level5_camera_center_x = interpolate(transition["from_camera"][0],
                                                      transition["to_camera"][0])
            self.level5_camera_center_y = interpolate(transition["from_camera"][1],
                                                      transition["to_camera"][1])
            self.update_level5_camera()
            if t >= 1.0:
                # End on exact coordinates to avoid tiny accumulated offsets.
                self.player_x, self.player_y = transition["to_player"]
                self.world_to_pixel = transition["to_scale"]
                self.level5_entry_transition = None
                self.update_level5_camera()
        elif not self.level5_arena_entered:
            cx, cy = self.level5_arena_center
            # Player crosses from the suspended bridge onto the platform.
            if (abs(self.player_x-cx) <= LEVEL5_PATH_WIDTH*.5
                    and self.player_y <= cy+LEVEL5_ARENA_SIZE*.5-35.0):
                self.enter_level5_arena()
        else:
            self.update_level5_camera()
        self.update_level5_arena_depth()

    def prepare_level5_from_menu(self, reuse_prepared=False):
        """Level 5: long Level 2 road, gradient, retracting mesh, raised arena."""
        if not reuse_prepared:
            self.prepare_level3_from_menu()
        for enemy in self.enemies:
            for key in ("cb_icon", "invul_icon", "sentry_cannon_item"):
                if enemy.get(key) is not None:
                    self.canvas.delete(enemy[key])
        for shapes in self.enemy_shapes:
            for item in shapes:
                self.canvas.delete(item)
        self.enemies=[]
        self.enemy_shapes=[]
        self.clear_level3_custom_items()
        self.canvas.delete(getattr(self,"level3_border",""))
        for name in ("map_rect_items","dark_pathway_effect_items","floor_decoration_items"):
            for item in getattr(self,name,[]):
                self.canvas.delete(item)
        for group in getattr(self,"building_items",[]):
            for item in group:
                self.canvas.delete(item)
        self.building_items=[]
        self.current_level=5
        self.selected_level=5
        self.level_completed=False
        self.level3_road_active=False
        self.level3_road_stage=-1
        self.level3_road_sections=[]
        self.level3_exit_animation=None
        self.level3_pan=None
        self.level3_ending_exit_rect=None
        self.level3_road_finish=False
        self.level4_ending_region=None
        self.level4_ending_reached=False
        self.level4_pending_transition=None
        self.level2_elevator_phase=None
        self.level2_is_ending_layout=False
        self.active_enemy_stage_ids.clear()
        self.stage_definitions=[]
        self.checkpoints=[]
        self.ending_area=None
        self.building_rects=[]
        self.floor_decorations=[]
        self.level2_custom_blockers=[]
        self.level4_bullet_blockers=[]
        self.level2_corpse_hazards=[]
        self.reset_level3_viewport()
        self.canvas.configure(bg="#222222")
        self.camera_zoom=1.0
        self.world_to_pixel=self.ui_scale
        self.level5_arena_center=(0.0,-3000.0)
        self.level5_arena_entered=False
        self.level5_entry_transition=None
        cx,cy=self.level5_arena_center
        half=LEVEL5_ARENA_SIZE*.5
        cut=LEVEL5_CORNER_CUT
        half_road=LEVEL5_PATH_WIDTH*.5
        # Anchor the bridge/road join to the hole's SOUTH edge, rather than
        # an outdated fixed bridge length. Both the Level 2 road floor and its
        # nested wall bands now meet the hole's wall rings at the same Y.
        bridge_back = cy + LEVEL5_HOLE_SIZE * 0.5
        # Keep the bridge length derived from arena and hole dimensions so
        # resizing either won't reopen a gap at this junction.
        assert abs(bridge_back-(cy+half+LEVEL5_MESH_LENGTH)) < 1e-6
        rear_end = 1700.0 - LEVEL5_ENTRANCE_SHORTEN
        self.level5_entry_path=(-half_road,bridge_back,half_road,rear_end)
        self.level5_mesh_rect=(-half_road,cy+half,half_road,bridge_back)
        # Two overlapping rectangles describe exactly the cut-corner footprint.
        arena_middle=(cx-half,cy-half+cut,cx+half,cy+half-cut)
        arena_spine=(cx-half+cut,cy-half,cx+half-cut,cy+half)
        # Northern exit: Level 2 crossed floor beyond the hole; the mesh
        # drops down from the exit side once the boss dies.
        north_join=cy-LEVEL5_HOLE_SIZE*.5
        north_end=north_join-LEVEL5_EXIT_ROAD_LENGTH
        self.level5_exit_path=(cx-half_road,north_end,cx+half_road,north_join)
        self.level5_exit_bridge_target_rect=(cx-half_road,cy-half-LEVEL5_MESH_LENGTH,
                                              cx+half_road,cy-half)
        self.level5_exit_mesh_rect=(self.level5_exit_bridge_target_rect[0],
            self.level5_exit_bridge_target_rect[1]-LEVEL5_EXIT_BRIDGE_RETRACT,
            self.level5_exit_bridge_target_rect[2],
            self.level5_exit_bridge_target_rect[3]-LEVEL5_EXIT_BRIDGE_RETRACT)
        self.level5_exit_region=(cx-145.0,north_end+245.0,
                                  cx+145.0,north_end+475.0)
        self.level5_exit_bridge_visible=False
        self.level5_exit_bridge_open=False
        self.level5_exit_bridge_elapsed=0.0
        self.level5_exit_bridge_ease=0.0
        self.level5_exit_camera_pan_elapsed=0.0
        self.level5_exit_camera_follow_blend=0.0
        self.level5_finish_transition=None
        self.level5_game_complete=False
        self.floor_rects=[self.level5_entry_path,self.level5_mesh_rect,
                          arena_middle,arena_spine,self.level5_exit_path,
                          self.level5_exit_mesh_rect]
        self.floor_owners=["level5_entrance","level5_mesh","level5_arena",
                           "level5_arena","level5_exit_road","level5_exit_mesh"]
        self.level5_mesh_floor_index=1
        self.level5_exit_mesh_floor_index=5
        # Layering from bottom: #222222 outside -> seven continuous wall
        # rings on every side and at the four corner cutouts -> black hole.
        outside = self.canvas.create_rectangle(-1000,-1000,-900,-900,
                                                fill="#222222",outline="")
        self.level5_wall_background_entries = []
        self.level5_background_items = [outside]
        # Make the wall a real seven-band RING, not stacked solid polygons.
        # Each edge segment is joined to its counterpart in the next outline:
        # this traces all twelve sides, including all four hole cut corners,
        # without accidentally painting across the hole or cutting off bands.
        for index in reversed(range(len(LEVEL5_WALL_BAND_COLORS))):
            inner = self.level5_cutcorner_outline(
                LEVEL5_HOLE_SIZE, LEVEL5_HOLE_CORNER_CUT,
                outside_offset=index*12.0)
            outer = self.level5_cutcorner_outline(
                LEVEL5_HOLE_SIZE, LEVEL5_HOLE_CORNER_CUT,
                outside_offset=(index+1)*12.0)
            for edge in range(len(inner)):
                following = (edge+1) % len(inner)
                points = (inner[edge], inner[following],
                          outer[following], outer[edge])
                # Match each horizontal band to its corresponding vertical
                # entrance-wall band using a nested 90-degree miter. The
                # horizontal strip ends at the INNER edge of that side band;
                # the vertical strip starts at the same band's INNER Y.
                # The result is an uninterrupted L-shaped corner on each
                # side of the entrance, rather than a vertical stub or a
                # cut-off strip at the same X for every band.
                sections = [points]
                if edge in (0,6):  # North and south openings; both have mitered turns.
                    mouth = LEVEL5_PATH_WIDTH*.5 + index*12.0
                    south_left = min(p[0] for p in points)
                    south_right = max(p[0] for p in points)
                    inner_y, outer_y = inner[edge][1], outer[edge][1]
                    sections = []
                    if south_left < cx-mouth:
                        sections.append(((south_left,inner_y),(cx-mouth,inner_y),
                                         (cx-mouth,outer_y),(south_left,outer_y)))
                    if south_right > cx+mouth:
                        sections.append(((cx+mouth,inner_y),(south_right,inner_y),
                                         (south_right,outer_y),(cx+mouth,outer_y)))
                for section in sections:
                    item = self.canvas.create_polygon(-1000,-1000,-900,-900,
                        fill=LEVEL5_WALL_BAND_COLORS[index], outline="")
                    self.level5_wall_background_entries.append((item,section))
                    self.level5_background_items.append(item)
        self.level5_hole_polygon = self.level5_cutcorner_outline(
            LEVEL5_HOLE_SIZE, LEVEL5_HOLE_CORNER_CUT)
        self.level5_hole_item = self.canvas.create_polygon(
            *([-1000,-1000]*len(self.level5_hole_polygon)),
            fill="#000000",outline="")
        self.level5_background_items.append(self.level5_hole_item)
        self.level5_hole_rect=(cx-LEVEL5_HOLE_SIZE*.5,cy-LEVEL5_HOLE_SIZE*.5,
                               cx+LEVEL5_HOLE_SIZE*.5,cy+LEVEL5_HOLE_SIZE*.5)
        # The 330-unit entrance uses Level 2's precise grey crossed floor.
        self.create_level2_style_floor(self.level5_entry_path,tags={"level5_entry_floor"})
        # The road-side walls turn into the hole's south wall at a clean
        # right angle. Offset each band's top Y by its inset, matching the
        # per-band south-rim mouth above; this is the nested square outline
        # of the supplied reference, mirrored on the left and right sides.
        self.create_level2_style_boundary(self.level5_entry_path,
            edges=("left","right"),tags={"level5_entrance_walls"},
            colors=LEVEL5_WALL_BAND_COLORS, miter_side_top=True)
        # Level 2's rear white threshold fades ALL the way out to the outer
        # faces of its 84-unit wall bands, not only across the 330-unit floor.
        # Each side retains its seven-band profile as it fades to white.
        gradient_length=1000.0
        gradient_top=rear_end-gradient_length
        for index in range(20):
            amount=index/19.0
            y1=gradient_top+index*gradient_length/20
            y2=gradient_top+(index+1)*gradient_length/20
            floor_color=blend_color(LEVEL2_FLOOR_COLOR,"#ffffff",amount)
            item=self.create_level3_scene_rect((-half_road,y1,half_road,y2),
                fill=floor_color,outline="",width=1,
                tags={"floor_detail","level5_rear_white_gradient"})
            self.canvas.itemconfigure(item,stipple="gray50")
            for wall_index, wall_color in enumerate(LEVEL5_WALL_BAND_COLORS):
                near=wall_index*12.0
                far=(wall_index+1)*12.0
                # Fade brighter near the path, but keep the last wall band
                # exactly #222222 so it blends into the outside environment.
                fade_strength=amount*(1.0-wall_index/(len(LEVEL5_WALL_BAND_COLORS)-1))
                faded_wall=blend_color(wall_color,"#ffffff",fade_strength)
                for side_rect in ((-half_road-far,y1,-half_road-near,y2),
                                  (half_road+near,y1,half_road+far,y2)):
                    item=self.create_level3_scene_rect(side_rect,
                        fill=faded_wall,outline="",width=1,
                        tags={"floor_detail","level5_rear_white_gradient",
                              "level5_rear_wall_gradient"})
                    self.canvas.itemconfigure(item,stipple="gray50")
        # The back half of the faded threshold is scenery, not accessible.
        self.level5_rear_invisible_wall=(-half_road-20.0,gradient_top+gradient_length*.5,
                                          half_road+20.0,rear_end)
        self.level2_custom_blockers.append(self.level5_rear_invisible_wall)
        self.create_level5_mesh_path(self.level5_mesh_rect)
        # Reuse Level 2's floor and seven wall bands for the northbound exit.
        self.create_level2_style_floor(self.level5_exit_path,tags={"level5_exit_floor"})
        self.create_level2_style_boundary(self.level5_exit_path,
            edges=("left","right"),tags={"level5_exit_walls"},
            colors=LEVEL5_WALL_BAND_COLORS,miter_side_bottom=True)
        # Level 2 ending-style white threshold, this time at the northern end.
        for i in range(20):
            y1=north_end+i*LEVEL5_EXIT_GRADIENT_LENGTH/20.0
            y2=north_end+(i+1)*LEVEL5_EXIT_GRADIENT_LENGTH/20.0
            amount=1.0-i/19.0
            floor_color=blend_color(LEVEL2_FLOOR_COLOR,"#ffffff",amount)
            item=self.create_level3_scene_rect((cx-half_road,y1,cx+half_road,y2),
                fill=floor_color,outline="",width=1,
                tags={"floor_detail","level5_exit_white_gradient"})
            self.canvas.itemconfigure(item,stipple="gray50")
            for band,color in enumerate(LEVEL5_WALL_BAND_COLORS):
                near=band*12.0;far=(band+1)*12.0
                faded=blend_color(color,"#ffffff",amount*(1.0-band/6.0))
                for side in ((cx-half_road-far,y1,cx-half_road-near,y2),
                             (cx+half_road+near,y1,cx+half_road+far,y2)):
                    item=self.create_level3_scene_rect(side,fill=faded,outline="",width=1,
                        tags={"floor_detail","level5_exit_white_gradient"})
                    self.canvas.itemconfigure(item,stipple="gray50")
        self.create_level3_scene_rect(self.level5_exit_region,
            fill="",outline="",width=0,
            tags={"floor_detail","level5_exit_region"})
        self.create_level5_mesh_path(self.level5_exit_mesh_rect,exit_bridge=True)
        self.level5_arena_polygon=self.level5_arena_outline()
        # Draw only visible edge faces, outermost/darkest first. Full nested
        # platform silhouettes used to create stair-step artifacts by the bridge.
        self.level5_depth_entries=[]
        for band in reversed(range(len(LEVEL5_DEPTH_BAND_COLORS))):
            for edge in range(len(self.level5_arena_polygon)):
                self.create_level3_scene_polygon(((0,0),(0,0),(0,0),(0,0)),
                    fill=LEVEL5_DEPTH_BAND_COLORS[band],outline="",width=1,
                    tags={"floor_detail","level5_arena_depth"})
                self.level5_depth_entries.append((self.level3_scene_items[-1],band,edge))
        # Arena surface: 7x7 grid of 300x300 bricks, minus the four corner
        # bricks to form the 300x300 cut corners. Alternate slightly darker
        # bricks in a checkerboard pattern similar to a chessboard.
        tile_size = 300.0
        start_x = cx - half
        start_y = cy - half
        for row in range(7):
            for col in range(7):
                if (row, col) in ((0, 0), (0, 6), (6, 0), (6, 6)):
                    continue
                x1 = start_x + col * tile_size
                y1 = start_y + row * tile_size
                x2 = x1 + tile_size
                y2 = y1 + tile_size
                color = "#8f8f8f" if (row + col) % 2 == 0 else "#838383"
                self.create_level3_scene_rect((x1, y1, x2, y2),
                    fill=color, outline="", width=1,
                    tags={"floor_detail", "level5_arena_surface", "level5_arena_brick"})
        self.level5_spawn_point=(0.0,550.0-LEVEL5_ENTRANCE_SHORTEN)
        self.player_x,self.player_y=self.level5_spawn_point
        self.player_center_x=self.main_size*.5
        self.player_center_y=self.main_size*.5
        # Respawn can reuse the Level 5 scene after a 2500-unit arena zoom.
        # Resetting world_to_pixel and the viewport alone does not resize the
        # existing player ovals, gun geometry, or dash indicator, so they
        # would still look zoomed out even though the floor is back to scale.
        self.sync_level3_player_camera(1.0)
        self.rebuild_world_visuals()
        # Keep only the mesh COLLIDER; its floor Canvas item is transparent.
        # The hole is visible between crossbars and through both entrances.
        self.canvas.itemconfigure(self.map_rect_items[self.level5_mesh_floor_index],
                                  fill="",outline="")
        self.canvas.itemconfigure(self.map_rect_items[self.level5_exit_mesh_floor_index],
                                  fill="",outline="")
        self.update_level5_arena_depth()
        self.update_map_visuals()
        self.create_level5_boss()
        for name in ("level5_cutscene_bg","level5_cutscene_moon","level5_cutscene_moon_hollow","level5_complete_text","level5_unlock_hint_text",
                     "level5_cutscene_heli_body","level5_cutscene_heli_cockpit",
                     "level5_cutscene_heli_tail","level5_cutscene_heli_tail_fin",
                     "level5_cutscene_heli_rotor","level5_cutscene_heli_skid_left",
                     "level5_cutscene_heli_skid_right","level5_cutscene_heli_strut_l1",
                     "level5_cutscene_heli_strut_l2","level5_cutscene_heli_strut_r1",
                     "level5_cutscene_heli_strut_r2"):
            self.canvas.delete(getattr(self, name, None))
        for group_name in ("level5_cutscene_sky_bands","level5_cutscene_back_buildings","level5_cutscene_mid_buildings","level5_cutscene_front_buildings",
                           "level5_cutscene_windows"):
            for item in getattr(self, group_name, []):
                if isinstance(item, (list, tuple)):
                    for sub in item:
                        self.canvas.delete(sub)
                else:
                    self.canvas.delete(item)
        self.level5_cutscene_bg=self.canvas.create_rectangle(-1000,-1000,-900,-900,
            fill="#000000",outline="",state="hidden")
        self.level5_cutscene_moon=self.canvas.create_oval(-1000,-1000,-900,-900,
            fill="#f0df00", outline="", state="hidden")
        self.level5_cutscene_moon_hollow=self.canvas.create_oval(-1000,-1000,-900,-900,
            fill="#070707", outline="", state="hidden")
        self.level5_cutscene_sky_bands=[
            self.canvas.create_rectangle(-1000,-1000,-900,-900,fill="#000000",outline="",state="hidden")
            for _ in range(32)]
        self.level5_cutscene_back_buildings=[
            self.canvas.create_rectangle(-1000,-1000,-900,-900,fill="#151515",outline="",state="hidden")
            for _ in range(12)]
        self.level5_cutscene_mid_buildings=[
            self.canvas.create_rectangle(-1000,-1000,-900,-900,fill="#242424",outline="",state="hidden")
            for _ in range(7)]
        self.level5_cutscene_front_buildings=[
            self.canvas.create_rectangle(-1000,-1000,-900,-900,fill="#333333",outline="",state="hidden")
            for _ in range(4)]
        self.level5_cutscene_windows=[
            self.canvas.create_rectangle(-1000,-1000,-900,-900,fill="#070707",outline="",state="hidden")
            for _ in range(32)]
        heli_fill="#6b6b6b"
        self.level5_cutscene_heli_body=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=heli_fill,outline="",state="hidden")
        self.level5_cutscene_heli_cockpit=self.canvas.create_oval(-1000,-1000,-900,-900,fill="#7d7d7d",outline="",state="hidden")
        self.level5_cutscene_heli_tail=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=heli_fill,outline="",state="hidden")
        self.level5_cutscene_heli_tail_fin=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=heli_fill,outline="",state="hidden")
        self.level5_cutscene_heli_rotor=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=heli_fill,outline="",state="hidden")
        self.level5_cutscene_heli_skid_left=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=heli_fill,outline="",state="hidden")
        self.level5_cutscene_heli_skid_right=self.canvas.create_line(-1000,-1000,-900,-900,fill="#8e8e8e",width=max(2,int(3*self.ui_scale)),state="hidden")
        self.level5_cutscene_heli_strut_l1=self.canvas.create_line(-1000,-1000,-900,-900,fill="#8e8e8e",width=max(2,int(2*self.ui_scale)),state="hidden")
        self.level5_cutscene_heli_strut_l2=self.canvas.create_line(-1000,-1000,-900,-900,fill="#8e8e8e",width=max(2,int(2*self.ui_scale)),state="hidden")
        self.level5_cutscene_heli_strut_r1=self.canvas.create_line(-1000,-1000,-900,-900,fill="#8e8e8e",width=max(2,int(2*self.ui_scale)),state="hidden")
        self.level5_cutscene_heli_strut_r2=self.canvas.create_line(-1000,-1000,-900,-900,fill="#8e8e8e",width=max(2,int(2*self.ui_scale)),state="hidden")
        self.level5_cutscene_heli_items=[
            self.level5_cutscene_heli_body,self.level5_cutscene_heli_cockpit,
            self.level5_cutscene_heli_tail,self.level5_cutscene_heli_tail_fin,
            self.level5_cutscene_heli_rotor,self.level5_cutscene_heli_skid_left,
            self.level5_cutscene_heli_skid_right,self.level5_cutscene_heli_strut_l1,
            self.level5_cutscene_heli_strut_l2,self.level5_cutscene_heli_strut_r1,
            self.level5_cutscene_heli_strut_r2]
        self.level5_cutscene_city_items=[]
        self.level5_cutscene_building_items=[]
        self.level5_complete_text=self.canvas.create_text(-1000,-1000,
            text=self.tr("game_complete"),fill="#ffffff",anchor="center",justify="center",
            font=("Arial",max(20,int(37*self.ui_scale)),"bold"),state="hidden")
        self.level5_unlock_hint_text=self.canvas.create_text(-1000,-1000,
            text=self.tr("level_select_unlocked_hint"),fill="#ffffff",
            anchor="center",justify="center",
            font=("Arial",max(13,int(20*self.ui_scale))),state="hidden")
        self.update_enemy_bar()
        self.canvas.itemconfigure(self.direction_indicator,state="hidden")

    def build_level4_ending_area(self):
        """3,000-unit straight exit road, with no ending room.

        South 2,000 units: Level 1 roadway and roadside buildings.
        North 1,000 units: Level 2 side walls and paired, OUTWARD wings.
        The orange finish marker is halfway up the northern walled segment.
        The shared blue start and its stripe are 500 units farther south.
        """
        if getattr(self, "level4_ending_region", None) is not None:
            return
        cx, _ = self.level4_last_center
        hall_half = 165.0
        # The previous loop's BLUE exit is also the entrance checkpoint.
        # Leave enough retained floor SOUTH of it to support the existing
        # stripe barrier after the previous loop's assets are unloaded.
        entry_y = rect_center(self.level4_current_loop_gate["blue_rect"])[1]
        # The shared entry moved back 500, and the southern end moves back
        # 1000 relative to the OLD version: (entry + 750 + 1000 - 500).
        # Consequently the northern wall junction and finish marker remain
        # at their previous world-space positions.
        southern_end = entry_y + 750.0 + (1000.0 - LEVEL4_END_START_BACK_SHIFT)
        halfway = southern_end - LEVEL4_END_CITY_LENGTH
        northern_end = halfway - LEVEL4_END_WALLED_LENGTH
        city_path = self.level4_level1_path(
            cx, southern_end, halfway, width=hall_half * 2.0)
        walled_path = self.level4_level1_path(
            cx, halfway, northern_end, width=hall_half * 2.0)
        self.level4_ending_city_path = city_path
        self.level4_ending_walled_path = walled_path
        # No 800x800 room or extra walkable floor exists in this layout.
        self.level4_ending_room = None
        self.floor_rects.extend((city_path, walled_path))
        self.floor_owners.extend(("level4_ending_city", "level4_ending_walled"))
        # Keep the southern stretch as Level 1's cracked roadway, but give
        # the entire northern/walled stretch the same Level 2 floor as Level 5.
        self.create_level3_scene_rect(city_path, fill=MAP_FLOOR_COLOR,
            outline="", width=1,
            tags={"floor_detail", "level4_ending_floor", "level4_ending_city_floor"})
        self.create_level2_style_floor(walled_path,
            tags={"level4_ending_floor", "level4_ending_walled_floor"})
        self.decorate_level4_level1_path(city_path)
        # A single dark transverse seam marks the precise change from the
        # Level 1 road to the deeper Level 2 patterned floor.
        self.create_level3_scene_rect(
            (city_path[0], halfway - 4.0, city_path[2], halfway + 4.0),
            fill="#292929", outline="", width=1,
            tags={"floor_detail", "level4_ending_floor_seam"})
        # Keep the buildings clear of the transverse Level 2 wall returns.
        city_building_area = (city_path[0], city_path[1] + 135.0,
                              city_path[2], city_path[3])
        for building in self.add_level4_level1_pathside_buildings(city_building_area):
            self.level2_custom_blockers.append(building)

        # Match the reference's T junction exactly: each vertical band
        # STOPS at its own horizontal return. The generic Level 2 boundary
        # extended every vertical band SOUTH by up to 84 units, leaving the
        # staircase-shaped wall pieces visible below the cross-walls.
        # Draw the west/east vertical strips and the outward cross-walls as
        # connected pairs entirely on the NORTH side of this junction.
        wing_span = 820.0
        wall_left, _, wall_right, _ = walled_path
        for i, color in enumerate(LEVEL2_WALL_BAND_COLORS):
            near = i * 12.0
            far = (i + 1) * 12.0
            # Outer/darker layers end farther NORTH, producing the same
            # nested right-angle corner seen in the sample image.
            vertical_bottom = halfway - near
            sides = (
                (wall_left-far, northern_end, wall_left-near, vertical_bottom),
                (wall_right+near, northern_end, wall_right+far, vertical_bottom),
            )
            wings = (
                (wall_left-wing_span, halfway-far,
                 wall_left-near, halfway-near),
                (wall_right+near, halfway-far,
                 wall_right+wing_span, halfway-near),
            )
            for side in sides:
                self.create_level3_scene_rect(
                    side, fill=color, outline="", width=1,
                    tags={"floor_detail", "level2_style_wall", "level4_ending_wall",
                          "level4_ending_wall_side"})
            for wing in wings:
                self.create_level3_scene_rect(
                    wing, fill=color, outline="", width=1,
                    tags={"floor_detail", "level2_style_wall", "level4_ending_wall",
                          "level4_ending_wall_wing"})

        # Orange trigger centred inside the northern half, not at its end.
        center_y = halfway - LEVEL4_END_WALLED_LENGTH * 0.5
        # Widen only the orange region across the road: 210 -> 290 units,
        # leaving a 20-unit margin against each side of the 330-unit floor.
        # Keep its original 210-unit length and its center at 75% of the road.
        self.level4_ending_region = (cx - 145.0, center_y - 105.0,
                                     cx + 145.0, center_y + 105.0)
        self.create_level3_scene_rect(
            self.level4_ending_region, fill="", outline="", width=0,
            tags={"level4_ending_exit"})
        self.rebuild_world_visuals()
        self.update_map_visuals()

    def unlock_level4_loop_gate(self, gate):
        """Unlock the last arena's rubble only after clearing and entering blue."""
        if gate.get("open"):
            return
        # A debug-clear can skip directly to this gate before the player
        # crosses the preceding start marker. Finish that transition first,
        # without pulling the player away from the cleared blue exit.
        if getattr(self, "level4_pending_transition", None) is not None:
            position=(self.player_x,self.player_y)
            self.complete_level4_area_transition(force=True)
            self.player_x,self.player_y=position
        gate["open"]=True
        self.award_clean_loop_difficulty()
        blocked=gate["blocker_rect"]
        self.level2_custom_blockers=[r for r in self.level2_custom_blockers if r!=blocked]
        self.level4_bullet_blockers=[r for r in self.level4_bullet_blockers if r!=blocked]
        # Animate six individual Level-1 slabs scattering and shrinking rather
        # than making the rubble vanish instantly. These are world-space shapes.
        pieces=[]
        for entry in self.level3_scene_items:
            if gate["tags"] in entry.get("tags",set()):
                entry["tags"].discard(gate["tags"])
                entry["tags"].add("level4_gate_debris")
                vx=random.uniform(-380.0,380.0)
                vy=random.uniform(-420.0,30.0)
                pieces.append({"entry":entry,"original":list(entry["points"]),
                               "vx":vx,"vy":vy,"angle":random.uniform(-2.0,2.0)})
        self.level4_gate_effects.append({"time":0.0,"pieces":pieces})
        bx,by=rect_center(blocked)
        self.spawn_level2_particles(bx,by,["#ff6a00","#ff9e13","#ff3d00"],
                                    count=25,speed=440.0,size_scale=1.15)
        # Entering a new loop does not itself change difficulty.
        # End-of-loop entry is instantaneous: the BLUE exit is also the
        # following loop's BLUE start. Do not wait for a second distant marker
        # to spawn enemies, advance the checkpoint or place the rear stripe.
        shared_end_region=tuple(gate["blue_rect"])
        # The exploding slabs need to outlive the old loop's floor cleanup.
        # Transfer ownership of these six scene entries to the new area.
        burst=self.level4_gate_effects.pop()
        debris_entries=[piece["entry"] for piece in burst["pieces"]]
        previous_assets=self.level4_active_assets
        if previous_assets is not None:
            debris_ids={id(entry) for entry in debris_entries}
            previous_assets["scenes"]=[entry for entry in previous_assets["scenes"]
                                       if id(entry) not in debris_ids]
        # Normal progression: gate 1 -> Loop 2, gate 2 -> Loop 3,
        # gate 3 -> Loop 4, gate 4 -> Ending (milestone 5).
        self.announce_loop_progress(gate["loop"] + 1 if self.endless_mode else min(5, gate["loop"] + 1))
        if gate["loop"] >= LEVEL4_TOTAL_LOOPS and not self.endless_mode:
            previous=self.level4_active_assets
            old=(len(self.floor_rects),len(self.building_rects),
                 len(self.level3_scene_items),len(self.level2_custom_blockers),
                 len(self.level4_bullet_blockers))
            self.build_level4_ending_area()
            region=self.spawn_level4_entrance_marker(
                ending=True,shared_end_region=shared_end_region)
            self.level4_active_assets=self.snapshot_level4_assets(*old,stage_ids=set())
            self.level4_pending_transition={"previous":previous,"region":region,
                "stripe":self.level4_loop_start_stripe,"loop":gate["loop"]+1}
            self.active_enemy_stage_ids.clear()
        else:
            self.level4_loop_round=gate["loop"]+1
            self.level4_active_index=0
            self.generate_next_level4_loop(shared_end_region=shared_end_region)
        self.level4_active_assets["scenes"].extend(debris_entries)
        # The player is already standing in the shared exit/start region.
        # Commit the checkpoint, clear old geometry, and add the back barrier
        # immediately, before the next frame or any possible player movement.
        self.complete_level4_area_transition()
        # Unloading the old area clears obsolete effects; restore this one
        # ongoing rubble explosion so it can scatter and fade normally.
        self.level4_gate_effects.append(burst)

    def update_level4_gate_effects(self):
        """Shrinking outward slabs use the same world-to-screen code as floors."""
        dt=max(0.0,min(0.05,self.frame_dt))
        for burst in list(getattr(self,"level4_gate_effects",[])):
            burst["time"]+=dt
            t=burst["time"]
            if t>=1.05:
                for piece in burst["pieces"]:
                    self.canvas.delete(piece["entry"]["item"])
                    if piece["entry"] in self.level3_scene_items:
                        self.level3_scene_items.remove(piece["entry"])
                self.level4_gate_effects.remove(burst)
                continue
            shrink=max(.02,1.0-t/1.05)
            for piece in burst["pieces"]:
                points=piece["original"]
                cx=sum(p[0] for p in points)/len(points)
                cy=sum(p[1] for p in points)/len(points)
                ca,sa=math.cos(piece["angle"]*t),math.sin(piece["angle"]*t)
                transformed=[]
                for x,y in points:
                    rx,ry=(x-cx)*shrink,(y-cy)*shrink
                    transformed.append((cx+rx*ca-ry*sa+piece["vx"]*t,
                                        cy+rx*sa+ry*ca+piece["vy"]*t))
                piece["entry"]["points"]=transformed
                self.canvas.itemconfigure(piece["entry"]["item"],
                    fill="#353535" if t<.45 else "#151515")

    def prepare_level4_from_menu(self, reuse_prepared=False):
        """Level 4 starting room: a long path leads into a 1000x1000 room.

        The room contains buildings at the left and right side, and the small
        top path is blocked by Level-1-style rubble.
        """
        if not reuse_prepared:
            self.prepare_level3_from_menu()
        for enemy in self.enemies:
            for key in ("cb_icon", "invul_icon", "sentry_cannon_item"):
                if enemy.get(key) is not None:
                    self.canvas.delete(enemy[key])
        for shapes in self.enemy_shapes:
            for item in shapes:
                self.canvas.delete(item)
        self.enemies = []; self.enemy_shapes = []
        self.clear_level3_custom_items()
        for group in (self.map_rect_items, self.dark_pathway_effect_items,
                      self.floor_decoration_items):
            for item in group:
                self.canvas.delete(item)
        for group in self.building_items:
            for item in group:
                self.canvas.delete(item)
        self.building_items = []

        self.selected_level = 4
        self.current_level = 4
        self.level3_road_active = False
        self.level3_road_stage = -1
        self.level3_road_sections = []
        self.level3_exit_animation = None
        self.level3_ending_exit_rect = None
        self.level3_road_finish = False
        self.level3_pan = None
        self.level2_corpse_hazards = []
        self.active_enemy_stage_ids.clear()
        self.stage_definitions = []
        self.building_rects = []
        self.floor_decorations = []
        self.checkpoints = []
        self.ending_area = None
        self.level_completed = False
        self.reset_level3_viewport()
        self.world_to_pixel = self.ui_scale
        self.floor_rects = []; self.floor_owners = []
        self.level2_custom_blockers = []
        self.level4_decoration_seed = random.getrandbits(64)

        room_size = 1000.0
        room_left, room_top = -500.0, -220.0
        room_right, room_bottom = room_left + room_size, room_top + room_size
        hall_half = 165.0  # Level 1's standard 330-unit pathway
        # Extend the starting area's southern approach by 500 world units.
        # Its rear T-road and rubble neck are anchored to bottom_path[3],
        # so they also move back without leaving a gap in the floor.
        start_rear_extension = 500.0
        bottom_path = self.level4_level1_path(
            0.0,room_bottom+1080.0+start_rear_extension,
            room_bottom-24.0,width=hall_half*2.0)
        top_path = self.level4_level1_path(
            0.0,room_top+24.0,room_top-1050.0,width=hall_half*2.0)
        room_rect = (room_left, room_top, room_right, room_bottom)
        self.floor_rects = [bottom_path, room_rect, top_path]
        self.floor_owners = ["level4_start"] * len(self.floor_rects)
        # Match the widened Level 3 orange exit in the replica entrance:
        # both markers fill about 91% of their 330-unit passage.
        marker_half_width = 114.0 * (330.0 / 250.0)
        # Move the blue starting region back the same 500 units as the path.
        self.level4_start_region = (-marker_half_width,
                                    room_bottom+105.0+start_rear_extension,
                                    marker_half_width,
                                    room_bottom+315.0+start_rear_extension)
        self.create_level3_scene_rect(self.level4_start_region,
            fill="",outline="",width=0,tags={"level4_start_region"})
        # Initially ONLY the starting room is generated. The four additional
        # arenas, their buildings, floors and enemies are created on defeat.
        self.level4_arenas = []
        self.level4_all_arenas = []
        self.level4_last_center = (0.0, room_top + 500.0)
        self.level4_active_index = 0
        self.level4_ending_region = None
        self.level4_ending_reached = False
        self.level4_last_sentry_attacker = None
        self.level4_loop_gates = []
        self.level4_current_loop_gate = None
        self.level4_gate_effects = []
        self.level4_loops_unlocked = False
        self.level4_repopulating = False
        self.level4_active_assets = None
        self.level4_pending_transition = None
        self.level4_checkpoint_point = None
        self.level4_checkpoint_loop = 0
        self.level4_loop_start_region = None
        self.level4_loop_start_stripe = None
        self.building_rects = [
            (room_left-425.0, room_top+35.0, room_left-80.0, room_top+405.0),
            (room_left-465.0, room_top+465.0, room_left-75.0, room_bottom-95.0),
            (room_right+80.0, room_top+55.0, room_right+435.0, room_top+420.0),
            (room_right+75.0, room_top+485.0, room_right+455.0, room_bottom-85.0),
        ]

        for rect in self.floor_rects:
            self.create_level3_scene_rect(rect, fill=MAP_FLOOR_COLOR,
                outline="", width=1, tags={"floor_detail"})
        for path in (bottom_path,top_path):
            self.decorate_level4_level1_path(path)
        self.decorate_level4_level1_path(room_rect, count_override=14)

        # The rear T-road builder already creates a rubble barricade at the
        # corridor neck. Do not add a second rear barricade here: the old
        # +350..+460 blockade overlapped the player spawn at +365, trapping
        # the player inside a solid collision region on Level 4 entry.
        # The northern gate stays closed until the starting sentry is killed.
        front_block = (-hall_half - 12.0, room_top - 280.0,
                       hall_half + 12.0, room_top - 180.0)
        self.level4_front_blocker_rect = front_block
        self.level4_bullet_blockers = [front_block]
        self.level2_custom_blockers = list(self.building_rects) + [front_block]
        self.add_level1_rubble_barrier(front_block, horizontal=False,
                                      tags={"level4_front_blocker"})
        # The rear rubble neck/barrier follows this shifted anchor by 500.
        self.add_level4_rear_t_road(0.0, bottom_path[3])
        # Reserve the uppermost part of the starter's north corridor for the
        # first generated arena; its walls would otherwise overlap buildings.
        starter_north_exposed = (top_path[0], room_top-600.0,
                                 top_path[2], top_path[3])
        for path in (bottom_path,starter_north_exposed):
            self.level2_custom_blockers.extend(
                self.add_level4_level1_pathside_buildings(path))
        start_sentry_wall = (-100.0, room_top + 400.0,
                              100.0, room_top + 600.0)
        self.level2_custom_blockers.append(start_sentry_wall)
        # Keep the starter plinth drawn OVER future loop-1 corridor floors.
        # Its original scene and collision ownership remain with the starter
        # until the player reaches loop 1's blue starting marker, at which
        # point complete_level4_area_transition() unloads the whole starter.
        self.create_level3_scene_rect(start_sentry_wall, fill="#000000",
            outline="", width=1,
            tags={"floor_detail", "level4_start_sentry_enclosure"})

        self.canvas.itemconfigure(self.direction_indicator, state="hidden")
        # Keep the player just behind the moved blue marker, preserving the
        # original distance to it and the collision-free starter approach.
        self.level4_spawn_point = (0.0, room_bottom + 365.0 + start_rear_extension)
        self.player_x, self.player_y = self.level4_spawn_point
        self.level4_sentry_kill_progress = 0
        self.level4_loop_round = 1
        self.player_center_x = self.main_size / 2.0
        self.player_center_y = self.main_size / 2.0
        self.map_rect_items = [self.canvas.create_rectangle(-999, -999, -998, -998,
             fill=MAP_FLOOR_COLOR, outline="") for _ in self.floor_rects]
        self.dark_pathway_effect_items = [self.canvas.create_rectangle(-999, -999, -998, -998,
             fill=POST_CHECKPOINT_FLOOR_COLOR, outline="", state="hidden") for _ in self.floor_rects]
        self.floor_decoration_items = []
        self.rebuild_world_visuals()
        self.update_map_visuals()
        self.active_enemy_stage_ids.clear()
        # Place the untyped template enemy on the NORTH side of the Sentry,
        # behind the cannon from the approaching player's perspective. Keep
        # it inside the 1000x1000 starter room and clear of the central plinth.
        # A None color_key lets either bullet color damage this enemy.
        self.spawn_sentry_enemy(0.0, room_top + 500.0, 400)
        self.spawn_level3_tutorial_enemy(0.0, room_top + 85.0, None, 400)
        self.active_enemy_stage_ids.add(400)
        self.level4_active_assets = self.snapshot_level4_assets(stage_ids={400})
        self.level4_checkpoint_point = self.level4_spawn_point
        self.update_enemy_bar()

    def unlock_level4_loops(self):
        """Unlock the starter gate and generate only the first four arenas."""
        if self.level4_loops_unlocked:
            return
        self.level4_loops_unlocked = True
        gate = self.level4_front_blocker_rect
        self.level2_custom_blockers = [r for r in self.level2_custom_blockers if r != gate]
        self.level4_bullet_blockers = [r for r in self.level4_bullet_blockers if r != gate]
        for entry in self.level3_scene_items:
            if "level4_front_blocker" in entry.get("tags", set()):
                self.canvas.itemconfigure(entry["item"], state="hidden")
                entry["tags"].add("level4_unlocked_blocker")
        self.level4_loop_round = 1
        self.level4_active_index = 0
        # Progress shows the area the player is ENTERING, rather than the
        # gate/loop that they have just left.
        self.announce_loop_progress(1)
        self.generate_next_level4_loop()

    def update_level4_loop(self):
        """One starter, four four-arena combat loops, then a fifth ending.

        Each combat loop requires clearing all of its enemies AND stepping
        inside the blue region at the end of its northern path. The barrier
        remains solid until both conditions are met; only then is the next
        batch of arenas generated. The starter gate is a separate exception:
        it opens as soon as its single sentry dies.
        """
        if (self.current_level!=4 or self.in_menu or
                self.death_phase is not None or self.level_completed):
            return
        self.update_level4_gate_effects()
        self.complete_level4_area_transition()
        if not getattr(self,"level4_loops_unlocked",False):
            starter=next((e for e in self.enemies
                          if e.get("stage")==400 and e.get("kind")=="sentry"),None)
            if starter is not None and not starter.get("alive",True):
                self.unlock_level4_loops()
            return
        if getattr(self,"level4_ending_region",None) is not None:
            if self.player_inside_rect(self.level4_ending_region):
                self.level4_ending_reached = True
                self.reset_loop_progress()
                self.begin_level_exit(5)
            return
        if not self.level4_arenas or getattr(self,"level4_repopulating",False):
            return
        arena=self.level4_arenas[self.level4_active_index]
        living=any(e.get("alive",True) and e.get("stage")==arena["stage_id"]
                   for e in self.enemies)
        if living:
            return
        if self.level4_active_index+1 < LEVEL4_ARENAS_PER_LOOP:
            self.level4_active_index+=1
            # All sentries and normal enemies were spawned with the loop.
            # Advance the HUD/arrow to the next arena without duplicating it.
            self.active_enemy_stage_ids = {
                self.level4_arenas[self.level4_active_index]['stage_id']}
            return
        # Last arena: all four encounters were cleared in sequence, but the
        # next loop / final area cannot spawn until the player enters the blue.
        gate=self.level4_current_loop_gate
        if gate is not None and not gate.get("open",False):
            if self.player_inside_rect(gate["blue_rect"]):
                self.unlock_level4_loop_gate(gate)

    def prepare_level2_ending_test(self):
        """Legacy developer shortcut to the Level 2 finale (unused by Level Select)."""
        self.reset_loop_progress()
        self.prepare_level3_from_menu()  # Remove previous map graphics safely.
        self.clear_level3_custom_items()
        self.canvas.delete(getattr(self, "level3_border", ""))
        self.level2_loop_index = 5
        self.level2_is_ending_layout = False
        self.tutorial_active = False
        self.tutorial_unloaded = True
        self.tutorial_enemy_defeated = True
        self.generate_level2_map()  # Loop index 4 selects the ending layout.
        self.current_level = 2
        self.selected_level = 2
        for name in ("map_rect_items", "dark_pathway_effect_items",
                     "floor_decoration_items"):
            for item in getattr(self, name, []):
                self.canvas.delete(item)
        self.create_level2_map_canvas_items()
        self.enemies.clear()
        self.enemy_shapes.clear()
        self.active_enemy_stage_ids.clear()
        self.direction_timer = 0.0
        self.update_map_visuals()
        self.update_enemy_bar()

    def load_next_level_after_exit(self, next_level):
        """Switch levels under black, avoiding temporary level construction."""
        # The manual M-key invincibility cheat is limited to its current level.
        self.player_invincible = False
        self.refresh_cheat_panel()
        self.reset_loop_progress()
        self.difficulty_awarded_stages.clear()
        # Old tutorial/checkpoint visuals must not leak into Level 2.
        for item, *_ in getattr(self, "tutorial_world_items", []):
            self.canvas.delete(item)
        for item, _ in getattr(self, "ending_items", []):
            self.canvas.delete(item)
        for cp in getattr(self, "checkpoints", []):
            visual = cp.get("visuals") or {}
            for value in visual.values():
                if isinstance(value, int):
                    self.canvas.delete(value)
                elif isinstance(value, (tuple, list)):
                    for elem in value:
                        if isinstance(elem, int):
                            self.canvas.delete(elem)
                        elif isinstance(elem, dict) and isinstance(elem.get("item"), int):
                            self.canvas.delete(elem["item"])
        self.tutorial_world_items = []
        self.tutorial_road_items = []
        self.tutorial_car_items = []
        self.ending_items = []
        # Only Level 3 needs its tutorial generated. For Levels 2/4/5, tear
        # down the old scene without constructing and then deleting a full
        # intermediate Level 3 map (including two spawned tutorial enemies).
        # Keep the persistent player, weapon, HUD and full-run state intact.
        self.prepare_level3_from_menu(cleanup_only=(next_level != 3))
        self.canvas.delete(getattr(self, "level3_border", ""))
        if next_level == 2:
            # The cleanup-only path already removed all old enemy objects.
            self.active_enemy_stage_ids.clear()
            self.level2_loop_index = 0
            self.level2_is_ending_layout = False
            self.level2_elevator_phase = None
            self.level2_elevator_elapsed = 0.0
            self.level2_door_closure = 0.0
            self.level2_elevator_cooldown = 0.0
            self.level2_hidden_items = []
            self.generate_level2_map()
            self.level2_respawn_point = (self.player_x, self.player_y)
            self.current_level = 2
            self.selected_level = 2
            for name in ("map_rect_items", "dark_pathway_effect_items",
                         "floor_decoration_items"):
                for item in getattr(self, name, []):
                    self.canvas.delete(item)
            self.create_level2_map_canvas_items()
        elif next_level == 4:
            self.prepare_level4_from_menu(reuse_prepared=True)
        elif next_level == 5:
            self.prepare_level5_from_menu(reuse_prepared=True)
        else:
            self.current_level = 3
            self.selected_level = 3
        self.level_completed = False
        self.death_phase = None
        self.player_health = self.player_max_health
        self.player_damage_immunity = 0.0
        self.player_hit_flash_remaining = 0.0
        self.player_time_since_hit = 0.0
        self.player_post_regen_penalty_timer = 0.0
        self.full_health_streak = 0.0
        self.full_health_kill_units = 0
        self.loop_took_damage = False  # A freshly loaded level begins a new loop.
        self.ammo_current = self.ammo_max
        self.reloading = False
        self.reload_remaining = 0.0
        self.mouse_held = False
        self.right_mouse_held = False
        self.weapon_swap_remaining = 0.0
        self.weapon_swap_cooldown_remaining = 0.0
        self.current_bullet_color = "red"
        self.keys_down.clear()
        self.dash_remaining = 0.0
        self.direction_timer = 0.0
        self.update_health_hud()
        self.update_ammo_display()
        self.update_enemy_bar()
        self.update_map_visuals()
        self.update_direction_indicator()
        # Record the newly reached level only after its content is fully loaded.
        self.log_playthrough_event(f"PLAYERLEVEL_{self.current_level}")

    def begin_level_exit(self, next_level):
        if self.level_exit_phase is not None or self.in_menu:
            return
        self.level_exit_phase = "fade_out"
        self.level_exit_elapsed = 0.0
        self.level_exit_next = next_level if self.full_playthrough else None
        self.level_completed = True  # Freeze movement/attacks during transition.
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        self.set_fade_alpha(0.0)

    def update_level_exit(self):
        if self.level_exit_phase is None:
            return
        self.level_exit_elapsed += self.frame_dt
        if self.level_exit_phase == "fade_out":
            self.set_fade_alpha(min(1.0, self.level_exit_elapsed / 0.85))
            if self.level_exit_elapsed >= 0.85:
                self.set_fade_alpha(1.0)
                if self.level_exit_next is None:
                    self.begin_return_to_main_menu(already_black=True)
                    return
                self.load_next_level_after_exit(self.level_exit_next)
                self.level_exit_phase = "fade_in"
                self.level_exit_elapsed = 0.0
        elif self.level_exit_phase == "fade_in":
            self.set_fade_alpha(max(0.0, 1.0 - self.level_exit_elapsed / 0.85))
            if self.level_exit_elapsed >= 0.85:
                self.level_exit_phase = None
                self.level_exit_next = None
                self.level_exit_elapsed = 0.0
                self.set_fade_alpha(0.0)

    @staticmethod
    def format_game_time(seconds):
        """Format a monotonic playthrough duration as M:SS.CC."""
        total_centiseconds = max(0, int(float(seconds) * 100 + 0.5))
        minutes, rest = divmod(total_centiseconds, 6000)
        seconds_part, hundredths = divmod(rest, 100)
        return f"{minutes}:{seconds_part:02d}.{hundredths:02d}"

    @staticmethod
    def desktop_log_directory():
        """Find the actual Windows desktop, including OneDrive redirection."""
        if os.name == "nt":
            try:
                import ctypes
                buffer = ctypes.create_unicode_buffer(32768)
                # CSIDL_DESKTOPDIRECTORY resolves the user's Desktop location.
                result = ctypes.windll.shell32.SHGetFolderPathW(
                    None, 0x0010, None, 0, buffer)
                if result == 0 and buffer.value:
                    return Path(buffer.value) / "player_log"
            except (OSError, AttributeError, ValueError):
                pass
        home = Path.home()
        candidates = [home / "Desktop"]
        for key in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
            if os.environ.get(key):
                candidates.append(Path(os.environ[key]) / "Desktop")
        candidates.extend((home / "OneDrive" / "Desktop",))
        for desktop in candidates:
            if desktop.is_dir():
                return desktop / "player_log"
        return candidates[0] / "player_log"

    @classmethod
    def load_level_select_unlock(cls):
        """Remember previous completions, including older COMPLETEGAME logs."""
        directory = cls.desktop_log_directory()
        marker = directory / "level_select_unlocked.flag"
        try:
            if marker.is_file():
                return True
            if directory.is_dir():
                # Older game versions wrote COMPLETEGAME before this unlock
                # flag existed. Reuse that campaign completion history.
                for log_path in directory.glob("game_*.txt"):
                    try:
                        with log_path.open("rb") as log:
                            log.seek(0, 2)
                            log.seek(max(0, log.tell() - 65536))
                            lines = log.read().splitlines()
                        if b"COMPLETEGAME" in lines:
                            return True
                    except OSError:
                        continue
        except OSError:
            pass
        return False

    def unlock_level_select(self):
        """Persist the permanent unlock once the campaign ending finishes."""
        if self.level_select_unlocked:
            return
        self.level_select_unlocked = True
        try:
            directory = self.desktop_log_directory()
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "level_select_unlocked.flag").write_text(
                "Campaign completed: Level Select unlocked.\n", encoding="utf-8")
        except OSError as exc:
            print(f"Could not save Level Select unlock: {exc}", file=sys.stderr)

    def begin_full_playthrough(self):
        """Start the clock at gameplay entry and create a unique session log."""
        self.run_start_time = time.perf_counter()
        self.run_final_seconds = None
        self.run_log_path = None
        if not self.full_playthrough:
            return
        try:
            directory = self.desktop_log_directory()
            directory.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            for suffix in range(1000):
                extra = "" if suffix == 0 else f"_{suffix:03d}"
                path = directory / f"game_{stamp}{extra}.txt"
                try:
                    with path.open("x", encoding="utf-8") as log:
                        log.write("NEWGAMESTART\n")
                        log.write("PLAYERLEVEL_1\n")
                        log.write("1 0:00.00 P0\n")
                    self.run_log_path = path
                    break
                except FileExistsError:
                    continue
        except OSError as exc:
            # Logging must never interrupt the game if Desktop is unavailable.
            print(f"Could not create player log: {exc}", file=sys.stderr)

    def log_playthrough_event(self, event):
        """Append a campaign event to the same file as difficulty changes."""
        if not self.full_playthrough or self.run_log_path is None:
            return
        try:
            with self.run_log_path.open("a", encoding="utf-8") as log:
                log.write(f"{event}\n")
        except OSError as exc:
            print(f"Could not update player log: {exc}", file=sys.stderr)
            self.run_log_path = None

    def log_difficulty_change(self):
        """Append an entry only on an actual difficulty change in a full run."""
        if not self.full_playthrough or self.run_log_path is None or self.run_start_time is None:
            return
        elapsed = max(0.0, time.perf_counter() - self.run_start_time)
        sign = "M" if self.difficulty < 0 else "P"
        entry = (f"{self.current_level} {self.format_game_time(elapsed)} "
                 f"{sign}{abs(self.difficulty)}\n")
        try:
            with self.run_log_path.open("a", encoding="utf-8") as log:
                log.write(entry)
        except OSError as exc:
            print(f"Could not update player log: {exc}", file=sys.stderr)
            self.run_log_path = None

    def begin_return_to_main_menu(self, already_black=False):
        """Leave gameplay with fade-to-black, hidden window resize, menu fade-in.

        Selected-level exits already fade to black; the pause menu must
        perform that first phase itself. All transitions continue through
        Tk's event loop, independently of the gameplay and menu loops.
        """
        if self.in_menu or self.return_menu_transition is not None:
            return
        if self.paused or self.pause_window is not None:
            self.close_pause_panel(resume_clock=False)
        # Leaving a level must not carry the M-key invincibility cheat over.
        self.player_invincible = False
        self.update_health_hud()
        self.refresh_cheat_panel()
        self.level_completed = True
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        self.pause_key_held = False
        self.return_menu_transition = {
            "phase": "resize" if already_black else "fade_out",
            "elapsed": 0.0,
            "last_time": time.perf_counter(),
            "start_width": self.window_width,
            "start_height": self.window_height,
        }
        self.set_fade_alpha(1.0 if already_black else 0.0)
        self.root.after(UPDATE_MS, self.update_return_to_main_menu)

    def update_return_to_main_menu(self):
        transition = self.return_menu_transition
        if transition is None or not self.running:
            return
        now = time.perf_counter()
        dt = min(0.05, max(0.0, now - transition["last_time"]))
        transition["last_time"] = now
        transition["elapsed"] += dt
        phase = transition["phase"]
        if phase == "fade_out":
            duration = 0.85
            t = min(1.0, transition["elapsed"] / duration)
            self.set_fade_alpha(t*t*(3.0 - 2.0*t))
            if t >= 1.0:
                self.set_fade_alpha(1.0)
                transition["phase"] = "resize"
                transition["elapsed"] = 0.0
        elif phase == "resize":
            duration = 0.75
            t = min(1.0, transition["elapsed"] / duration)
            ease = t*t*(3.0 - 2.0*t)
            width = transition["start_width"] + (self.menu_width - transition["start_width"])*ease
            height = transition["start_height"] + (self.main_size - transition["start_height"])*ease
            # The fade overlay resizes with the game window and stays opaque.
            self.set_main_window_size(width, height)
            self.set_fade_alpha(1.0)
            if t >= 1.0:
                # Switch from the game canvas to the menu only under black.
                self.return_to_main_menu(keep_fade=True)
                self.set_fade_alpha(1.0)
                transition["phase"] = "fade_in"
                transition["elapsed"] = 0.0
        elif phase == "fade_in":
            duration = 0.85
            t = min(1.0, transition["elapsed"] / duration)
            ease = t*t*(3.0 - 2.0*t)
            self.set_fade_alpha(1.0 - ease)
            if t >= 1.0:
                self.set_fade_alpha(0.0)
                self.return_menu_transition = None
                self.main_window.focus_force()
                return
        self.root.after(UPDATE_MS, self.update_return_to_main_menu)

    def return_to_main_menu(self, keep_fade=False):
        """Reset the game and reveal the menu; optionally keep blackout for fade-in."""
        if self.paused or self.pause_window is not None:
            self.close_pause_panel(resume_clock=False)
        # Write the leave marker before clearing the current session's log path.
        self.log_playthrough_event("PLAYERLEAVE")
        # Also reset when returning directly to the menu (without the fade).
        self.player_invincible = False
        self.player_damage_immunity = 0.0
        self.update_health_hud()
        self.refresh_cheat_panel()
        self.full_playthrough = False
        self.run_start_time = None
        self.run_final_seconds = None
        self.run_log_path = None
        self.pause_cooldown_until = 0.0
        self.pause_key_held = False
        self.level_exit_phase = None
        self.level_exit_next = None
        self.level5_finish_transition = None
        self.level_completed = False
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        self.hide_cheat_panel()
        self.in_menu = True
        self.game_started = False
        self.game_loop_started = False
        self.respawn_enemy_ignore_remaining = 0.0
        self.menu_transition_phase = None
        self.menu_transition_progress = 0.0
        # Force Level 1 to regenerate if it is selected again; Level 2 also
        # rebuilds explicitly via load_next_level_after_exit(2).
        self.current_level = 0
        self.selected_level = 0
        # The window may be back to menu dimensions while the combat canvas,
        # player sprite, gun and dash UI still have a Level 3/5 zoom scale.
        self.restore_standard_player_view()
        was_colorblind = self.colorblind_mode
        was_endless = self.endless_mode
        self.canvas.pack_forget()
        self.set_main_window_size(self.menu_width, self.main_size)
        self.menu_canvas.pack(fill="both", expand=True)
        self.create_menu_screen()
        self.colorblind_mode = was_colorblind
        self.endless_mode = was_endless
        self.update_menu_buttons(force=True)
        if not keep_fade:
            self.return_menu_transition = None
            self.set_fade_alpha(0.0)
        self.main_window.focus_force()
        self.root.after(UPDATE_MS, self.menu_loop)

    def start_new_game(self, full_playthrough=False):
        if (self.menu_transition_phase is not None or
                self.return_menu_transition is not None or not self.in_menu):
            return
        if self.paused or self.pause_window is not None:
            self.close_pause_panel(resume_clock=False)
        self.full_playthrough = bool(full_playthrough)
        # A new run always begins without the previous run's invincibility.
        self.player_invincible = False
        self.player_damage_immunity = 0.0
        self.update_health_hud()
        self.respawn_enemy_ignore_remaining = 0.0
        self.cheat_fps_sample_start = time.perf_counter()
        self.cheat_fps_frames = 0
        self.cheat_fps_display = 0.0
        self.cheat_fps_min_10s = 0.0
        self.cheat_fps_max_10s = 0.0
        self.cheat_fps_history = deque()  # (sample end timestamp, FPS) in last 10 s
        self.cheat_time_display = "00:00"
        self.return_menu_transition = None
        self.pause_cooldown_until = 0.0
        self.pause_key_held = False
        self.run_start_time = None
        self.run_final_seconds = None
        self.run_log_path = None
        self.difficulty = 0
        self.loop_took_damage = False
        self.quick_respawn_death_streak = 0
        self.seconds_since_respawn = None
        self.refresh_cheat_panel()
        self.level_completed = False
        self.level_exit_phase = None
        self.level_exit_next = None
        self.menu_transition_phase = "fade_out"
        self.menu_transition_progress = 0.0
        self.set_fade_alpha(0.0)

    def menu_loop(self):
        if not self.running:
            return
        if self.in_menu or self.menu_transition_phase is not None:
            if self.menu_flash_timer > 0.0:
                self.menu_flash_timer = max(0.0, self.menu_flash_timer - UPDATE_MS / 1000.0)
                if self.menu_flash_key:
                    previous = self.menu_hover_key
                    self.menu_hover_key = self.menu_flash_key
                    self.update_menu_buttons()
                    self.menu_hover_key = previous
            else:
                self.menu_flash_key = None
            self.update_menu_buttons()
            self.update_menu_transition()
            self.root.after(UPDATE_MS, self.menu_loop)

    def update_menu_transition(self):
        if self.menu_transition_phase is None:
            return
        phase = self.menu_transition_phase
        if phase == "fade_out":
            self.menu_transition_progress = min(1.0, self.menu_transition_progress + 0.11)
            self.set_fade_alpha(self.menu_transition_progress)
            if self.menu_transition_progress >= 1.0:
                self.menu_transition_phase = "resize"
                self.menu_transition_progress = 0.0
                self.menu_canvas.pack_forget()
                self.canvas.pack(fill="both", expand=True)
                self.main_window.focus_force()
        elif phase == "resize":
            self.menu_transition_progress = min(1.0, self.menu_transition_progress + 0.10)
            eased = 1.0 - (1.0 - self.menu_transition_progress) ** 2
            width = self.menu_width + (self.main_size - self.menu_width) * eased
            self.set_main_window_size(width, self.main_size)
            self.set_fade_alpha(1.0)
            if self.menu_transition_progress >= 1.0:
                self.menu_transition_phase = "fade_in"
                self.menu_transition_progress = 0.0
                self.in_menu = False
                self.game_started = True
                self.begin_full_playthrough()
                if not self.game_loop_started:
                    self.game_loop_started = True
                    self.last_frame_time = time.perf_counter()
                    self.root.after(UPDATE_MS, self.game_loop)
        elif phase == "fade_in":
            self.menu_transition_progress = min(1.0, self.menu_transition_progress + 0.11)
            self.set_fade_alpha(1.0 - self.menu_transition_progress)
            if self.menu_transition_progress >= 1.0:
                self.menu_transition_phase = None
                self.set_fade_alpha(0.0)
                self.main_window.focus_force()

    def generate_level2_map(self):
        """Create Level 2 with four connected stages per combat loop."""
        self.current_level = 2
        self.floor_rects.clear()
        self.floor_owners.clear()
        self.special_regions.clear()
        self.spawnable_regions.clear()
        self.path_segments.clear()
        self.stage_connectors.clear()
        self.building_rects.clear()
        self.arena_rects.clear()
        self.floor_decorations.clear()
        self.stage_definitions.clear()
        self.checkpoints.clear()
        self.future_floor_data = []
        self.future_path_segments = []
        self.future_arena_rects = []
        self.future_content_loaded = False
        self.active_enemy_stage_ids = set()
        self.loaded_enemy_batch = 0
        self.ending_area = None
        self.ending_items = []
        self.level_completed = False
        self.level2_background_lines = []
        self.level2_wall_rects = []
        self.level2_door_visuals = []
        self.level2_door_blockers = []
        self.level2_ending_items = []
        self.level2_ending_layer_groups = {"dark": [], "puddles": [], "tables": [], "rubble": [], "end": []}
        self.level2_custom_blockers = []
        self.level2_is_ending_layout = False
        self.level2_ending_data = None
        self.level2_loop_index = getattr(self, "level2_loop_index", 0)
        if self.level2_loop_index >= 5 and not getattr(self, "endless_mode", False):
            self.generate_level2_ending_layout()
            return

        # Increase the distance between junctions without widening corridors.
        cell = 1800.0
        hall = 330.0
        half = cell / 2.0
        arm = hall / 2.0
        dirs = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}
        opposite = {"n": "s", "s": "n", "e": "w", "w": "e"}

        # Four sequential cells, joined by opposite-facing edge connectors.
        # World Y increases downward: the elevator connects to the SOUTH
        # edge of stage zero, and the final stage exits to the NORTH edge.
        # All intermediate entrances are opposite the preceding stage exit.
        order = ("n", "e", "s", "w")
        opposite = {"n":"s", "s":"n", "e":"w", "w":"e"}
        dirs = {"n":(0,-1),"e":(1,0),"s":(0,1),"w":(-1,0)}
        # Prevent crossing the standalone room directly south of the elevator.
        # Stage zero physically enters from the north (top) edge.
        def build_route():
            route=[(0,0)]
            entries=["n"]
            exits=[]
            used={(0,0)}
            def extend():
                k=len(route)-1
                entry=entries[-1]
                if k == LEVEL2_STAGES_PER_LOOP - 1:
                    if entry in ("n", "s"):
                        return False
                    nx,ny=dirs["n"]
                    cx,cy=route[-1]
                    if (cx+nx,cy+ny) in used:
                        return False
                    exits.append("n")
                    return True
                possibilities=[d for d in order if d != entry]
                # A stage may not reverse an exit chosen in either of the
                # preceding two stages. Apply this to every cardinal edge.
                previous_exits=exits[-2:]
                possibilities=[d for d in possibilities if all(d!=opposite[prev] for prev in previous_exits)]
                if k == 0:
                    # The first outgoing connection must turn left or right.
                    possibilities=[d for d in possibilities if d in ("e", "w")]
                random.shuffle(possibilities)
                for direction in possibilities:
                    dx,dy=dirs[direction]
                    x,y=route[-1]
                    new=(x+dx,y+dy)
                    if new in used or new==(0,1):
                        continue
                    # Do not let the next stage use a top entry when the
                    # final stage is due to finish with a top exit.
                    next_entry=opposite[direction]
                    if k == LEVEL2_STAGES_PER_LOOP - 2 and next_entry in ("n", "s"):
                        continue
                    used.add(new);route.append(new)
                    entries.append(next_entry);exits.append(direction)
                    if extend():return True
                    exits.pop();entries.pop();route.pop();used.remove(new)
                return False
            return (route,entries,exits) if extend() else None
        layout=build_route()
        if layout is None:
            raise RuntimeError("Unable to construct a non-overlapping Level 2 stage route")
        positions,stage_entries,stage_exits=layout
        self.level2_stage_connections = [
            {"index":i,"cell":positions[i],"start_edge":stage_entries[i],
             "end_edge":stage_exits[i]} for i in range(len(positions))]
        position_set = set(positions)
        margin = 60.0
        bg_left = min(gx * cell - half for gx, _ in positions) - 180
        bg_right = max(gx * cell + half for gx, _ in positions) + 180
        bg_top = min(gy * cell - half + 1800.0 for _, gy in positions) - 180
        bg_bottom = max(gy * cell + half + 1800.0 for _, gy in positions) + 180
        # The exterior background extends beyond the accessible cells.
        self.level2_background_rect = (bg_left - cell, bg_top - cell, bg_right + cell, bg_bottom + cell)
        stripe_gap = 150.0
        stripe_y = self.level2_background_rect[1]
        while stripe_y <= self.level2_background_rect[3]:
            self.level2_background_lines.append((self.level2_background_rect[0], stripe_y, self.level2_background_rect[2], stripe_y))
            stripe_y += stripe_gap

        def add_floor(rect, owner):
            self.floor_rects.append(rect)
            self.floor_owners.append(owner)

        # Level 2 can now mix long cross-hall stages with larger arena rooms.
        # Keep the first stage as a standard cross so the player spawn stays
        # simple, then convert a few later stages into arenas.
        candidate_arena_indices = list(range(1, len(positions)))
        arena_stage_count = min(max(2, len(positions) // 4), len(candidate_arena_indices))
        arena_indices = {0} | (set(random.sample(candidate_arena_indices, arena_stage_count)) if candidate_arena_indices else set())

        for index, (gx, gy) in enumerate(positions):
            cx = gx * cell
            cy = gy * cell + 1800.0
            owner = f"level2_{index}"
            is_arena = index in arena_indices

            # Endpoints are centered at the EXTREME EDGES of the stage,
            # not at the central crossing. The next stage enters through
            # the opposite edge of the previous stage's exit.
            open_dirs={stage_entries[index],stage_exits[index]}
            if index==0:
                open_dirs.add("s")  # Elevator entrance at the lower edge.
            start_dx,start_dy=dirs[stage_entries[index]]
            end_dx,end_dy=dirs[stage_exits[index]]
            start_point=(cx+start_dx*half,cy+start_dy*half)
            end_point=(cx+end_dx*half,cy+end_dy*half)

            if is_arena:
                room_half = min(half - 150.0, 540.0)
                connector_len = max(60.0, half - room_half)
                # Central room.
                add_floor((cx - room_half, cy - room_half, cx + room_half, cy + room_half), owner)
                # Narrow connector arms reaching the cell edges.
                add_floor((cx - half, cy - arm, cx - room_half, cy + arm), owner)
                add_floor((cx + room_half, cy - arm, cx + half, cy + arm), owner)
                add_floor((cx - arm, cy - half, cx + arm, cy - room_half), owner)
                add_floor((cx - arm, cy + room_half, cx + arm, cy + half), owner)
                self.spawnable_regions.append((cx - room_half * 0.85, cy - room_half * 0.85, cx + room_half * 0.85, cy + room_half * 0.85))
                self.stage_definitions.append({"index": index, "type": "arena", "center": (cx, cy),
                                           "start_edge":stage_entries[index],"end_edge":stage_exits[index],
                                           "start_region":start_point,"end_region":end_point,
                                           "regions": [(cx-room_half,cy-room_half,cx+room_half,cy+room_half)], "enemy_count": 5})
                self.arena_rects.append({"rect": (cx - room_half, cy - room_half, cx + room_half, cy + room_half), "stage": index, "level": 2})
            else:
                add_floor((cx - half, cy - arm, cx + half, cy + arm), owner)
                add_floor((cx - arm, cy - half, cx + arm, cy + half), owner)
                self.spawnable_regions.append((cx - hall * 0.95, cy - hall * 0.95, cx + hall * 0.95, cy + hall * 0.95))
                self.stage_definitions.append({"index": index, "type": "normal", "center": (cx, cy),
                                               "start_edge":stage_entries[index],"end_edge":stage_exits[index],
                                               "start_region":start_point,"end_region":end_point,
                                               "regions": [(cx-arm,cy-arm,cx+arm,cy+arm)], "enemy_count": 3})

            door_depth = 54.0
            door_gap = hall * 0.94
            blocker_depth = 26.0
            if "n" not in open_dirs:
                door_y = cy - half + door_depth / 2 + 7
                self.level2_door_visuals.append({"orientation": "h", "rect": (cx - door_gap / 2, door_y - door_depth / 2, cx + door_gap / 2, door_y + door_depth / 2)})
                self.level2_door_blockers.append((cx - hall / 2, cy - half - blocker_depth, cx + hall / 2, cy - half + 4))
            if "s" not in open_dirs and index != 0:
                door_y = cy + half - door_depth / 2 - 7
                self.level2_door_visuals.append({"orientation": "h", "rect": (cx - door_gap / 2, door_y - door_depth / 2, cx + door_gap / 2, door_y + door_depth / 2)})
                self.level2_door_blockers.append((cx - hall / 2, cy + half - 4, cx + hall / 2, cy + half + blocker_depth))
            if "w" not in open_dirs:
                door_x = cx - half + door_depth / 2 + 7
                self.level2_door_visuals.append({"orientation": "v", "rect": (door_x - door_depth / 2, cy - door_gap / 2, door_x + door_depth / 2, cy + door_gap / 2)})
                self.level2_door_blockers.append((cx - half - blocker_depth, cy - hall / 2, cx - half + 4, cy + hall / 2))
            if "e" not in open_dirs:
                door_x = cx + half - door_depth / 2 - 7
                self.level2_door_visuals.append({"orientation": "v", "rect": (door_x - door_depth / 2, cy - door_gap / 2, door_x + door_depth / 2, cy + door_gap / 2)})
                self.level2_door_blockers.append((cx + half - 4, cy - hall / 2, cx + half + blocker_depth, cy + hall / 2))

        # The intermediate-stage doors are removed; only the starting-room
        # decorations and elevator panels remain visible.
        self.level2_door_visuals.clear()
        self.level2_door_blockers.clear()

        self.level2_door_visuals.clear()
        self.level2_door_blockers.clear()
        # The elevator is a persistent, self-contained region. The tutorial
        # starting room exists only on the very first visit, not in later loops.
        # The original cabin is only an entrance. Destination red is the
        # checkpoint sensor after every five-stage combat loop.
        # Both initial and generated loops have a genuine walkable arrival
        # elevator, not merely a drawn cabin.  It also meets stage zero's
        # north-facing entrance at Y=900 through the short connector.
        add_floor((-165.0, 540.0, 165.0, 845.0), "level2_elevator")
        # Passage connects the elevator's upper opening to the SOUTH edge
        # of the first stage at world Y = 0 (stage center is Y = -900).
        # Narrow entrance walkway protrudes into the larger starting room.
        add_floor((-118.0, 835.0, 118.0, 1010.0), "level2_connector")
        if self.level2_loop_index == 0:
            add_floor((-390.0, 985.0, 390.0, 1450.0), "level2_start")
        self.player_x, self.player_y = (
            (0.0, 1160.0) if self.level2_loop_index == 0 else (0.0, 680.0)
        )

        # Destination elevator follows the fifth stage's north exit.
        # An 180-unit-wide walkway connects the 330-unit stage passage to
        # the full-width cabin, instead of joining them directly.
        end_stage = self.stage_definitions[-1]
        exit_cx, exit_cy = end_stage["center"]
        exit_top = exit_cy - half
        connector_width = 180.0
        connector_length = 180.0
        cabin_bottom = exit_top - connector_length
        self.level2_destination_rect = (exit_cx-165, cabin_bottom-315,
                                        exit_cx+165, cabin_bottom)
        self.level2_destination_red = (exit_cx-160, cabin_bottom-315,
                                       exit_cx+160, cabin_bottom-94.5)
        # Use an overlapping 180-unit connector so the walkable floor is
        # continuous from the north stage arm to the elevator entrance.
        connector_floor = (exit_cx - connector_width / 2, cabin_bottom - 8,
                           exit_cx + connector_width / 2, exit_top + 8)
        add_floor(connector_floor, "level2_destination_walkway")
        add_floor(self.level2_destination_rect, "level2_destination_elevator")
        # The destination is a loop endpoint, never a blocked dead-end door.
        self.level2_door_visuals = [
            d for d in self.level2_door_visuals if not (
                d["orientation"] == "h"
                and abs((d["rect"][0]+d["rect"][2])/2-exit_cx)<2
                and abs((d["rect"][1]+d["rect"][3])/2-exit_top)<100)]
        self.level2_door_blockers = [
            b for b in self.level2_door_blockers if not (
                abs((b[0]+b[2])/2-exit_cx)<2
                and abs((b[1]+b[3])/2-exit_top)<100)]
        self.level2_elevator_red = ((-160,540,160,753.5)
                                    if self.level2_loop_index == 0
                                    else self.level2_destination_red)

        # Outside the actual floor footprints is already black. Do not create
        # giant filler cells: they draw through turns, the elevator, and distant
        # empty space. The narrow edge wall-gradient strips are generated from
        # the union of walkable floors in make_level2_wall_bands().
        self.level2_wall_rects = []

        # Continuous global diagonal grid.  The very long parallel lines
        # are all part of one world-aligned bottom decoration layer.  Solid
        # wall masses are rendered above the grid, masking exterior portions.
        # Generating per-room clipped fragments created visible discontinuities
        # at junctions; this avoids all such seams.
        pattern_pitch = 168.0
        left = min(r[0] for r in self.floor_rects) - 220.0
        top = min(r[1] for r in self.floor_rects) - 220.0
        right = max(r[2] for r in self.floor_rects) + 220.0
        bottom = max(r[3] for r in self.floor_rects) + 220.0
        diagonal_span = (right-left)+(bottom-top)
        # x + y = intercept, and x - y = intercept.  Both pass
        # all the way across the map, not clipped to individual stages.
        for slope in (1.0, -1.0):
            low = (left-bottom if slope == 1 else left+top)
            high = (right-top if slope == 1 else right+bottom)
            for index in range(math.floor(low/pattern_pitch)-1,
                               math.ceil(high/pattern_pitch)+2):
                intercept = index * pattern_pitch
                x_at_top = intercept + slope * top
                x_at_bottom = intercept + slope * bottom
                self.floor_decorations.append({
                    "type": "line",
                    "points": ((x_at_top, top), (x_at_bottom, bottom)),
                    "color": LEVEL2_FLOOR_GRID_COLOR, "width": 3.0,
                })

        if self.level2_loop_index == 0:
            allowed = {"level2_elevator", "level2_connector", "level2_start"}
            paired = [(rect, owner) for rect, owner in zip(self.floor_rects, self.floor_owners) if owner in allowed]
            self.floor_rects = [rect for rect, _ in paired]
            self.floor_owners = [owner for _, owner in paired]
            self.level2_wall_rects = []
            self.level2_background_lines = []
            self.floor_decorations = []
            # Clip the criss-cross pattern to the actual visible starting room.
            # Clip each x-y = constant or x+y = constant line to a rectangle.
            for x1, y1, x2, y2 in self.floor_rects:
                if (x2-x1) < 90 or (y2-y1) < 90:
                    continue
                for slope in (-1, 1):
                    for intercept in range(-4500, 4501, 168):
                        pts=[]
                        for x in (x1,x2):
                            y=slope*x+intercept
                            if y1<=y<=y2:pts.append((x,y))
                        for y in (y1,y2):
                            x=(y-intercept)/slope
                            if x1<=x<=x2:pts.append((x,y))
                        if len(pts)>=2:
                            a,b=pts[0],next((q for q in pts[1:] if q!=pts[0]),pts[-1])
                            if a!=b:self.floor_decorations.append({"type":"line","points":(a,b),"color":LEVEL2_START_GRID_COLOR,"width":2.5})
        self.generated_path_width = hall
        # Spawn location is set above by the elevator sequence.

    def generate_level2_ending_layout(self):
        """Single custom finale for Level 2 after the first combat loop."""
        self.current_level = 2
        self.level2_is_ending_layout = True
        self.active_enemy_stage_ids = set()
        self.generated_path_width = 330.0
        self.stage_definitions = []
        self.spawnable_regions = []
        self.stage_connectors = []
        self.path_segments = []
        self.arena_rects = []
        self.level2_background_lines = []
        self.level2_wall_rects = []
        self.level2_door_visuals = []
        self.level2_door_blockers = []
        self.floor_rects = []
        self.floor_owners = []
        self.floor_decorations = []
        self.level2_custom_blockers = []

        def add_floor(rect, owner):
            self.floor_rects.append(rect)
            self.floor_owners.append(owner)

        # Exact orthogonal route: elevator -> narrow neck -> junction.
        # The lower branch is blocked; the east branch runs 600 units,
        # turns north for 600 units, then enters a 500 x 500 room.
        # Full-width branches (330) match normal Level 2 hallways.
        # The only narrow pieces are the cabin neck and final-room entry.
        start_elevator = (-890.0, 350.0, -590.0, 650.0)
        start_neck = (-830.0, 645.0, -650.0, 850.0)
        main_hall = (-905.0, 835.0, -575.0, 1165.0)
        right_horizontal = (-575.0, 835.0, 190.0, 1165.0)
        right_hall = (-140.0, 315.0, 190.0, 1165.0)
        # Continue directly from the northbound corridor at full width.
        # Removing the narrow neck eliminates the two small doorway shoulders.
        outdoor_path = (-140.0, -1100.0, 190.0, 330.0)
        blocked_path_front = (-905.0, 1165.0, -575.0, 1480.0)
        blocked_path_back = (-905.0, 1480.0, -575.0, 1830.0)
        for rect, owner in (
            (start_elevator, 'level2_end_elevator'),
            (start_neck, 'level2_end_start'),
            (main_hall, 'level2_end_hall'),
            (right_horizontal, 'level2_end_hall'),
            (right_hall, 'level2_end_hall'),
            (outdoor_path, 'level2_end_outdoors'),
            (blocked_path_front, 'level2_end_blocked'),
            (blocked_path_back, 'level2_end_dark'),
        ):
            add_floor(rect, owner)

        # World-aligned long crossed floor lines at the bottom layer.
        left = min(r[0] for r in self.floor_rects) - 200.0
        top = min(r[1] for r in self.floor_rects) - 200.0
        right = max(r[2] for r in self.floor_rects) + 200.0
        bottom = max(r[3] for r in self.floor_rects) + 200.0
        self.level2_background_rect = (left - 400.0, top - 400.0, right + 400.0, bottom + 400.0)
        pitch = 170.0
        for slope in (1.0, -1.0):
            low = (left - bottom if slope == 1 else left + top)
            high = (right - top if slope == 1 else right + bottom)
            for index in range(math.floor(low / pitch) - 1, math.ceil(high / pitch) + 2):
                intercept = index * pitch
                x_at_top = intercept + slope * top
                x_at_bottom = intercept + slope * bottom
                self.floor_decorations.append({
                    'type': 'line',
                    'points': ((x_at_top, top), (x_at_bottom, bottom)),
                    'color': LEVEL2_FLOOR_GRID_COLOR,
                    'width': 3.0,
                })

        # The upper part of the road is the exit trigger. The white bands
        # mark the exterior threshold as shown in the reference.
        self.level2_end_region = (-140.0, -1100.0, 190.0, -500.0)
        self.level2_ending_data = {
            'dark_path': [blocked_path_back],
            'elevator': [start_elevator],
            'brown_region': self.level2_end_region,
            # 1000-unit exit marking, separate 600-unit completion trigger.
            # 20 white-to-grey gradient bands, retaining the 50% stipple.
            'outside_marks': [
                ((-140.0, -1100.0 + i*50.0, 190.0, -1100.0 + (i+1)*50.0),
                 '#{0:02x}{0:02x}{0:02x}'.format(round(255 - 116*i/19)))
                for i in range(20)
            ],
            'puddles': [
                {'rect': (-800, 1570, -725, 1655), 'fill': '#00401A', 'stipple': 'gray50'},
                {'rect': (-735, 1640, -655, 1730), 'fill': '#00401A', 'stipple': 'gray50'},
                {'rect': (-640, 1605, -603, 1648), 'fill': '#00401A', 'stipple': 'gray50'},
            ],
            'tables': [],
            'rubble': [
                {'points': [(-922, 1385), (-850, 1350), (-775, 1442), (-914, 1510)], 'fill': '#4a4a4a', 'outline': '#000000', 'width': 3},
                {'points': [(-868, 1478), (-783, 1350), (-668, 1432), (-745, 1548)], 'fill': '#454545', 'outline': '#000000', 'width': 3},
                {'points': [(-747, 1425), (-636, 1357), (-557, 1410), (-589, 1532)], 'fill': '#4f4f4f', 'outline': '#000000', 'width': 3},
                {'points': [(-925, 1515), (-847, 1410), (-731, 1537), (-860, 1590)], 'fill': '#3d3d3d', 'outline': '#000000', 'width': 3},
                {'points': [(-772, 1559), (-693, 1412), (-552, 1546), (-658, 1608)], 'fill': '#414141', 'outline': '#000000', 'width': 3},
            ],
        }
        # Collision: rubble blocks the lower corridor.
        self.level2_custom_blockers = [(-920.0, 1390.0, -560.0, 1555.0)]
        self.player_x, self.player_y = -740.0, 490.0
        self.level2_respawn_point = (self.player_x, self.player_y)
        self.level2_elevator_red = (10**9, 10**9, 10**9, 10**9)
        self.level2_destination_red = self.level2_elevator_red
        self.level2_destination_rect = None
        self.level2_elevator_cooldown = 999999.0

    def create_level2_ending_scenery(self):
        for item in getattr(self, "level2_ending_items", []):
            self.canvas.delete(item)
        self.level2_ending_items = []
        self.level2_ending_layer_groups = {"dark": [], "puddles": [], "tables": [], "rubble": [], "end": []}
        data = getattr(self, "level2_ending_data", None)
        if not data:
            return
        def add_rect(rect, fill, outline="", width=0, stipple="", bucket="dark"):
            item = self.canvas.create_rectangle(-1000,-1000,-900,-900, fill=fill, outline=outline, width=width, stipple=stipple)
            self.level2_ending_items.append(item)
            self.level2_ending_layer_groups[bucket].append(item)
            return item, ("rect", rect)
        def add_ellipse_poly(rect, fill, outline="", width=0, stipple="gray50", bucket="puddles"):
            left, top, right, bottom = rect
            cx = (left + right) * 0.5
            cy = (top + bottom) * 0.5
            rx = max(1.0, (right - left) * 0.5)
            ry = max(1.0, (bottom - top) * 0.5)
            points = []
            for degree in range(0, 360, 15):
                theta = math.radians(degree)
                points.append((cx + math.cos(theta) * rx, cy + math.sin(theta) * ry))
            item = self.canvas.create_polygon(*([-1000, -1000] * len(points)), fill=fill, outline=outline, width=width, stipple=stipple)
            self.level2_ending_items.append(item)
            self.level2_ending_layer_groups[bucket].append(item)
            return item, ("poly", points)
        def add_poly(points, fill, outline="#000000", width=1, stipple="", bucket="tables"):
            item = self.canvas.create_polygon(*([-1000, -1000] * len(points)), fill=fill, outline=outline, width=width, stipple=stipple)
            self.level2_ending_items.append(item)
            self.level2_ending_layer_groups[bucket].append(item)
            return item, ("poly", points)
        self.level2_ending_geometry = []
        for rect in data.get("elevator", []):
            self.level2_ending_geometry.append(add_rect(rect, "#efe3ae", bucket="dark"))
            self.level2_ending_geometry.append(add_rect((rect[0], rect[1], rect[2], rect[1]+12), "#f0d99b", bucket="dark"))
            # At-rest grey door leaves, retained within cabin opening.
            self.level2_ending_geometry.append(add_rect((rect[0], rect[3]-20, rect[0]+10, rect[3]), "#999999", bucket="dark"))
            self.level2_ending_geometry.append(add_rect((rect[2]-10, rect[3]-20, rect[2], rect[3]), "#999999", bucket="dark"))
        for rect in data.get("dark_path", []):
            self.level2_ending_geometry.append(add_rect(rect, "#4a4a4a", bucket="dark"))
        for rect, color in data.get("outside_marks", []):
            self.level2_ending_geometry.append(add_rect(
                rect, color, stipple="gray50", bucket="dark"))
        for puddle in data.get("puddles", []):
            self.level2_ending_geometry.append(add_ellipse_poly(puddle["rect"], puddle["fill"], puddle.get("outline", ""), puddle.get("width", 0), puddle.get("stipple", "gray50"), "puddles"))
        for table in data.get("tables", []):
            self.level2_ending_geometry.append(add_poly(table["points"], table["fill"], table.get("outline", "#000000"), table.get("width", 1), table.get("stipple", ""), "tables"))
        for rubble in data.get("rubble", []):
            self.level2_ending_geometry.append(add_poly(rubble["points"], rubble["fill"], rubble.get("outline", "#000000"), rubble.get("width", 1), rubble.get("stipple", ""), "rubble"))
        # Invisible finish trigger: the outside threshold itself is white.
        # Its rectangle is used for collision-free completion detection only.

    def update_level2_ending_scenery(self):
        for item, geometry in getattr(self, "level2_ending_geometry", []):
            if geometry[0] == "poly":
                coords = []
                for x, y in geometry[1]:
                    sx, sy = self.world_to_screen(x, y)
                    coords.extend((sx, sy))
                self.canvas.coords(item, *coords)
            else:
                x1, y1, x2, y2 = geometry[1]
                a, b = self.world_to_screen(x1, y1)
                c, d = self.world_to_screen(x2, y2)
                self.canvas.coords(item, a, b, c, d)

    def make_level2_wall_bands(self):
        """Exact joined, outward depth bands from the UNION of all floors.

        Partition only at floor boundaries and square-offset boundaries.
        This avoids corner seams without third-party geometry libraries.
        """
        floors = self.floor_rects
        offsets = (0.0,12.0,24.0,36.0,48.0,60.0,72.0,84.0)
        # Level 2 walls: a clearly visible dark inner band against the floor,
        # then progressively lighter bands outward.
        colors = ("#858585", "#757575", "#646464", "#535353", "#404040", "#292929", "#101010")
        xs = sorted({edge+direction*offset
                     for a,b,c,d in floors for edge in (a,c)
                     for direction in (-1,1) for offset in offsets})
        ys = sorted({edge+direction*offset
                     for a,b,c,d in floors for edge in (b,d)
                     for direction in (-1,1) for offset in offsets})
        # Merge columns for each row, then merge matching runs vertically.
        active = {}
        result = []
        for yi in range(len(ys)-1):
            y0,y1=ys[yi],ys[yi+1]
            if y1-y0 < 0.001: continue
            ym=(y0+y1)*0.5
            runs=[]
            run_color=None
            run_start=None
            for xi in range(len(xs)):
                color=None
                if xi < len(xs)-1:
                    x0,x1=xs[xi],xs[xi+1]
                    xm=(x0+x1)*0.5
                    distance=min(max(max(a-xm,0,xm-c),
                                     max(b-ym,0,ym-d)) for a,b,c,d in floors)
                    if 0.001 < distance < offsets[-1]:
                        band=next((j for j in range(len(colors))
                                   if distance <= offsets[j+1]),len(colors)-1)
                        color=colors[band]
                if color != run_color:
                    if run_color is not None:
                        runs.append((run_start,xs[xi],run_color))
                    run_start=xs[xi] if color is not None else None
                    run_color=color
            if run_color is not None and run_start is not None:
                runs.append((run_start, xs[-1], run_color))
            updated={}
            for x0,x1,color in runs:
                key=(x0,x1,color)
                if key in active:
                    rect=active[key]
                    rect[3]=y1
                else:
                    rect=[x0,y0,x1,y1]
                    result.append((rect,color))
                updated[key]=rect
            active=updated
        return result

    def create_level2_visuals(self):
        self.level2_background_items = []
        self.level2_wall_items = []
        self.level2_door_items = []
        if getattr(self, "level2_background_rect", None) is not None:
            bg = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#000000", outline="")
            self.level2_background_items.append(bg)
            for _ in self.level2_background_lines:
                line = self.canvas.create_line(-1000, -1000, -900, -900, fill="#000000", width=max(1, int(22 * self.ui_scale)))
                self.level2_background_items.append(line)
        # A wall is a SINGLE continuous region outside the union of every
        # cross-shaped floor.  Make parallel *bands of filled rectangles*
        # rather than independently shifted line segments.  This produces
        # clean joined (mitered) corners with no projected end caps or gaps.
        self.level2_wall_items = []
        for _ in self.level2_wall_rects:
            item = self.canvas.create_rectangle(-1000,-1000,-900,-900,
                                               fill="#000000",outline="")
            self.level2_wall_items.append((item,))

        self.level2_wall_band_rects = self.make_level2_wall_bands()
        self.level2_wall_band_items = [self.canvas.create_rectangle(
            -1000,-1000,-900,-900, fill=color,outline="")
            for _,color in self.level2_wall_band_rects]
        for doorway in self.level2_door_visuals:
            if doorway["orientation"] == "h":
                a = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#a3a3a3", outline="#000000", width=max(1, int(round(2 * self.ui_scale))))
                b = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#a3a3a3", outline="#000000", width=max(1, int(round(2 * self.ui_scale))))
                seam = self.canvas.create_line(-1000, -1000, -900, -900, fill="#000000", width=max(1, int(round(3 * self.ui_scale))))
                h1 = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#101010", outline="")
                h2 = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#101010", outline="")
                self.level2_door_items.append((a, b, seam, h1, h2))
            else:
                a = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#a3a3a3", outline="#000000", width=max(1, int(round(2 * self.ui_scale))))
                b = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#a3a3a3", outline="#000000", width=max(1, int(round(2 * self.ui_scale))))
                seam = self.canvas.create_line(-1000, -1000, -900, -900, fill="#000000", width=max(1, int(round(3 * self.ui_scale))))
                h1 = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#101010", outline="")
                h2 = self.canvas.create_rectangle(-1000, -1000, -900, -900, fill="#101010", outline="")
                self.level2_door_items.append((a, b, seam, h1, h2))

    def update_level2_visuals(self):
        if self.level2_background_items and self.level2_background_rect is not None:
            x1, y1 = self.world_to_screen(self.level2_background_rect[0], self.level2_background_rect[1])
            x2, y2 = self.world_to_screen(self.level2_background_rect[2], self.level2_background_rect[3])
            self.canvas.coords(self.level2_background_items[0], x1, y1, x2, y2)
            for item, line in zip(self.level2_background_items[1:], self.level2_background_lines):
                sx1, sy1 = self.world_to_screen(line[0], line[1])
                sx2, sy2 = self.world_to_screen(line[2], line[3])
                self.canvas.coords(item, sx1, sy1, sx2, sy2)
        for rect, items in zip(self.level2_wall_rects, self.level2_wall_items):
            x1,y1 = self.world_to_screen(rect[0],rect[1])
            x2,y2 = self.world_to_screen(rect[2],rect[3])
            self.canvas.coords(items[0],x1,y1,x2,y2)

        for (rect,_color), item in zip(self.level2_wall_band_rects,
                                      self.level2_wall_band_items):
            a,b = self.world_to_screen(rect[0],rect[1])
            c,d = self.world_to_screen(rect[2],rect[3])
            self.canvas.coords(item,a,b,c,d)
        for doorway, items in zip(self.level2_door_visuals, self.level2_door_items):
            x1, y1, x2, y2 = doorway["rect"]
            sx1, sy1 = self.world_to_screen(x1, y1)
            sx2, sy2 = self.world_to_screen(x2, y2)
            a, b, seam, h1, h2 = items
            if doorway["orientation"] == "h":
                mid = (sx1 + sx2) / 2
                self.canvas.coords(a, sx1, sy1, mid, sy2)
                self.canvas.coords(b, mid, sy1, sx2, sy2)
                self.canvas.coords(seam, mid, sy1, mid, sy2)
                hw = max(5, int(round(8 * self.ui_scale)))
                hh = max(5, int(round(8 * self.ui_scale)))
                self.canvas.coords(h1, mid - 22 * self.ui_scale - hw / 2, (sy1 + sy2) / 2 - hh / 2, mid - 22 * self.ui_scale + hw / 2, (sy1 + sy2) / 2 + hh / 2)
                self.canvas.coords(h2, mid + 22 * self.ui_scale - hw / 2, (sy1 + sy2) / 2 - hh / 2, mid + 22 * self.ui_scale + hw / 2, (sy1 + sy2) / 2 + hh / 2)
            else:
                mid = (sy1 + sy2) / 2
                self.canvas.coords(a, sx1, sy1, sx2, mid)
                self.canvas.coords(b, sx1, mid, sx2, sy2)
                self.canvas.coords(seam, sx1, mid, sx2, mid)
                hw = max(5, int(round(8 * self.ui_scale)))
                hh = max(5, int(round(8 * self.ui_scale)))
                self.canvas.coords(h1, (sx1 + sx2) / 2 - hw / 2, mid - 22 * self.ui_scale - hh / 2, (sx1 + sx2) / 2 + hw / 2, mid - 22 * self.ui_scale + hh / 2)
                self.canvas.coords(h2, (sx1 + sx2) / 2 - hw / 2, mid + 22 * self.ui_scale - hh / 2, (sx1 + sx2) / 2 + hw / 2, mid + 22 * self.ui_scale + hh / 2)

    def create_level2_elevator_visuals(self):
        """Elevator cabin, red sensor, southern starting-room door and sliding gate."""
        self.level2_elevator_items = []
        if getattr(self, "level2_is_ending_layout", False):
            self.level2_elevator_doors = []
            self.level2_elevator_gate = None
            return
        def rectangle(rect, fill, outline="", width=1):
            item = self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=fill,
                                                outline=outline,width=width)
            self.level2_elevator_items.append((item,"rect",rect))
        if self.level2_loop_index == 0:
            rectangle((-165,540,165,845), "#efe3ae")
            rectangle((-165,540,165,552), "#f0d99b")
        else:
            # A new loop needs an arrival elevator near the spawn AND a
            # separate destination elevator at the final stage.
            rectangle((-165,540,165,845), "#efe3ae")
            rectangle((-165,540,165,552), "#f0d99b")
            rectangle(self.level2_destination_rect, "#efe3ae", "#303030", 3)
            left,top,right,bottom=self.level2_destination_rect
            rectangle((left,top,right,top+12), "#f0d99b")
        rectangle(self.level2_elevator_red, "", "", 0)
        # Decorative grey doors on the southern edge of the simple room.
        if self.level2_loop_index == 0:
            rectangle((-155,1438,-4,1490), "#bcbcbc", "#101010", 3)
            rectangle((4,1438,155,1490), "#bcbcbc", "#101010", 3)
            rectangle((-7,1438,7,1490), "#090909")
            rectangle((-46,1461,-36,1472), "#111111")
            rectangle((36,1461,46,1472), "#111111")
        # Sliding panels cover the bottom opening of the elevator.
        self.level2_elevator_doors = [
            self.canvas.create_rectangle(-1000,-1000,-900,-900,
                fill="#9b9b9b",outline="#161616",width=3),
            self.canvas.create_rectangle(-1000,-1000,-900,-900,
                fill="#9b9b9b",outline="#161616",width=3),
        ]
        self.level2_elevator_gate = None

    def update_level2_elevator_visuals(self):
        # The post-loop ending area intentionally has no elevator or doors.
        # Avoid dereferencing its absent destination rectangle on every frame.
        if getattr(self, "level2_is_ending_layout", False):
            return
        for item,kind,rect in getattr(self,"level2_elevator_items",[]):
            a,b=self.world_to_screen(rect[0],rect[1]);c,d=self.world_to_screen(rect[2],rect[3])
            self.canvas.coords(item,a,b,c,d)
        phase=self.level2_elevator_phase
        amount = getattr(self,"level2_door_closure",0.0)
        # At rest the panels are parked to the sides. Closing moves both
        # toward the middle without scaling the panels themselves.
        width=165.0
        # Opening doors are at the loop entrance. Closing doors are at the
        # destination elevator after the last stage.
        at_destination = (self.level2_loop_index > 0 and phase != "opening"
                          and self.level2_destination_rect is not None)
        cabin_x=(self.level2_destination_rect[0]+self.level2_destination_rect[2])/2 if at_destination else 0.0
        cabin_y=self.level2_destination_rect[3] if at_destination else 845.0
        # Slide wholly WITHIN the elevator aperture. Parked panels have
        # zero visible width rather than protruding behind exterior walls.
        left=(cabin_x-165.0, cabin_x-165.0 + width*amount)
        right=(cabin_x+165.0-width*amount, cabin_x+165.0)
        for item,(x1,x2) in zip(self.level2_elevator_doors,(left,right)):
            a,b=self.world_to_screen(x1,cabin_y-23.0)
            c,d=self.world_to_screen(x2,cabin_y-2.0)
            self.canvas.coords(item,a,b,c,d)
            self.canvas.itemconfigure(item,state="normal" if x2-x1>0.5 else "hidden")

    def hide_level2_world_for_elevator(self):
        """Hide previous loop immediately; retain elevator and player on screen."""
        self.level2_hidden_items=[]
        groups=(self.map_rect_items,self.floor_decoration_items,
                self.dark_pathway_effect_items,self.level2_background_items,
                self.level2_wall_band_items)
        for group in groups:
            for item in group:
                self.canvas.itemconfigure(item,state="hidden")
                self.level2_hidden_items.append(item)
        for group in (self.level2_wall_items,self.level2_door_items,self.enemy_shapes):
            for entry in group:
                for item in entry:
                    self.canvas.itemconfigure(item,state="hidden")
                    self.level2_hidden_items.append(item)
        # Remove previous-loop effects and particles as soon as the doors shut.
        for item in getattr(self,"level2_attack_items",[]):
            self.canvas.itemconfigure(item,state="hidden")
            self.level2_hidden_items.append(item)
        for item in getattr(self,"particle_items",[]):
            try:
                self.canvas.itemconfigure(item,state="hidden")
                self.level2_hidden_items.append(item)
            except (TypeError, tk.TclError):
                pass
        # Hide all elevator decoration that belongs to the starting room;
        # keep only the active cabin and its two moving panels.
        for item,kind,rect in self.level2_elevator_items:
            source_cabin = rect[0] >= -170 and rect[2] <= 170 and 535 <= rect[1] <= 850
            # Hide starting-room decorations and the non-active cabin.
            if (self.level2_loop_index == 0 and rect[1] >= 1400) or (False and source_cabin):
                self.canvas.itemconfigure(item,state="hidden")
                self.level2_hidden_items.append(item)
        # The cabin floor must still be present while the surrounding map is gone.
        # Keep elevator visuals, but let the normal layer manager place the
        # weapon and player above the cabin's floor on the next draw.
        for item,_,_ in self.level2_elevator_items:
            self.canvas.tag_raise(item)
        for item in self.level2_elevator_doors:
            self.canvas.tag_raise(item)

    def update_level2_elevator(self):
        if self.current_level != 2 or self.death_phase is not None:
            return
        if getattr(self, "level2_is_ending_layout", False) and self.level2_elevator_phase is None:
            return
        phase=self.level2_elevator_phase
        if phase:
            self.level2_elevator_elapsed += self.frame_dt
            elapsed=self.level2_elevator_elapsed
            if phase=="centering":
                # Ease the player to the center of the elevator before its gate moves.
                progress=min(1.0,elapsed/0.5)
                eased=progress*progress*(3.0-2.0*progress)
                sx,sy=self.level2_centering_start
                tx,ty=self.level2_centering_target
                self.player_x=sx+(tx-sx)*eased
                self.player_y=sy+(ty-sy)*eased
                self.dash_remaining=0.0
                if progress>=1.0:
                    self.player_x,self.player_y=tx,ty
                    self.level2_elevator_phase="closing"
                    self.level2_elevator_elapsed=0.0
            elif phase=="closing":
                self.level2_door_closure=min(1.0,elapsed/0.45)
                if elapsed >= 0.45:
                    self.level2_elevator_phase="travel"
                    self.level2_elevator_elapsed=0.0
                    self.hide_level2_world_for_elevator()
            elif phase=="travel":
                self.level2_door_closure=1.0
                if elapsed>=2.5:
                    self.level2_elevator_phase="arrival"
                    self.level2_elevator_elapsed=0.0
            elif phase=="arrival":
                # One gentle left/right movement after the 3-second wait.
                if elapsed<0.12: offset=-8
                elif elapsed<0.24: offset=8
                else: offset=0
                self.main_window.geometry(
                    f"{self.window_width}x{self.window_height}+{self.main_x+offset}+{self.main_y}")
                if elapsed>=0.30:
                    self.main_window.geometry(
                        f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}")
                    self.level2_elevator_phase="settle"
                    self.level2_elevator_elapsed=0.0
            elif phase=="settle":
                # Remain closed another half-second after the final shake.
                self.level2_door_closure=1.0
                if elapsed>=0.5:
                    # Loop index 0 is the empty Level 2 starting room, not a
                    # combat loop. Its elevator must not award the clean +3.
                    if self.level2_loop_index == 0:
                        self.loop_took_damage = False
                    else:
                        self.award_clean_loop_difficulty()
                    self.level2_loop_index+=1
                    self.full_health_streak = (self.full_health_streak
                        if self.player_health == self.player_max_health else 0.0)
                    # Remove old world geometry and replace it with next loop.
                    for enemy,shapes in zip(self.enemies,self.enemy_shapes):
                        for item in shapes: self.canvas.delete(item)
                    self.enemies.clear();self.enemy_shapes.clear()
                    self.level2_corpse_hazards=[]
                    for item in (self.map_rect_items+self.floor_decoration_items+
                                 self.dark_pathway_effect_items): self.canvas.delete(item)
                    for entries in (self.level2_wall_items+self.level2_door_items):
                        for item in entries:self.canvas.delete(item)
                    for item in (self.level2_wall_band_items+self.level2_background_items):
                        self.canvas.delete(item)
                    for item,_,_ in self.level2_elevator_items:self.canvas.delete(item)
                    for item in self.level2_elevator_doors:self.canvas.delete(item)
                    self.generate_level2_map()
                    self.level2_hidden_items=[]
                    self.create_level2_map_canvas_items()
                    if getattr(self, "level2_is_ending_layout", False):
                        # The ending exterior has no doors to animate open.
                        self.announce_loop_progress(self.level2_loop_index)
                        self.level2_elevator_phase=None
                        self.level2_elevator_elapsed=0.0
                        self.level2_door_closure=0.0
                        self.level2_elevator_cooldown=999999.0
                        self.active_enemy_stage_ids=set()
                    else:
                        self.level2_elevator_phase="opening"
                        self.level2_elevator_elapsed=0.0
                        self.level2_door_closure=1.0
                        self.level2_elevator_cooldown=2.0
                        self.active_enemy_stage_ids=set(range(LEVEL2_STAGES_PER_LOOP))
                        self.spawn_enemies_for_stages(range(LEVEL2_STAGES_PER_LOOP))
            elif phase=="opening":
                self.level2_door_closure=max(0.0,1.0-elapsed/0.55)
                if elapsed>=0.55:
                    self.level2_elevator_phase=None
                    self.level2_elevator_elapsed=0.0
                    self.level2_door_closure=0.0
                    self.announce_loop_progress(self.level2_loop_index)
            return
        self.level2_elevator_cooldown=max(0.0,self.level2_elevator_cooldown-self.frame_dt)
        if self.level2_elevator_cooldown>0:return
        if any(e.get("alive",True) for e in self.enemies):return
        x1,y1,x2,y2=self.level2_elevator_red
        if x1<=self.player_x<=x2 and y1<=self.player_y<=y2:
            # The arrival cabin is fixed; later loops activate the destination cabin.
            if self.level2_loop_index > 0 and self.level2_destination_rect is not None:
                cabin=self.level2_destination_rect
            else:
                cabin=(-165.0,540.0,165.0,845.0)
            self.level2_centering_start=(self.player_x,self.player_y)
            self.level2_centering_target=((cabin[0]+cabin[2])/2.0,
                                         (cabin[1]+cabin[3])/2.0)
            self.level2_elevator_phase="centering"
            self.level2_elevator_elapsed=0.0
            self.level2_door_closure=0.0
            self.dash_remaining=0.0
            self.keys_down.clear()
            self.mouse_held=False

    def create_level2_map_canvas_items(self):
        self.map_rect_items=[self.canvas.create_rectangle(-1000,-1000,-900,-900,
              fill=LEVEL2_FLOOR_COLOR,outline="") for _ in self.floor_rects]
        self.dark_pathway_effect_items=[self.canvas.create_rectangle(-1000,-1000,-900,-900,
              fill=POST_CHECKPOINT_FLOOR_COLOR,outline="",state="hidden") for _ in self.floor_rects]
        self.floor_decoration_items=[]
        for deco in self.floor_decorations:
            if deco["type"]=="line":
                item=self.canvas.create_line(-1000,-1000,-900,-900,fill=deco["color"],
                       width=max(1,int(deco["width"]*self.ui_scale)))
            else:
                item=self.canvas.create_rectangle(-1000,-1000,-900,-900,fill=deco["color"])
            self.floor_decoration_items.append(item)
        self.create_level2_visuals()
        self.create_level2_elevator_visuals()
        self.create_level2_ending_scenery()

    def add_floor_rect(self, rect, owner=None):
        self.floor_rects.append(rect)
        self.floor_owners.append(owner)

    def get_floor_color_for_owner(self, owner):
        """
        The preview stage directly beyond a locked checkpoint is darker grey.
        When that checkpoint blockage is cleared, that preview stage returns
        to the normal pathway grey. This works for every checkpoint loop.
        """
        if isinstance(owner, int):
            for checkpoint in self.checkpoints:
                preview_stage = (
                    max(checkpoint["required_stages"]) + 1
                )

                if (
                    owner == preview_stage
                    and not checkpoint["unlocked"]
                ):
                    return POST_CHECKPOINT_FLOOR_COLOR

        return MAP_FLOOR_COLOR


    def add_special_region(self, rect, color):
        self.special_regions.append({"rect": rect, "color": color})

    def generate_random_map(self):
        """
        Generate two rolling sections up-front:

            stages 0-4 -> checkpoint 0 -> preview stage 5
            stages 5-9 -> checkpoint 1 -> preview stage 10

        Only stages 0-4 initially contain enemies. Stage 5 exists beyond the
        first checkpoint with no enemies until checkpoint 0 is reached. At
        that moment stages 0-3 are unloaded and enemies are populated into
        stages 5-9. Stage 10 remains an enemy-free preview after checkpoint 1.
        """
        self.floor_rects.clear()
        self.floor_owners.clear()
        self.special_regions.clear()
        self.spawnable_regions.clear()
        self.path_segments.clear()
        self.stage_connectors.clear()
        self.building_rects.clear()
        self.arena_rects.clear()
        self.floor_decorations.clear()
        self.stage_definitions.clear()
        self.checkpoints.clear()

        path_width = random.randint(300, 360)
        # The entrance must match the adjoining tutorial corridor exactly.
        connector_width = float(path_width)
        connector_height = 280.0
        self.generated_path_width = path_width

        entrance = normalize_rect(
            -connector_width / 2,
            0,
            connector_width / 2,
            connector_height
        )

        self.add_floor_rect(
            entrance,
            owner="start"
        )

        self.stage_connectors.append(entrance)
        self.player_x, self.player_y = rect_center(entrance)

        current_anchor = (0.0, entrance[1])
        current_dir = (0, -1)

        # Choose arena locations independently within each 5-stage batch.
        arena_indices = set()

        for batch_start in (0, STAGES_PER_CHECKPOINT):
            # Any stage may be an arena, including the stage directly before
            # a checkpoint.
            candidates = list(
                range(batch_start, batch_start + STAGES_PER_CHECKPOINT)
            )

            arena_count = (
                2 if random.random() < 0.30 else 1
            )

            arena_indices.update(
                random.sample(
                    candidates,
                    arena_count
                )
            )

        def add_stage_floor(rect, stage_index):
            self.add_floor_rect(
                rect,
                owner=stage_index
            )

        def add_path_segment(
            anchor,
            direction,
            length,
            stage_index
        ):
            rect, next_anchor = corridor_from_anchor(
                anchor[0],
                anchor[1],
                direction,
                length,
                path_width
            )

            add_stage_floor(
                rect,
                stage_index
            )

            self.path_segments.append({
                "rect": rect,
                "direction": direction,
                "stage": stage_index
            })

            return rect, next_anchor

        def side_center(rect, side):
            cx, cy = rect_center(rect)

            if side == "left":
                return (rect[0], cy)
            if side == "right":
                return (rect[2], cy)
            if side == "top":
                return (cx, rect[1])
            return (cx, rect[3])

        def side_outward_direction(side):
            if side == "left":
                return (-1, 0)
            if side == "right":
                return (1, 0)
            if side == "top":
                return (0, -1)
            return (0, 1)

        def direction_to_entry_side(direction):
            if direction == (1, 0):
                return "left"
            if direction == (-1, 0):
                return "right"
            if direction == (0, -1):
                return "bottom"
            return "top"

        def generate_stage(stage_index, anchor, direction):
            stage_regions = []
            stage_floor = []

            if stage_index in arena_indices:
                arena_width = random.randint(820, 1160)
                arena_height = random.randint(700, 980)
                entry_side = direction_to_entry_side(direction)

                if entry_side == "bottom":
                    arena_rect = normalize_rect(
                        anchor[0] - arena_width / 2,
                        anchor[1] - arena_height,
                        anchor[0] + arena_width / 2,
                        anchor[1]
                    )
                elif entry_side == "top":
                    arena_rect = normalize_rect(
                        anchor[0] - arena_width / 2,
                        anchor[1],
                        anchor[0] + arena_width / 2,
                        anchor[1] + arena_height
                    )
                elif entry_side == "left":
                    arena_rect = normalize_rect(
                        anchor[0],
                        anchor[1] - arena_height / 2,
                        anchor[0] + arena_width,
                        anchor[1] + arena_height / 2
                    )
                else:
                    arena_rect = normalize_rect(
                        anchor[0] - arena_width,
                        anchor[1] - arena_height / 2,
                        anchor[0],
                        anchor[1] + arena_height / 2
                    )

                add_stage_floor(
                    arena_rect,
                    stage_index
                )

                self.arena_rects.append({
                    "rect": arena_rect,
                    "stage": stage_index
                })

                stage_regions.append(arena_rect)
                stage_floor.append(arena_rect)

                exit_sides = [
                    "left",
                    "right",
                    "top",
                    "bottom"
                ]

                exit_sides.remove(entry_side)

                # The final two stages before a checkpoint may travel upward
                # or sideways, but must never lead downward.
                if (
                    stage_index % STAGES_PER_CHECKPOINT
                    in (
                        STAGES_PER_CHECKPOINT - 2,
                        STAGES_PER_CHECKPOINT - 1
                    )
                    and "bottom" in exit_sides
                ):
                    exit_sides.remove("bottom")

                exit_side = random.choice(exit_sides)

                anchor = side_center(
                    arena_rect,
                    exit_side
                )

                direction = side_outward_direction(
                    exit_side
                )

                connector_rect, anchor = add_path_segment(
                    anchor,
                    direction,
                    random.randint(
                        int(path_width * 0.9),
                        int(path_width * 1.35)
                    ),
                    stage_index
                )

                stage_regions.append(connector_rect)
                stage_floor.append(connector_rect)

                stage_type = "arena"
                enemy_count = 5

            else:
                main_rect, anchor = add_path_segment(
                    anchor,
                    direction,
                    random.randint(620, 900),
                    stage_index
                )

                stage_regions.append(main_rect)
                stage_floor.append(main_rect)

                if random.random() < 0.28:
                    half_path = path_width / 2

                    corner = normalize_rect(
                        anchor[0] - half_path,
                        anchor[1] - half_path,
                        anchor[0] + half_path,
                        anchor[1] + half_path
                    )

                    add_stage_floor(
                        corner,
                        stage_index
                    )

                    stage_floor.append(corner)

                    if direction[1] != 0:
                        direction = random.choice([
                            (-1, 0),
                            (1, 0)
                        ])
                    else:
                        direction = (0, -1)

                    turn_rect, anchor = add_path_segment(
                        anchor,
                        direction,
                        random.randint(
                            int(path_width * 1.35),
                            int(path_width * 2.0)
                        ),
                        stage_index
                    )

                    stage_regions.append(turn_rect)
                    stage_floor.append(turn_rect)

                stage_type = "path"
                enemy_count = NORMAL_STAGE_ENEMIES

            stage = {
                "index": stage_index,
                "type": stage_type,
                "regions": stage_regions,
                "floor_rects": stage_floor,
                "enemy_count": enemy_count,
                "end_anchor": anchor,
                "end_direction": direction,
                "unloaded": False
            }

            self.stage_definitions.append(stage)

            return anchor, direction

        def force_upward(anchor, direction, owner):
            if direction == (0, -1):
                return anchor, direction

            half_path = path_width / 2

            corner = normalize_rect(
                anchor[0] - half_path,
                anchor[1] - half_path,
                anchor[0] + half_path,
                anchor[1] + half_path
            )

            self.add_floor_rect(
                corner,
                owner=owner
            )

            return anchor, (0, -1)

        def generate_checkpoint(checkpoint_index, anchor, direction, required_stages):
            anchor, direction = force_upward(
                anchor,
                direction,
                owner=f"checkpoint_{checkpoint_index}"
            )

            approach_rect, anchor = corridor_from_anchor(
                anchor[0],
                anchor[1],
                direction,
                360,
                path_width
            )

            self.add_floor_rect(
                approach_rect,
                owner=f"checkpoint_{checkpoint_index}"
            )

            self.path_segments.append({
                "rect": approach_rect,
                "direction": direction,
                "stage": f"checkpoint_{checkpoint_index}"
            })

            checkpoint_length = 1050.0

            checkpoint_rect, checkpoint_end = corridor_from_anchor(
                anchor[0],
                anchor[1],
                (0, -1),
                checkpoint_length,
                path_width
            )

            self.add_floor_rect(
                checkpoint_rect,
                owner=f"checkpoint_{checkpoint_index}"
            )

            self.path_segments.append({
                "rect": checkpoint_rect,
                "direction": (0, -1),
                "stage": f"checkpoint_{checkpoint_index}"
            })

            stripe_depth = 42.0

            stripe_rect = normalize_rect(
                checkpoint_rect[0] + 10,
                checkpoint_rect[3] - stripe_depth - 28,
                checkpoint_rect[2] - 10,
                checkpoint_rect[3] - 28
            )

            blocker_depth = 105.0
            blocker_y1 = checkpoint_rect[1] + 75
            blocker_y2 = blocker_y1 + blocker_depth

            blocker_rect = normalize_rect(
                checkpoint_rect[0] + 8,
                blocker_y1,
                checkpoint_rect[2] - 8,
                blocker_y2
            )

            blue_gap = 34.0
            blue_height = 165.0

            blue_rect = normalize_rect(
                checkpoint_rect[0] + 18,
                blocker_y2 + blue_gap,
                checkpoint_rect[2] - 18,
                blocker_y2 + blue_gap + blue_height
            )

            checkpoint = {
                "index": checkpoint_index,
                "required_stages": list(required_stages),
                "path_rect": checkpoint_rect,
                "blue_rect": blue_rect,
                "stripe_rect": stripe_rect,
                "blocker_rect": blocker_rect,
                "active": checkpoint_index == 0,
                "unlocked": False,
                "activated_next_batch": False,
                "visuals": None
            }

            self.checkpoints.append(checkpoint)

            return checkpoint_end, (0, -1)

        # --------------------------------------------------------
        # First five combat stages.
        # --------------------------------------------------------
        for stage_index in range(STAGES_PER_CHECKPOINT):
            current_anchor, current_dir = generate_stage(
                stage_index,
                current_anchor,
                current_dir
            )

            if (
                stage_index % STAGES_PER_CHECKPOINT
                >= STAGES_PER_CHECKPOINT - 3
                and current_dir == (0, 1)
            ):
                current_anchor, current_dir = force_upward(
                    current_anchor,
                    current_dir,
                    owner=stage_index
                )
            elif (
                current_dir[1] == 0
                and random.random() < 0.55
            ):
                current_anchor, current_dir = force_upward(
                    current_anchor,
                    current_dir,
                    owner=stage_index
                )

        current_anchor, current_dir = generate_checkpoint(
            0,
            current_anchor,
            current_dir,
            required_stages=range(0, STAGES_PER_CHECKPOINT)
        )

        # TEST MODE: the ending is generated alongside loop 1 and connected
        # to checkpoint 0. For the normal three-loop game, set the test flag
        # to False and use the third-loop branch below.
        if ENDING_TEST_FIRST_LOOP:
            self.build_ending_area(self.checkpoints[-1])
            self.generate_pathside_city()
            self.generate_floor_decorations()
            return

        # --------------------------------------------------------
        # Stage 5 is the first enemy-free preview beyond checkpoint 0.
        # Stages 6-9 are also generated ahead of time but receive no enemies
        # until checkpoint 0 is activated.
        # --------------------------------------------------------
        for stage_index in range(STAGES_PER_CHECKPOINT, 2 * STAGES_PER_CHECKPOINT):
            current_anchor, current_dir = generate_stage(
                stage_index,
                current_anchor,
                current_dir
            )

            if (
                stage_index % STAGES_PER_CHECKPOINT
                >= STAGES_PER_CHECKPOINT - 3
                and current_dir == (0, 1)
            ):
                current_anchor, current_dir = force_upward(
                    current_anchor,
                    current_dir,
                    owner=stage_index
                )
            elif (
                current_dir[1] == 0
                and random.random() < 0.55
            ):
                current_anchor, current_dir = force_upward(
                    current_anchor,
                    current_dir,
                    owner=stage_index
                )

        current_anchor, current_dir = generate_checkpoint(
            1,
            current_anchor,
            current_dir,
            required_stages=range(STAGES_PER_CHECKPOINT, 2 * STAGES_PER_CHECKPOINT)
        )

        # Final preview stage after the second checkpoint; intentionally
        # contains no enemies.
        current_anchor, current_dir = generate_stage(
            2 * STAGES_PER_CHECKPOINT,
            current_anchor,
            current_dir
        )

        # --------------------------------------------------------
        # STREAMING BOUNDARY
        # --------------------------------------------------------
        # First preview stage stays visible immediately after checkpoint 0 with no enemy.
        # Stages 6-10 and checkpoint 1 are removed from the active world for
        # now and restored only when checkpoint 0 is actually cleared.
        hidden_floor = []
        visible_floor = []
        visible_owners = []

        for rect, owner in zip(
            self.floor_rects,
            self.floor_owners
        ):
            hide = (
                (
                    isinstance(owner, int)
                    and owner >= STAGES_PER_CHECKPOINT + 1
                )
                or owner == "checkpoint_1"
            )

            if hide:
                hidden_floor.append(
                    (rect, owner)
                )
            else:
                visible_floor.append(rect)
                visible_owners.append(owner)

        self.future_floor_data = hidden_floor
        self.floor_rects = visible_floor
        self.floor_owners = visible_owners

        self.future_path_segments = [
            segment
            for segment in self.path_segments
            if (
                (
                    isinstance(
                        segment.get("stage"),
                        int
                    )
                    and segment.get("stage") >= STAGES_PER_CHECKPOINT + 1
                )
                or segment.get("stage") == "checkpoint_1"
            )
        ]

        self.path_segments = [
            segment
            for segment in self.path_segments
            if segment not in self.future_path_segments
        ]

        self.future_arena_rects = [
            arena
            for arena in self.arena_rects
            if arena.get("stage", -1) >= STAGES_PER_CHECKPOINT + 1
        ]

        self.arena_rects = [
            arena
            for arena in self.arena_rects
            if arena not in self.future_arena_rects
        ]

        # Initial enemies only belong to stages 0-4.
        self.generate_pathside_city()
        self.generate_floor_decorations()


    def add_tutorial_rooms(self):
        """Room 1 plaza and one connected combat room with a dead-end spur."""
        half_width = self.generated_path_width / 2.0
        w = self.generated_path_width
        room1_plaza_half = w * 2.55

        # Main Room 1 and Room 2 corridors use exactly the same width as
        # normal generated paths. The spur branches near the NORTH end of the
        # room, runs right, then turns SOUTH into its own dead-end pocket.
        main_path = (-half_width, 280, half_width, 1790)
        # Room 2 meets the generated entrance at y=280 with the same width;
        # no wider overlapping transition floor is needed.
        spur_top = 590
        spur_right = half_width + w * 1.9
        side_path = (half_width - 8, spur_top, spur_right, spur_top + w)
        dead_end = (spur_right - w, spur_top, spur_right, 1400)
        self.tutorial_rooms = [
            (-half_width, 1790, half_width, 1985),
            (-room1_plaza_half, 1985, room1_plaza_half, 2320),
            main_path, side_path, dead_end,
        ]
        room1_corridor = (-half_width, 1790, half_width, 1985)
        room1_plaza = (-room1_plaza_half, 1985, room1_plaza_half, 2320)

        for rect in (room1_corridor, room1_plaza):
            self.add_floor_rect(rect, owner="tutorial_1")
            self.path_segments.append({"rect": rect, "direction": (0, -1), "stage": "tutorial_1"})
        for rect, direction in ((main_path, (0, -1)), (side_path, (1, 0)),
                                (dead_end, (0, 1))):
            self.add_floor_rect(rect, owner="tutorial_2")
            self.path_segments.append({"rect": rect, "direction": direction, "stage": "tutorial_2"})

        self.tutorial_enemy_region = (
            dead_end[0] + w * 0.2, dead_end[3] - 205,
            dead_end[2] - w * 0.2, dead_end[3] - 75,
        )

        self.tutorial_room1_play_half = w * 1.05
        barrier_inner = self.tutorial_room1_play_half
        barrier_outer = barrier_inner + w * 0.32
        self.tutorial_room1_blockers = [
            (-barrier_outer, 1985, -barrier_inner, 2320),
            (barrier_inner, 1985, barrier_outer, 2320),
        ]

        self.player_x, self.player_y = 0.0, 2125.0
        self.tutorial_active = True
        self.active_enemy_stage_ids = {-2}

        blue_half = half_width - 25
        blocker_half = half_width - 9
        self.checkpoints.insert(0, {
            "index": -1,
            "required_stages": [-2],
            "path_rect": main_path,
            "blue_rect": (-blue_half, 475, blue_half, 650),
            # Place the post-combat one-way stripe at the entrance to Room 2.
            "stripe_rect": (-blocker_half, 1744, blocker_half, 1786),
            "blocker_rect": (-blocker_half, 316, blocker_half, 420),
            "active": True,
            "unlocked": False,
            "activated_next_batch": False,
            "visuals": None,
            "tutorial": True,
        })

        self.building_rects.clear()
        self.floor_decorations.clear()
        self.generate_pathside_city()
        self.generate_floor_decorations()

    def create_tutorial_scenery(self):
        """Create detailed roadside car, lane markings and rubble in world units."""
        if not getattr(self, "tutorial_active", False):
            return
        layer = "scenery"

        def record_item(item, kind, geometry):
            self.tutorial_world_items.append((item, kind, geometry))
            if layer == "road":
                self.tutorial_road_items.append(item)
            elif layer == "car":
                self.tutorial_car_items.append(item)

        def rect(x1,y1,x2,y2,color, outline="", width=1):
            item=self.canvas.create_rectangle(-999,-999,-998,-998,fill=color,
                                               outline=outline,width=width)
            record_item(item,"rect",(x1,y1,x2,y2))
        def poly(points,color,outline=""):
            item=self.canvas.create_polygon(-999,-999,-998,-998,fill=color,
                                              outline=outline)
            record_item(item,"poly",points)
        # Wider main sidewalk, bounded by north-side buildings and rubble.
        w = self.generated_path_width
        half_path = w / 2.0
        plaza_half = w * 2.55
        road_half = w * 3.05

        # Room 1/2 buildings are generated as ordinary city blocks, so they
        # receive the same raised roof, lighting, parallax and fog treatment.

        # Checkpoint-style rubble piles across both lateral exits. The actual
        # collision boxes are exactly the ones used by player walkability.
        slab_specs = [
            (-0.20, -0.20, 0.90, 0.49, -18),
            ( 0.19, -0.05, 0.85, 0.50,  17),
            (-0.11,  0.18, 0.94, 0.46,  28),
            ( 0.14,  0.31, 0.72, 0.36,  -9),
        ]
        for bx1, by1, bx2, by2 in self.tutorial_room1_blockers:
            cx, cy = (bx1 + bx2) / 2, (by1 + by2) / 2
            bw, bh = bx2 - bx1, by2 - by1
            for ox, oy, sw, sh, angle in slab_specs:
                angle = math.radians(angle)
                co, si = math.cos(angle), math.sin(angle)
                mx, my = cx + ox * bw * 0.35, cy + oy * bh
                hw, hh = bw * sw * 0.58, bh * sh * 0.5
                corners = []
                for lx, ly in ((-hw,-hh),(hw,-hh),(hw,hh),(-hw,hh)):
                    corners.append((mx + lx*co - ly*si,
                                    my + lx*si + ly*co))
                poly(corners, "#303030", "#050505")

        # Wider street: the car sits one quarter of the way from the
        # near (upper) curb rather than at the road's halfway point.
        layer = "road"
        road_top, road_bottom = 2310, 2790
        rect(-road_half, road_top, road_half, road_bottom, "#343434")
        rect(-road_half, road_top, road_half, road_top + 8, "#272727")
        for cx in range(-960, 961, 320):
            rect(cx - 90, 2550, cx + 90, 2564, "#efefef")

        # Center horizontally on the path; position vertically at 25% of
        # the road depth, measured from the upper (spawn-side) curb.
        # All car parts continue to use this same center.
        layer = "car"
        car_cx = 0.0
        car_cy = road_top + (road_bottom - road_top) * 0.25
        car_length, car_width = 372.0, 156.0
        car_left = car_cx - car_length / 2.0
        car_right = car_cx + car_length / 2.0
        car_top = car_cy - car_width / 2.0
        car_bottom = car_cy + car_width / 2.0

        def car_rect(center_x, center_y, width, height, color):
            """Draw an axis-aligned car part using its true geometric center."""
            rect(center_x - width / 2.0, center_y - height / 2.0,
                 center_x + width / 2.0, center_y + height / 2.0, color)

        car_rect(car_cx, car_cy, car_length, car_width, "#8b8b8b")

        # Dark-gray roof section: slightly left of the *car's* center.
        panel_cx = car_cx - 12.0
        panel_cy = car_cy
        panel_width, panel_height = 122.0, 136.0
        car_rect(panel_cx, panel_cy, panel_width, panel_height, "#565656")

        # Red / black / blue squares touch edge-to-edge. Their overall stack
        # is centered inside the dark-gray panel, not offset separately.
        lamp_size = 28.0
        lamp_cx = panel_cx
        for index, color in enumerate(("#ff2020", "#000000", "#12aaf0")):
            lamp_cy = panel_cy + (index - 1) * lamp_size
            car_rect(lamp_cx, lamp_cy, lamp_size, lamp_size, color)

        # Glass is centered vertically, right of the panel, but kept within
        # the actual body bounds with a margin on all sides.
        window_width, window_height = 60.0, 124.0
        window_cx = panel_cx + panel_width / 2.0 + 7.0 + window_width / 2.0
        window_cx = min(window_cx, car_right - 26.0 - window_width / 2.0)
        car_rect(window_cx, car_cy, window_width, window_height, "#95c8da")

        # Identical headlights, mirrored top-to-bottom near front corners.
        light_width, light_height = 16.0, 48.0
        front_light_cx = car_right - light_width / 2.0
        for side in (-1, 1):
            car_rect(front_light_cx, car_cy + side * 42.0,
                     light_width, light_height, "#f6ea00")

        # Same centering/mirroring for the two red taillights.
        rear_light_width, rear_light_height = 24.0, 26.0
        rear_light_cx = car_left + rear_light_width / 2.0
        for side in (-1, 1):
            car_rect(rear_light_cx, car_cy + side * 43.0,
                     rear_light_width, rear_light_height, "#ff2020")

        # Matching diagonal mirror fins, mirrored around the car centerline.
        fin_cx = panel_cx + panel_width / 2.0 + 4.0
        for side in (-1, 1):
            edge_y = car_cy + side * car_width / 2.0
            poly([(fin_cx - 8, edge_y),
                  (fin_cx - 29, edge_y + side * 18),
                  (fin_cx + 8, edge_y)], "#8b8b8b")

        layer = "scenery"
        # The opposite decorative sidewalk exactly matches the path grey.
        opposite_sidewalk_bottom = road_bottom + 195
        rect(-road_half, road_bottom, road_half,
             opposite_sidewalk_bottom, MAP_FLOOR_COLOR)

    def update_tutorial_scenery(self):
        for item,kind,geometry in self.tutorial_world_items:
            if kind == "rect":
                x1,y1,x2,y2=geometry
                a,b=self.world_to_screen(x1,y1)
                c,d=self.world_to_screen(x2,y2)
                self.canvas.coords(item,a,b,c,d)
            else:
                coords=[]
                for x,y in geometry:
                    sx,sy=self.world_to_screen(x,y)
                    coords.extend((sx,sy))
                self.canvas.coords(item,*coords)

    def create_tutorial_control_icons(self):
        """Create two independent, animated tutorial panels.

        Icon panels travel down from above; instructions rise from below.
        Keyboard/mouse key caps illuminate while the corresponding input is held.
        """
        u = self.ui_scale
        mid = self.main_size * 0.5
        top = max(32.0 * u, self.main_size * 0.075)
        stroke = max(2, round(3 * u))
        self.tutorial_key_buttons = {}
        self.tutorial_instruction_items = {}
        self.tutorial_panel_progress = {1: 0.0, 2: 0.0}
        self.tutorial_panel_offsets = {1: 0.0, 2: 0.0}
        self.tutorial_panel_duration = 0.68
        self.tutorial_text_progress = {1: 0.0, 2: 0.0}
        self.tutorial_text_offsets = {1: 0.0, 2: 0.0}
        self.tutorial_text_origins = {}
        self.tutorial_icon_origin = {}

        def key(room, cx, cy, w, h, caption, action):
            rect = self.canvas.create_rectangle(
                cx-w/2, cy-h/2, cx+w/2, cy+h/2,
                fill='', outline='#bdbdbd', width=stroke, state='hidden')
            label = self.canvas.create_text(
                cx,cy,text=caption,fill='#bdbdbd',
                font=('Arial',max(18,int(27*u)),'normal'),state='hidden')
            self.tutorial_icon_items[room].extend((rect,label))
            self.tutorial_key_buttons.setdefault(action, []).append((rect,label))

        size=57*u
        spacing=68*u
        cy=top+size*0.5
        # First section: the usual centered WASD cluster.
        key(1,mid,cy,size,size,'W','w')
        for letter,position in (('A',-1),('S',0),('D',1)):
            key(1,mid+position*spacing,cy+spacing,size,size,letter,letter.lower())

        # Second section: keep WASD visible, but move the whole cluster
        # slightly left to make room for the mouse on its right.
        wasd_mid = mid-78*u
        key(2,wasd_mid,cy,size,size,'W','w')
        for letter,position in (('A',-1),('S',0),('D',1)):
            key(2,wasd_mid+position*spacing,cy+spacing,size,size,letter,letter.lower())

        # Spacebar is directly BELOW the second section's WASD keys.
        space_y=cy+spacing+65*u
        key(2,wasd_mid,space_y,3*size+2*11*u,44*u,'','space')
        label=self.canvas.create_text(wasd_mid,space_y,
             text='SPACE',fill='#bdbdbd',
             font=('Arial',max(13,int(18*u)),'bold'),state='hidden')
        self.tutorial_icon_items[2].append(label)
        self.tutorial_space_caption = label

        mx,my=mid+125*u,top+89*u
        outer=self.canvas.create_oval(mx-39*u,my-58*u,mx+39*u,my+58*u,
            fill='',outline='#bdbdbd',width=max(3,int(5*u)),state='hidden')
        # Left mouse button is an independently fillable rounded upper-left
        # sector, drawn beneath the outline and dividers.
        # Fill the complete upper-left mouse button. A quarter-circle arc
        # leaves a triangular gap near the seam; trace the inset elliptical
        # shell and close along the horizontal/vertical button dividers.
        # Follow the upper-left inside of the oval from the top center
        # down to its horizontal button separator.  The arc ends where
        # y == my - 6*u, and the final straight edge follows that divider.
        mouse_left_points = [mx, my-53*u]
        ending_angle = math.pi - math.asin(6.0 / 53.0)
        for step in range(1, 41):
            angle = math.pi / 2 + (ending_angle - math.pi / 2) * step / 40
            mouse_left_points.extend((mx + 35*u*math.cos(angle),
                                      my - 53*u*math.sin(angle)))
        mouse_left_points.extend((mx, my-6*u))
        mouse_left=self.canvas.create_polygon(*mouse_left_points,
            fill='',outline='',state='hidden')
        seam=self.canvas.create_line(mx-37*u,my-6*u,mx+37*u,my-6*u,
            fill='#bdbdbd',width=stroke,state='hidden')
        divider=self.canvas.create_line(mx,my-54*u,mx,my-6*u,
            fill='#bdbdbd',width=stroke,state='hidden')
        wheel=self.canvas.create_oval(mx-5*u,my-40*u,mx+5*u,my-22*u,
            fill='#bdbdbd',outline='',stipple='gray50',state='hidden')
        self.tutorial_icon_items[2].extend((outer,mouse_left,seam,divider,wheel))
        self.tutorial_mouse_left_button = mouse_left

        for room in (1,2):
            # Room 1 text sits below WASD, Room 2 text sits below its spacebar.
            # Both panels animate in from above rather than from screen bottom.
            text_y = top + (165 if room == 1 else 236) * u
            text=self.canvas.create_text(mid,text_y,text='',anchor='center',
                justify='center',fill='#e7e7e7',
                font=('Arial',max(16,int(24*u)),'bold'),state='hidden')
            self.tutorial_instruction_items[room]=text
            self.tutorial_text_origins[room]=text_y
            self.tutorial_icon_origin[room]=top
            initial_y=-(top+285*u)
            self.canvas.move(text,0,initial_y)
            self.tutorial_text_offsets[room]=initial_y
            # Start icon panels fully above the top edge, including the mouse.
            for item in self.tutorial_icon_items[room]:
                self.canvas.move(item,0,initial_y)
            self.tutorial_panel_offsets[room]=initial_y

    def update_tutorial_text(self):
        if not hasattr(self,'tutorial_panel_progress'):
            return
        if (not getattr(self,'tutorial_active',False) or self.current_level!=1
                or self.in_menu or getattr(self,'tutorial_unloaded',False)):
            desired=None
        elif self.player_y>=1790:
            desired=1
        else:
            desired=2
        self.tutorial_text_room=desired
        self.canvas.itemconfigure(self.tutorial_text,text='',state='hidden')
        dt=min(0.06,max(0.0,getattr(self,'frame_dt',0.0)))
        duration=self.tutorial_panel_duration
        ease=lambda v: v*v*(3.0-2.0*v)
        top=max(32.0*self.ui_scale,self.main_size*0.075)
        above=-(top+285*self.ui_scale)
        for room in (1,2):
            target=1.0 if room==desired else 0.0
            current=self.tutorial_panel_progress[room]
            if current<target: current=min(target,current+dt/duration)
            elif current>target: current=max(target,current-dt/duration)
            self.tutorial_panel_progress[room]=current
            smooth=ease(current)
            target_offset=above*(1.0-smooth)
            delta=target_offset-self.tutorial_panel_offsets[room]
            if abs(delta)>0.0001:
                for item in self.tutorial_icon_items[room]:
                    self.canvas.move(item,0,delta)
            self.tutorial_panel_offsets[room]=target_offset
            # Text stays directly below its icons, sliding in from above.
            text_target_offset=above*(1.0-smooth)
            text_delta=text_target_offset-self.tutorial_text_offsets[room]
            if abs(text_delta)>0.0001:
                self.canvas.move(self.tutorial_instruction_items[room],0,text_delta)
            self.tutorial_text_offsets[room]=text_target_offset
            visible=current>0.0001
            for item in self.tutorial_icon_items[room]:
                self.canvas.itemconfigure(item,state='normal' if visible else 'hidden')
            item=self.tutorial_instruction_items[room]
            self.canvas.itemconfigure(item,
                text=self.tr('tutorial_move' if room==1 else 'tutorial_shoot_dodge'),
                state='normal' if visible else 'hidden')

        # A held key fills white; when released it returns to outlined style.
        pressed=set(getattr(self,'keys_down',set()))
        pressed.update(k for k,alias in [('w','up'),('a','left'),('s','down'),('d','right')]
                       if alias in pressed)
        if getattr(self,'tutorial_space_held',False):
            pressed.add('space')
        for action,buttons in self.tutorial_key_buttons.items():
            down=action in pressed
            for rect,label in buttons:
                self.canvas.itemconfigure(rect,fill='#f2f2f2' if down else '',
                                          outline='#ffffff' if down else '#bdbdbd')
                self.canvas.itemconfigure(label,fill='#777777' if down else '#bdbdbd')
        self.canvas.itemconfigure(self.tutorial_space_caption,
            fill='#ffffff' if getattr(self,'tutorial_space_held',False) else '#bdbdbd')
        self.canvas.itemconfigure(self.tutorial_mouse_left_button,
            fill='#f2f2f2' if self.mouse_held else '')

    def update_level1_tutorial_guidance(self):
        """Level 1 only: guide the player to the tutorial enemy with green arrows."""
        second_room = (self.current_level == 1
                       and getattr(self, 'tutorial_active', False)
                       and not getattr(self, 'tutorial_unloaded', False)
                       and self.player_y < 1790
                       and not getattr(self, 'in_menu', True)
                       and self.death_phase is None)
        target = next((e for e in self.enemies
                       if e.get('stage') == -2 and e.get('alive', False)), None) if second_room else None
        visible = target is not None
        self.canvas.itemconfigure(self.tutorial_enemy_goal_text,
            text=self.tr('tutorial_enemy_goal'),
            state='normal' if visible else 'hidden')
        if not visible:
            for item in self.tutorial_enemy_arrows:
                self.canvas.itemconfigure(item, state='hidden')
            return

        u = self.ui_scale
        self.canvas.coords(self.tutorial_enemy_goal_text,
            self.main_size * 0.5,
            self.main_size - max(67*u, self.main_size*0.09))
        sx, sy = self.world_to_screen(self.player_x, self.player_y)
        tx, ty = self.world_to_screen(target['x'], target['y'])
        dx, dy = tx-sx, ty-sy
        length = math.hypot(dx, dy)
        start = max(62*u, self.player_radius*1.65)
        # Remain on the HUD even when the enemy is outside the visible fog.
        end = min(length-48*u, self.main_size*0.47)
        if end <= start + 26*u:
            for item in self.tutorial_enemy_arrows:
                self.canvas.itemconfigure(item, state='hidden')
            return
        ux, uy = dx/length, dy/length
        vx, vy = -uy, ux
        count = min(len(self.tutorial_enemy_arrows),
                    max(1, int((end-start)/(87*u)) + 1))
        spacing = (end-start)/count
        for index, item in enumerate(self.tutorial_enemy_arrows):
            if index >= count:
                self.canvas.itemconfigure(item, state='hidden')
                continue
            distance = start + (index+0.35)*spacing
            cx, cy = sx+ux*distance, sy+uy*distance
            arrow_length = 52*u
            arrow_width = 36*u
            self.canvas.coords(item,
                cx+ux*arrow_length*0.6, cy+uy*arrow_length*0.6,
                cx-ux*arrow_length*0.4+vx*arrow_width*0.5,
                cy-uy*arrow_length*0.4+vy*arrow_width*0.5,
                cx-ux*arrow_length*0.4-vx*arrow_width*0.5,
                cy-uy*arrow_length*0.4-vy*arrow_width*0.5)
            self.canvas.itemconfigure(item, state='normal')
        # Arrows and objective must be clearly visible above the player fog.
        for item in self.tutorial_enemy_arrows:
            self.canvas.tag_raise(item)
        self.canvas.tag_raise(self.tutorial_enemy_goal_text)

    def unload_tutorial_after_checkpoint(self):
        """Discard the tutorial alongside stages 0-4 at checkpoint zero."""
        if self.tutorial_unloaded:
            return
        tutorial_checkpoint = next(
            (cp for cp in self.checkpoints if cp.get("tutorial")), None
        )
        # Do not unload on crossing the tutorial checkpoint itself. Wait
        # until the first generated five-stage batch is cleared instead.
        first_checkpoint = next((cp for cp in self.checkpoints
                                 if cp["index"] == 0), None)
        if (tutorial_checkpoint is None or not tutorial_checkpoint["unlocked"]
                or first_checkpoint is None
                or not first_checkpoint.get("activated_next_batch", False)):
            return

        self.tutorial_unloaded = True
        for item, _, _ in self.tutorial_world_items:
            self.canvas.delete(item)
        self.tutorial_world_items.clear()
        self.tutorial_road_items.clear()
        self.tutorial_car_items.clear()
        self.tutorial_rooms = []
        self.tutorial_room1_blockers = []

        # Remove starting floor geometry, including the dead-end branch.
        floors = [(rect, owner) for rect, owner in zip(
            self.floor_rects, self.floor_owners
        ) if owner not in ("tutorial_1", "tutorial_2")]
        self.floor_rects = [rect for rect, _ in floors]
        self.floor_owners = [owner for _, owner in floors]
        self.path_segments = [seg for seg in self.path_segments
                              if seg.get("stage") not in ("tutorial_1", "tutorial_2")]

        for enemy, shape in list(zip(self.enemies, self.enemy_shapes)):
            if enemy.get("stage") == -2:
                if isinstance(shape, (list, tuple)):
                    for item in shape:
                        if isinstance(item, int):
                            self.canvas.delete(item)
        # Keep the tutorial checkpoint visuals in place until they are
        # naturally out of sight; they no longer have any attached room floors.
        self.rebuild_world_visuals()

    def get_stage_definition(self, stage_index):
        for stage in self.stage_definitions:
            if stage["index"] == stage_index:
                return stage

        return None

    def append_stream_stage(
        self,
        stage_index,
        anchor,
        direction
    ):
        """
        Append one new stage to the current end of the world.

        Future loops use the same normal/arena rules as the initial map.
        """
        path_width = self.generated_path_width
        stage_regions = []
        stage_floor = []

        def add_stage_rect(rect):
            self.add_floor_rect(
                rect,
                owner=stage_index
            )
            stage_floor.append(rect)

        def add_path(
            start_anchor,
            path_direction,
            length
        ):
            rect, next_anchor = corridor_from_anchor(
                start_anchor[0],
                start_anchor[1],
                path_direction,
                length,
                path_width
            )

            add_stage_rect(rect)

            self.path_segments.append({
                "rect": rect,
                "direction": path_direction,
                "stage": stage_index
            })

            stage_regions.append(rect)

            return next_anchor

        stage_position = (
            stage_index
            % STAGES_PER_CHECKPOINT
        )

        # The final two stages before a checkpoint cannot begin by leading
        # downward. If the previous stage ended downward, insert a connected
        # turn and redirect upward first.
        if (
            stage_position
            in (
                STAGES_PER_CHECKPOINT - 2,
                STAGES_PER_CHECKPOINT - 1
            )
            and direction == (0, 1)
        ):
            half_path = path_width / 2

            corner = normalize_rect(
                anchor[0] - half_path,
                anchor[1] - half_path,
                anchor[0] + half_path,
                anchor[1] + half_path
            )

            add_stage_rect(
                corner
            )

            direction = (0, -1)

        # Arenas are allowed in every stage, including directly before a
        # checkpoint.
        is_arena = random.random() < 0.24

        if is_arena:
            arena_width = random.randint(
                820,
                1160
            )

            arena_height = random.randint(
                700,
                980
            )

            if direction == (1, 0):
                entry_side = "left"
            elif direction == (-1, 0):
                entry_side = "right"
            elif direction == (0, -1):
                entry_side = "bottom"
            else:
                entry_side = "top"

            if entry_side == "bottom":
                arena_rect = normalize_rect(
                    anchor[0] - arena_width / 2,
                    anchor[1] - arena_height,
                    anchor[0] + arena_width / 2,
                    anchor[1]
                )
            elif entry_side == "top":
                arena_rect = normalize_rect(
                    anchor[0] - arena_width / 2,
                    anchor[1],
                    anchor[0] + arena_width / 2,
                    anchor[1] + arena_height
                )
            elif entry_side == "left":
                arena_rect = normalize_rect(
                    anchor[0],
                    anchor[1] - arena_height / 2,
                    anchor[0] + arena_width,
                    anchor[1] + arena_height / 2
                )
            else:
                arena_rect = normalize_rect(
                    anchor[0] - arena_width,
                    anchor[1] - arena_height / 2,
                    anchor[0],
                    anchor[1] + arena_height / 2
                )

            add_stage_rect(
                arena_rect
            )

            self.arena_rects.append({
                "rect": arena_rect,
                "stage": stage_index
            })

            stage_regions.append(
                arena_rect
            )

            exit_sides = [
                "left",
                "right",
                "top",
                "bottom"
            ]

            exit_sides.remove(
                entry_side
            )

            if (
                stage_index % STAGES_PER_CHECKPOINT
                in (
                    STAGES_PER_CHECKPOINT - 2,
                    STAGES_PER_CHECKPOINT - 1
                )
                and "bottom" in exit_sides
            ):
                exit_sides.remove(
                    "bottom"
                )

            exit_side = random.choice(
                exit_sides
            )

            cx, cy = rect_center(
                arena_rect
            )

            if exit_side == "left":
                anchor = (arena_rect[0], cy)
                direction = (-1, 0)
            elif exit_side == "right":
                anchor = (arena_rect[2], cy)
                direction = (1, 0)
            elif exit_side == "top":
                anchor = (cx, arena_rect[1])
                direction = (0, -1)
            else:
                anchor = (cx, arena_rect[3])
                direction = (0, 1)

            anchor = add_path(
                anchor,
                direction,
                random.randint(
                    int(path_width * 0.9),
                    int(path_width * 1.35)
                )
            )

            stage_type = "arena"
            enemy_count = 5

        else:
            anchor = add_path(
                anchor,
                direction,
                random.randint(
                    620,
                    900
                )
            )

            if random.random() < 0.28:
                half_path = path_width / 2

                corner = normalize_rect(
                    anchor[0] - half_path,
                    anchor[1] - half_path,
                    anchor[0] + half_path,
                    anchor[1] + half_path
                )

                add_stage_rect(
                    corner
                )

                if direction[1] != 0:
                    direction = random.choice([
                        (-1, 0),
                        (1, 0)
                    ])
                else:
                    direction = (0, -1)

                anchor = add_path(
                    anchor,
                    direction,
                    random.randint(
                        int(path_width * 1.35),
                        int(path_width * 2.0)
                    )
                )

            stage_type = "path"
            enemy_count = NORMAL_STAGE_ENEMIES

        if (
            stage_position
            >= STAGES_PER_CHECKPOINT - 3
            and direction == (0, 1)
        ):
            half_path = path_width / 2

            corner = normalize_rect(
                anchor[0] - half_path,
                anchor[1] - half_path,
                anchor[0] + half_path,
                anchor[1] + half_path
            )

            add_stage_rect(
                corner
            )

            direction = (0, -1)

        stage = {
            "index": stage_index,
            "type": stage_type,
            "regions": stage_regions,
            "floor_rects": stage_floor,
            "enemy_count": enemy_count,
            "end_anchor": anchor,
            "end_direction": direction,
            "unloaded": False
        }

        self.stage_definitions.append(
            stage
        )

        return anchor, direction

    def append_stream_checkpoint(
        self,
        checkpoint_index,
        anchor,
        direction,
        required_stages
    ):
        """Append one checkpoint and return the anchor after it."""
        path_width = self.generated_path_width
        owner = f"checkpoint_{checkpoint_index}"

        if direction != (0, -1):
            half_path = path_width / 2

            corner = normalize_rect(
                anchor[0] - half_path,
                anchor[1] - half_path,
                anchor[0] + half_path,
                anchor[1] + half_path
            )

            self.add_floor_rect(
                corner,
                owner=owner
            )

            direction = (0, -1)

        approach_rect, anchor = corridor_from_anchor(
            anchor[0],
            anchor[1],
            direction,
            360,
            path_width
        )

        self.add_floor_rect(
            approach_rect,
            owner=owner
        )

        self.path_segments.append({
            "rect": approach_rect,
            "direction": direction,
            "stage": owner
        })

        checkpoint_rect, checkpoint_end = corridor_from_anchor(
            anchor[0],
            anchor[1],
            (0, -1),
            1050.0,
            path_width
        )

        self.add_floor_rect(
            checkpoint_rect,
            owner=owner
        )

        self.path_segments.append({
            "rect": checkpoint_rect,
            "direction": (0, -1),
            "stage": owner
        })

        stripe_depth = 42.0

        stripe_rect = normalize_rect(
            checkpoint_rect[0] + 10,
            checkpoint_rect[3] - stripe_depth - 28,
            checkpoint_rect[2] - 10,
            checkpoint_rect[3] - 28
        )

        blocker_depth = 105.0
        blocker_y1 = checkpoint_rect[1] + 75
        blocker_y2 = blocker_y1 + blocker_depth

        blocker_rect = normalize_rect(
            checkpoint_rect[0] + 8,
            blocker_y1,
            checkpoint_rect[2] - 8,
            blocker_y2
        )

        blue_rect = normalize_rect(
            checkpoint_rect[0] + 18,
            blocker_y2 + 34.0,
            checkpoint_rect[2] - 18,
            blocker_y2 + 34.0 + 165.0
        )

        checkpoint = {
            "index": checkpoint_index,
            "required_stages": list(required_stages),
            "path_rect": checkpoint_rect,
            "blue_rect": blue_rect,
            "stripe_rect": stripe_rect,
            "blocker_rect": blocker_rect,
            "active": True,
            "unlocked": False,
            "activated_next_batch": False,
            "visuals": None
        }

        self.checkpoints.append(
            checkpoint
        )

        return checkpoint_end, (0, -1)

    def ensure_next_loop_generated(
        self,
        completed_checkpoint
    ):
        """
        Ensure the next five-stage section, its checkpoint, and one enemy-free
        preview stage after it exist.

        This is called every time a checkpoint is cleared, so generation can
        continue indefinitely.
        """
        next_start = (
            max(
                completed_checkpoint["required_stages"]
            )
            + 1
        )

        # The first stage after the checkpoint is already the preview stage.
        preview_stage = self.get_stage_definition(
            next_start
        )

        if preview_stage is None:
            raise RuntimeError(
                f"Missing preview stage {next_start}"
            )

        anchor = preview_stage["end_anchor"]
        direction = preview_stage["end_direction"]

        # Generate the remaining four combat stages if not already present.
        for stage_index in range(
            next_start + 1,
            next_start + STAGES_PER_CHECKPOINT
        ):
            existing = self.get_stage_definition(
                stage_index
            )

            if existing is not None:
                anchor = existing["end_anchor"]
                direction = existing["end_direction"]
                continue

            anchor, direction = self.append_stream_stage(
                stage_index,
                anchor,
                direction
            )

        next_checkpoint_index = (
            completed_checkpoint["index"]
            + 1
        )

        next_checkpoint = next(
            (
                checkpoint
                for checkpoint in self.checkpoints
                if checkpoint["index"]
                == next_checkpoint_index
            ),
            None
        )

        if next_checkpoint is None:
            anchor, direction = self.append_stream_checkpoint(
                next_checkpoint_index,
                anchor,
                direction,
                range(
                    next_start,
                    next_start + STAGES_PER_CHECKPOINT
                )
            )
        else:
            # If this checkpoint was initially generated but inactive, activate
            # it now and continue from its known end using the existing preview.
            next_checkpoint["active"] = True

            # Its preview stage may already exist.
            preview_after = self.get_stage_definition(
                next_start + STAGES_PER_CHECKPOINT
            )

            if preview_after is not None:
                self.create_checkpoint_visuals()
                return

            # Recover an anchor at the top edge of its corridor.
            cp_rect = next_checkpoint["path_rect"]
            anchor = (
                (cp_rect[0] + cp_rect[2]) / 2,
                cp_rect[1]
            )
            direction = (0, -1)

        # The third checkpoint opens directly into the ending area when
        # cleared, not into a fourth randomly generated stage.
        if next_checkpoint_index >= 3 and not self.endless_mode:
            ending_checkpoint = next(c for c in self.checkpoints if c["index"] == 3)
            self.build_ending_area(ending_checkpoint)
            self.create_ending_scenery()
            self.create_checkpoint_visuals()
            self.rebuild_world_visuals()
            return

        # Always create one enemy-free preview stage after the new checkpoint.
        preview_after_index = (
            next_start + STAGES_PER_CHECKPOINT
        )

        if self.get_stage_definition(
            preview_after_index
        ) is None:
            self.append_stream_stage(
                preview_after_index,
                anchor,
                direction
            )

        self.create_checkpoint_visuals()
        self.rebuild_world_visuals()

    def unload_completed_batch(
        self,
        completed_stage_ids
    ):
        """
        Remove the first four stages and all enemies/bodies from the completed
        five-stage batch. The fifth stage remains behind the checkpoint.
        """
        completed_stage_ids = list(
            completed_stage_ids
        )

        remove_geometry_ids = set(
            completed_stage_ids[:4]
        )

        remove_enemy_ids = set(
            completed_stage_ids
        )

        new_enemies = []
        new_shapes = []

        for enemy, shape_pair in zip(
            self.enemies,
            self.enemy_shapes
        ):
            if enemy.get("stage") in remove_enemy_ids:
                self.canvas.delete(
                    shape_pair[0]
                )
                self.canvas.delete(
                    shape_pair[1]
                )
                continue

            new_enemies.append(enemy)
            new_shapes.append(shape_pair)

        self.enemies = new_enemies
        self.enemy_shapes = new_shapes

        new_floor = []
        new_owners = []

        for rect, owner in zip(
            self.floor_rects,
            self.floor_owners
        ):
            if owner in remove_geometry_ids:
                continue

            new_floor.append(rect)
            new_owners.append(owner)

        self.floor_rects = new_floor
        self.floor_owners = new_owners

        self.path_segments = [
            segment
            for segment in self.path_segments
            if segment.get("stage")
            not in remove_geometry_ids
        ]

        self.arena_rects = [
            arena
            for arena in self.arena_rects
            if arena.get("stage")
            not in remove_geometry_ids
        ]

        for stage in self.stage_definitions:
            if stage["index"] in remove_geometry_ids:
                stage["unloaded"] = True

    def generate_floor_decorations(self):
        """Generate random cosmetic details on normal pathway floor."""
        self.floor_decorations.clear()

        for segment in self.path_segments:
            if segment.get("stage") == "tutorial_1":
                continue
            rect = segment["rect"]
            width = rect[2] - rect[0]
            height = rect[3] - rect[1]
            long_side = max(width, height)

            count = max(
                2,
                min(
                    7,
                    int(long_side / 150)
                )
            )

            margin = 28
            x_min = rect[0] + margin
            x_max = rect[2] - margin
            y_min = rect[1] + margin
            y_max = rect[3] - margin

            if x_min >= x_max or y_min >= y_max:
                continue

            for _ in range(count):
                cx = random.uniform(x_min, x_max)
                cy = random.uniform(y_min, y_max)

                decoration_type = random.choices(
                    ["crack", "patch", "mark"],
                    weights=[0.50, 0.32, 0.18],
                    k=1
                )[0]

                if decoration_type == "crack":
                    angle = random.uniform(0, math.tau)
                    length = random.uniform(24, 58)
                    bend = random.uniform(-0.65, 0.65)

                    x1 = cx - math.cos(angle) * length * 0.5
                    y1 = cy - math.sin(angle) * length * 0.5
                    mx = cx + math.cos(angle + bend) * length * 0.10
                    my = cy + math.sin(angle + bend) * length * 0.10
                    x2 = cx + math.cos(angle) * length * 0.5
                    y2 = cy + math.sin(angle) * length * 0.5

                    self.floor_decorations.append({
                        "type": "line",
                        "points": [(x1, y1), (mx, my), (x2, y2)],
                        "color": random.choice(["#747474", "#797979", "#707070"]),
                        "width": random.uniform(2.0, 4.0)
                    })

                elif decoration_type == "patch":
                    self.floor_decorations.append({
                        "type": "oval",
                        "cx": cx,
                        "cy": cy,
                        "rx": random.uniform(12, 34),
                        "ry": random.uniform(7, 22),
                        "color": random.choice(["#7d7d7d", "#828282", "#767676"])
                    })

                else:
                    horizontal = random.choice([True, False])
                    half_length = random.uniform(15, 34)
                    half_width = random.uniform(3, 7)

                    if horizontal:
                        decoration_rect = (
                            cx - half_length,
                            cy - half_width,
                            cx + half_length,
                            cy + half_width
                        )
                    else:
                        decoration_rect = (
                            cx - half_width,
                            cy - half_length,
                            cx + half_width,
                            cy + half_length
                        )

                    self.floor_decorations.append({
                        "type": "rect",
                        "rect": decoration_rect,
                        "color": random.choice(["#969696", "#9d9d9d", "#848484"])
                    })


    def generate_pathside_city(self):
        """
        Place buildings around exposed street and arena edges.

        This version follows the reference layout more closely:
          - long straight paths have buildings continuously along both sides
          - 90-degree corners leave only the road opening clear
          - arenas receive buildings around their outside perimeter
          - entrance/exit openings around arenas remain clear automatically
          - buildings never overlap roads, arenas, or other buildings
        """
        candidate_buildings = []

        road_clearance = 18
        building_depth_min = 220
        building_depth_max = 310

        preferred_frontage_min = 180
        preferred_frontage_max = 320
        minimum_fill_frontage = 70

        # A very small separation keeps neighboring buildings visually
        # distinct while still making each side look filled.
        building_gap = 6

        # Scan in small pieces so a road connection only removes the exact
        # portion of an arena/street edge that it actually occupies.
        scan_step = 18

        # Buildings are generated from path rectangles and arena rectangles.
        # Arena sides therefore receive the same city-block treatment as roads.
        source_rects = []

        for segment in self.path_segments:
            source_rects.append(
                segment["rect"]
            )

        for arena_entry in self.arena_rects:
            source_rects.append(
                arena_entry["rect"]
            )

        def overlaps_any_floor(
            rect,
            ignore_rect=None,
            padding=4
        ):
            test_rect = expand_rect(
                rect,
                padding
            )

            for floor_rect in self.floor_rects:
                if (
                    ignore_rect is not None
                    and floor_rect == ignore_rect
                ):
                    continue

                if rects_overlap(
                    test_rect,
                    floor_rect
                ):
                    return True

            return False

        def overlaps_existing_building(
            rect,
            padding=2
        ):
            test_rect = expand_rect(
                rect,
                padding
            )

            for existing in candidate_buildings:
                if rects_overlap(
                    test_rect,
                    existing
                ):
                    return True

            return False

        def make_side_rect(
            source,
            side,
            start_value,
            end_value,
            depth
        ):
            if side == "top":
                return normalize_rect(
                    start_value,
                    source[1] - road_clearance - depth,
                    end_value,
                    source[1] - road_clearance
                )

            if side == "bottom":
                return normalize_rect(
                    start_value,
                    source[3] + road_clearance,
                    end_value,
                    source[3] + road_clearance + depth
                )

            if side == "left":
                return normalize_rect(
                    source[0] - road_clearance - depth,
                    start_value,
                    source[0] - road_clearance,
                    end_value
                )

            return normalize_rect(
                source[2] + road_clearance,
                start_value,
                source[2] + road_clearance + depth,
                end_value
            )

        def get_side_range(
            source,
            side
        ):
            if side in (
                "top",
                "bottom"
            ):
                return (
                    source[0],
                    source[2]
                )

            return (
                source[1],
                source[3]
            )

        def cell_is_available(
            source,
            side,
            cell_start,
            cell_end
        ):
            # Use maximum depth during the availability test so a location
            # accepted here remains safe for any randomly selected depth.
            probe = make_side_rect(
                source,
                side,
                cell_start,
                cell_end,
                building_depth_max
            )

            return not overlaps_any_floor(
                probe,
                ignore_rect=source,
                padding=3
            )

        def find_available_runs(
            source,
            side
        ):
            side_start, side_end = get_side_range(
                source,
                side
            )

            runs = []
            run_start = None
            cursor = side_start

            while cursor < side_end:
                cell_end = min(
                    cursor + scan_step,
                    side_end
                )

                available = cell_is_available(
                    source,
                    side,
                    cursor,
                    cell_end
                )

                if available:
                    if run_start is None:
                        run_start = cursor
                elif run_start is not None:
                    runs.append((
                        run_start,
                        cursor
                    ))
                    run_start = None

                cursor = cell_end

            if run_start is not None:
                runs.append((
                    run_start,
                    side_end
                ))

            return runs

        def fill_run_with_buildings(
            source,
            side,
            run_start,
            run_end
        ):
            # Trim only a tiny amount at exposed ends.
            cursor = run_start
            usable_end = run_end

            while (
                usable_end - cursor
                >= minimum_fill_frontage
            ):
                remaining = (
                    usable_end - cursor
                )

                if remaining <= preferred_frontage_max:
                    frontage = remaining
                else:
                    frontage = random.randint(
                        preferred_frontage_min,
                        preferred_frontage_max
                    )

                    tail = (
                        remaining - frontage
                    )

                    if (
                        0 < tail
                        < minimum_fill_frontage
                    ):
                        frontage += tail

                frontage_end = min(
                    cursor + frontage,
                    usable_end
                )

                # Leave the tiny visual seam between neighboring buildings,
                # except at the end of the available run.
                actual_end = frontage_end

                if frontage_end < usable_end:
                    actual_end = max(
                        cursor + minimum_fill_frontage,
                        frontage_end - building_gap
                    )

                placed = False

                # Try multiple depths. If the deepest building conflicts with
                # a nearby corner, a shallower one may still fit correctly.
                for _ in range(7):
                    depth = random.randint(
                        building_depth_min,
                        building_depth_max
                    )

                    building = make_side_rect(
                        source,
                        side,
                        cursor,
                        actual_end,
                        depth
                    )

                    if overlaps_any_floor(
                        building,
                        ignore_rect=source,
                        padding=3
                    ):
                        continue

                    if overlaps_existing_building(
                        building,
                        padding=2
                    ):
                        continue

                    candidate_buildings.append(
                        building
                    )

                    placed = True
                    break

                if not placed:
                    # A neighboring perpendicular road/building may make part
                    # of this range unavailable. Advance in small steps rather
                    # than abandoning the rest of the side.
                    cursor += scan_step
                else:
                    cursor = frontage_end

        # Generate around each unique source rectangle.
        seen_sources = set()

        for source in source_rects:
            source_key = tuple(
                round(value, 4)
                for value in source
            )

            if source_key in seen_sources:
                continue

            seen_sources.add(
                source_key
            )

            for side in (
                "top",
                "right",
                "bottom",
                "left"
            ):
                runs = find_available_runs(
                    source,
                    side
                )

                for run_start, run_end in runs:
                    if (
                        run_end - run_start
                        < minimum_fill_frontage
                    ):
                        continue

                    fill_run_with_buildings(
                        source,
                        side,
                        run_start,
                        run_end
                    )

        # Tutorial rooms are intentionally free of buildings. Apply this
        # after generation so adjacent normal stages cannot place buildings
        # against or inside any of the three tutorial areas.
        tutorial_rooms = getattr(self, "tutorial_rooms", [])
        if tutorial_rooms:
            exclusion = (
                min(room[0] for room in tutorial_rooms) - 340,
                min(room[1] for room in tutorial_rooms) - 70,
                max(room[2] for room in tutorial_rooms) + 340,
                max(room[3] for room in tutorial_rooms) + 70,
            )
            candidate_buildings = [
                building for building in candidate_buildings
                if not rects_overlap(building, exclusion)
            ]

        if tutorial_rooms:
            # The starting city uses the exact same building renderer as the
            # procedurally-generated map, including roof parallax and fog.
            w = self.generated_path_width
            half = w / 2.0
            spur_top = 590.0
            spur_right = half + w * 1.9
            dead_left = spur_right - w
            tutorial_buildings = [
                # Room 1 entrance, either side of the north corridor.
                (-w*2.45, 1798, -half-26, 1968),
                (half+26, 1798, w*2.45, 1968),
                # Room 2 main road: flank the long straight on the left.
                (-half-235, 510, -half-16, 900),
                (-half-235, 920, -half-16, 1310),
                (-half-235, 1330, -half-16, 1730),
                # Right side above the branch, and beside the lower main road.
                (half+18, 285, half+250, 560),
                (half+18, spur_top+w+25, dead_left-22, 1150),
                (half+18, 1170, dead_left-22, 1730),
                # Outside the right/down dead-end spur.
                (spur_right+18, spur_top-10, spur_right+245, 940),
                (spur_right+18, 960, spur_right+245, 1350),
                (dead_left+20, 1425, spur_right+245, 1700),
            ]
            for building in tutorial_buildings:
                if building[2]-building[0] < 65 or building[3]-building[1] < 65:
                    continue
                if any(rects_overlap(building, floor) for floor in tutorial_rooms):
                    continue
                if any(rects_overlap(building, placed) for placed in candidate_buildings):
                    continue
                candidate_buildings.append(building)

        # Final area has a fixed skyline, not randomly placed city buildings.
        if self.ending_area is not None:
            e = self.ending_area
            width = float(self.generated_path_width)
            l, top, r, bottom = e["building_bounds"]
            left_edge, right_edge = e["arm_left"], e["arm_right"]
            margin = 18
            exclusion = (left_edge-410, top-100, right_edge+410,
                         e["junction_y"]+400)
            candidate_buildings = [b for b in candidate_buildings
                if not rects_overlap(b, exclusion)]
            # Final-area structures are instead authored in ending scenery;
            # don't add duplicate procedural-style roofs over the gateway.

        self.building_rects = candidate_buildings


    def spawn_enemies_for_stages(self, stage_ids):
        if getattr(self, "current_level", 1) == 2:
            self.spawn_level2_enemies(stage_ids)
            return
        stage_ids = set(stage_ids)

        for stage in self.stage_definitions:
            if (
                stage["index"] not in stage_ids
                or stage.get("unloaded", False)
            ):
                continue

            regions = stage["regions"]

            squad = (["close", "close", "close"] if stage["type"] == "road_close" else
                     ["tutorial"] if stage["type"] == "tutorial" else
                     ["close", "close", "close", "ranged", "ranged"] if stage["type"] == "arena" else
                     ["close", "close", "ranged"])
            random.shuffle(squad)
            for kind in squad:
                for _attempt in range(80):
                    region = random.choice(regions)
                    margin = self.enemy_world_radius + 18

                    if (
                        region[2] - region[0] <= margin * 2
                        or region[3] - region[1] <= margin * 2
                    ):
                        continue

                    x = random.uniform(
                        region[0] + margin,
                        region[2] - margin
                    )

                    y = random.uniform(
                        region[1] + margin,
                        region[3] - margin
                    )

                    break
                else:
                    x, y = rect_center(regions[0])

                enemy = {
                    "kind": kind,
                    "name": (LEVEL1_ENEMY_NAMES.get(kind, kind.title())
                             if self.current_level in BRAWLER_RANGER_LEVELS else kind.title()),
                    "base_hp": 6, "max_hp": self.scaled_enemy_health(6),
                    "hp": self.scaled_enemy_health(6), "alerted": False, "outside_time": 0.0,
                    "attack": None, "attack_time": 0.0, "attack_cooldown": random.uniform(0.7, 1.6),
                    "aim_x": 0.0, "aim_y": 0.0, "attack_dir": (1.0, 0.0),
                    "dodge_left": 0, "dash_left": 0, "projectiles": [], "attack_warning": False,
                    "x": x,
                    "y": y,
                    "vx": 0.0,
                    "vy": 0.0,
                    "move_time": 0.0,
                    "next_burst": random.uniform(
                        BURST_INTERVAL_MIN,
                        BURST_INTERVAL_MAX
                    ),
                    "stage": stage["index"],
                    "alive": True,
                    "death_time": 0.0,
                    "death_duration": ENEMY_DEATH_DURATION,
                    "death_vx": 0.0,
                    "death_vy": 0.0,
                    "color_key": (random.choice(("red", "blue")) if self.current_level >= 3
                                  and kind == "tutorial" else None),
                }

                self.enemies.append(enemy)

                # When called after canvas creation, add a matching shape pair.
                if hasattr(self, "canvas"):
                    outer = self.canvas.create_oval(
                        -1000, -1000, -900, -900,
                        fill=ENEMY_OUTER,
                        outline="",
                        state="hidden"
                    )

                    inner = self.canvas.create_oval(
                        -1000, -1000, -900, -900,
                        fill=ENEMY_INNER,
                        outline="",
                        state="hidden"
                    )

                    self.enemy_shapes.append(
                        (outer, inner)
                    )

    def spawn_level2_enemies(self, stage_ids):
        """Level 2 only. One swarm is three units but one HUD entry."""
        for stage in self.stage_definitions:
            if stage.get("index") not in set(stage_ids):
                continue
            if stage.get("type") not in ("normal", "arena"):
                continue
            kinds = random.choice((("swarm", "slasher", "fencer", "fencer"),
                                   ("swarm", "swarm", "slasher", "fencer")))
            cx,cy = stage["center"]
            for group_index,kind in enumerate(kinds):
                angle=group_index*math.tau/len(kinds)+random.uniform(-.18,.18)
                r=120 if stage["type"]=="normal" else 220
                gx=cx+math.cos(angle)*r;gy=cy+math.sin(angle)*r
                group_id=(self.level2_loop_index,stage["index"],group_index)
                members=3 if kind=="swarm" else 1
                for member in range(members):
                    a=member*math.tau/3
                    x=gx+(math.cos(a)*44 if members==3 else 0)
                    y=gy+(math.sin(a)*44 if members==3 else 0)
                    e={"kind":kind,"base_hp":3 if kind=="swarm" else 6,
                       "max_hp":self.scaled_enemy_health(3 if kind=="swarm" else 6),
                       "hp":self.scaled_enemy_health(3 if kind=="swarm" else 6),"alerted":False,
                       "direct_alert":False,"outside_time":0.0,"attack":None,
                       "attack_time":0.0,"attack_cooldown":random.uniform(.3,1.2),
                       "aim_x":0.0,"aim_y":0.0,"attack_dir":(1.0,0.0),
                       "projectiles":[],"attack_warning":False,"attack_hit_timer":0.0,
                       "x":x,"y":y,"vx":0.0,"vy":0.0,"move_time":0.0,
                       "next_burst":0.0,"stage":stage["index"],"alive":True,
                       "death_time":0.0,"death_duration":ENEMY_DEATH_DURATION,
                       "death_vx":0.0,"death_vy":0.0,"group_id":group_id,
                       "radius_scale":0.74 if kind=="swarm" else 1.0,
                       "l2_timer":0.0,"l2_phase":0,"l2_marks":[],
                       "l2_particles":[],"l2_seed":random.random()*math.tau}
                    self.enemies.append(e)
                    if hasattr(self,"canvas"):
                        outer=self.canvas.create_oval(-1000,-1000,-900,-900,fill="#ff65fc",outline="",state="hidden")
                        inner=self.canvas.create_oval(-1000,-1000,-900,-900,fill="#a552ff",outline="",state="hidden")
                        self.enemy_shapes.append((outer,inner))

    def spawn_fencer_projectile_impact(self, x, y, dx, dy, projectile_radius):
        """Purple wall-bullet-style sparks on Fencer projectile collisions.

        The impact and velocities are world anchored, so camera motion does
        not drag the particles away from the wall/player contact point.
        """
        impact_color = "#bc5de6"  # Fencer projectile's main body color.
        backward = math.atan2(-dy, -dx)
        size_scale = max(0.6, projectile_radius / 12.0)
        for _ in range(WALL_PARTICLE_COUNT):
            if self.current_level == 2 and random.random() >= LEVEL2_ENEMY_PARTICLE_DENSITY:
                continue
            angle = backward + random.uniform(-math.radians(WALL_PARTICLE_SPREAD_DEG),
                                              math.radians(WALL_PARTICLE_SPREAD_DEG))
            speed = random.uniform(115.0, 295.0)
            radius = random.uniform(2.0, 4.5) * self.level3_effect_scale() * size_scale
            sx, sy = self.world_to_screen(x, y)
            item = self.canvas.create_oval(sx-radius, sy-radius, sx+radius, sy+radius,
                                           fill=impact_color, outline="")
            self.particles.append({
                "item": item, "world_x": x, "world_y": y,
                "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed,
                "radius": radius, "time": WALL_PARTICLE_DURATION,
                "duration": WALL_PARTICLE_DURATION,
                "start_color": impact_color, "fade_color": "#442251",
                "enemy_attack_particle": True,
            })

    def spawn_level2_particles(self, x, y, colors, count=3, speed=90.0, size_scale=1.0, sentry=False):
        """World-anchored colored sparks using the existing particle updater."""
        for _ in range(count):
            if self.current_level == 2 and random.random() >= LEVEL2_ENEMY_PARTICLE_DENSITY:
                continue
            angle=random.random()*math.tau
            sx,sy=self.world_to_screen(x,y)
            r=random.uniform(3.3,7.2)*self.ui_scale*size_scale
            color=random.choice(colors)
            item=self.canvas.create_oval(sx-r,sy-r,sx+r,sy+r,fill=color,outline="")
            lifetime=random.uniform(.13,.32)
            self.particles.append({"item":item,"world_x":x,"world_y":y,
                                   "vx":math.cos(angle)*random.uniform(speed*.3,speed),
                                   "vy":math.sin(angle)*random.uniform(speed*.3,speed),
                                   "radius":r,"time":lifetime,"duration":lifetime,
                                   "start_color":color,"fade_color":MAP_FLOOR_COLOR,
                                   "sentry":sentry,"enemy_attack_particle":not sentry})

    def slasher_particle_directions(self, shape, index):
        """X: one mover from each end of both lines; parallel: one per line."""
        return (1, -1) if shape == "x" else (1 if index % 2 == 0 else -1,)

    def make_slasher_burning_projectiles(self, enemy):
        """Launch a decorative fireball to each red attack mover's starting end.

        An X has two crossed lines, each with red movers starting at opposite
        ends (four fireballs in total). Parallel slashes retain one per line.
        """
        origin_x, origin_y = enemy.get("l2_origin", (enemy["x"], enemy["y"]))
        shape = enemy.get("l2_shape", "x")
        lines = enemy.get("l2_lines", ())
        extent = SLASHER_PARALLEL_HALF_LENGTH if shape == "parallel" else 800.0
        shots = []
        for index, (dx, dy) in enumerate(lines):
            center_x, center_y = origin_x, origin_y
            if shape == "parallel":
                lanes = enemy.get("l2_parallel_strikes", ())
                if index < len(lanes):
                    center_x, center_y = lanes[index]["ox"], lanes[index]["oy"]
                else:
                    gap = enemy.get("l2_attack_gap", 300.0)
                    sideways = (index - (len(lines) - 1) / 2.0) * gap
                    center_x -= dy * sideways
                    center_y += dx * sideways
            for travel_direction in self.slasher_particle_directions(shape, index):
                target_x = center_x - dx * extent * travel_direction
                target_y = center_y - dy * extent * travel_direction
                distance = math.hypot(target_x-enemy["x"], target_y-enemy["y"])
                flight_time = clamp(0.56 + distance / 5200.0, 0.56, 0.96)
                # Normalize once; the renderer reuses this for every trail frame.
                fire_dx, fire_dy = target_x-enemy["x"], target_y-enemy["y"]
                fire_distance = max(1.0, math.hypot(fire_dx, fire_dy))
                shots.append({"start_x": enemy["x"], "start_y": enemy["y"],
                              "target_x": target_x, "target_y": target_y,
                              "unit_x": fire_dx/fire_distance, "unit_y": fire_dy/fire_distance,
                              "line_index": index, "travel_direction": travel_direction,
                              "flight_time": flight_time, "arrived": False})
        return shots

    def prepare_slasher_parallel_strikes(self, enemy):
        """Precompute '=' attack lanes once, rather than each render/AI tick.

        Each entry has the exact damage-line origin, axis, and visual quad.
        Retaining this data ensures collision and rendering never drift apart.
        """
        cx, cy = enemy.get("l2_origin", (enemy["x"], enemy["y"]))
        directions = enemy.get("l2_lines", ())
        gap = enemy.get("l2_attack_gap", 300.0)
        half_width = enemy.get("l2_attack_width", 100.0) * 0.5
        extent = SLASHER_PARALLEL_HALF_LENGTH
        lanes = []
        for i, (dx, dy) in enumerate(directions):
            side_x, side_y = -dy, dx
            offset = (i - (len(directions)-1)*0.5) * gap
            ox, oy = cx + side_x*offset, cy + side_y*offset
            points = ((ox-dx*extent+side_x*half_width, oy-dy*extent+side_y*half_width),
                      (ox+dx*extent+side_x*half_width, oy+dy*extent+side_y*half_width),
                      (ox+dx*extent-side_x*half_width, oy+dy*extent-side_y*half_width),
                      (ox-dx*extent-side_x*half_width, oy-dy*extent-side_y*half_width))
            bounds = (min(p[0] for p in points), min(p[1] for p in points),
                      max(p[0] for p in points), max(p[1] for p in points))
            lanes.append({"ox": ox, "oy": oy, "dx": dx, "dy": dy,
                          "points": points, "bounds": bounds,
                          "direction": 1 if i % 2 == 0 else -1})
        enemy["l2_parallel_strikes"] = tuple(lanes)

    def prepare_slasher_x_strikes(self, enemy):
        """Cache the two X-warning quadrilaterals for the attack's full life."""
        ox, oy = enemy.get("l2_origin", (enemy["x"], enemy["y"]))
        half_width = enemy.get("l2_attack_width", 100.0) * 0.5
        extent = 800.0
        lines = []
        for dx, dy in enemy.get("l2_lines", ()):
            side_x, side_y = -dy, dx
            points = ((ox-dx*extent+side_x*half_width, oy-dy*extent+side_y*half_width),
                      (ox+dx*extent+side_x*half_width, oy+dy*extent+side_y*half_width),
                      (ox+dx*extent-side_x*half_width, oy+dy*extent-side_y*half_width),
                      (ox-dx*extent-side_x*half_width, oy-dy*extent-side_y*half_width))
            bounds = (min(p[0] for p in points), min(p[1] for p in points),
                      max(p[0] for p in points), max(p[1] for p in points))
            lines.append({"ox":ox,"oy":oy,"dx":dx,"dy":dy,
                          "points":points,"bounds":bounds})
        enemy["l2_x_strikes"] = tuple(lines)

    def slasher_parallel_lane_visible(self, lane):
        """Skip '=' stroke canvases wholly outside the active viewport."""
        x1, y1, x2, y2 = lane["bounds"]
        a, b = self.world_to_screen(x1, y1)
        c, d = self.world_to_screen(x2, y2)
        wide_view = (self.current_level == 5 or
                     (self.current_level == 3 and self.level3_road_active))
        view_w = self.level3_view_width if wide_view else self.main_size
        view_h = self.level3_view_height if wide_view else self.main_size
        margin = 30 * self.ui_scale
        return c >= -margin and a <= view_w+margin and d >= -margin and b <= view_h+margin

    def slasher_fx_visible(self, x, y):
        """Avoid constructing decorative Slasher particles that cannot appear onscreen."""
        sx, sy = self.world_to_screen(x, y)
        wide = self.current_level in (3, 5)
        w = self.level3_view_width if wide else self.main_size
        h = self.level3_view_height if wide else self.main_size
        margin = max(65 * self.ui_scale, 65 * self.world_to_pixel)
        return -margin <= sx <= w + margin and -margin <= sy <= h + margin

    def slasher_burning_projectile_position(self, shot, t):
        """Return world-space location and progress of an undamaging fireball."""
        progress = clamp(t / max(0.001, shot["flight_time"]), 0.0, 1.0)
        # Ease out so the incoming fire visibly settles onto the slash line.
        eased = 1.0 - (1.0 - progress)**1.35
        x = shot["start_x"] + (shot["target_x"] - shot["start_x"]) * eased
        y = shot["start_y"] + (shot["target_y"] - shot["start_y"]) * eased
        return x, y, progress

    def level2_damage_at(self, x, y, radius):
        if self.death_phase is None and math.hypot(self.player_x-x,self.player_y-y)<=radius+self.player_world_radius:
            self.kill_player()

    def level2_move(self, e, vx, vy, dt):
        # Slide against floor edges AND the enemy's own Level 3 section.
        # Fencer lunges/spins and swarm/slasher pursuit use this method.
        radius=self.enemy_world_radius*e.get("radius_scale",1.0)
        nx=e["x"]+vx*dt;ny=e["y"]+vy*dt
        if self.level3_enemy_position_allowed(e,nx,e["y"],radius):e["x"]=nx
        if self.level3_enemy_position_allowed(e,e["x"],ny,radius):e["y"]=ny

    def level2_slasher_shielded(self, slasher):
        """Slasher is invulnerable until every swarm member in its stage dies."""
        return (getattr(self, "current_level", 1) in (2,3)
                and slasher.get("kind") == "slasher"
                and any(e.get("alive", True) and e.get("kind") == "swarm"
                        and e.get("stage") == slasher.get("stage") for e in self.enemies))

    def level2_scaled_stats(self, enemy=None):
        """Level 2 stats; boss summons use their own fixed effective difficulty."""
        d = (enemy.get("boss_spawn_difficulty", self.difficulty) if enemy is not None
             else self.difficulty)
        c = clamp
        return {
            "swarm_circle": c(80 + 2.5*d, 40, 180),
            "swarm_death_size": c(120 + 5*d, 80, 250),
            "slasher_width": 100.0,  # full width of every parallel slash
            "slasher_gap": c(300 - 5*d, 200, 500),  # spacing between centers
            "swarm_speed": max(50, 130 + 10*d),
            "fencer_projectile_radius": c(10 + 1*d, 10, 30),
            "slasher_offset": c(42 + 6*d, 0, 72),
            "slasher_duration": c(.2 + .05*d, .1, 1.0),
            "slasher_cooldown": c(3 - .1*d, .5, 6.9),
            "fencer_lunges": int(c(3 + math.trunc(d / 6), 3, 5)),
            "fencer_spin_speed": c(250 + 5*d, 100, 400),
            "fencer_spin_turn": c(20 + 1.5*d, 5, 80),
            "fencer_spin_radius": c(100 + 5*d, 80, 160),
            "fencer_cooldown": c(2.5 - .1*d, 0, 6.7),
        }

    def update_level2_enemy_ai(self):
        if self.respawn_enemy_ignore_remaining > 0.0:
            return
        dt=self.frame_dt
        stats=self.level2_scaled_stats()
        active=[e for e in self.enemies if e.get("alive") and e.get("kind") in ("swarm","slasher","fencer")]
        if self.current_level==3:
            stage_id=self.level3_road_sections[self.level3_road_stage]["stage_id"]
            active=[e for e in active if e.get("stage")==stage_id]
        active.sort(key=lambda e:(e["x"]-self.player_x)**2+(e["y"]-self.player_y)**2)
        # The Level 2 original focus rules stay unchanged.
        if self.current_level==3:
            focused_swarm=self.level3_road_attack_close
            focused_slasher=self.level3_road_attack_ranged
            focused_fencers=self.level3_road_attack_close
        else:
            focused_swarm={id(e) for e in [x for x in active if x["kind"]=="swarm"][:6]}
            focused_slasher={id(e) for e in [x for x in active if x["kind"]=="slasher"][:1]}
            focused_fencers={id(e) for e in [x for x in active if x["kind"]=="fencer"][:2]}
        if self.death_phase is not None:return
        for hazard in list(getattr(self,"level2_corpse_hazards",[])):
            hazard["elapsed"]+=dt
            if hazard["elapsed"]>6.0:
                self.level2_corpse_hazards.remove(hazard)
                continue
            if hazard["elapsed"]>=1.0:
                hazard["particle_timer"]=hazard.get("particle_timer",0.0)+dt
                if hazard["particle_timer"]>=.14:
                    hazard["particle_timer"]%=.14
                    angle=hazard["angle"]
                    for _ in range(6):
                        half=hazard.get("size",150)/2
                        hx=random.uniform(-half,half);hy=random.uniform(-half,half)
                        px=hazard["x"]+hx*math.cos(angle)-hy*math.sin(angle)
                        py=hazard["y"]+hx*math.sin(angle)+hy*math.cos(angle)
                        self.spawn_level2_particles(px,py,("#ae7c84",),1,115)
                dx=self.player_x-hazard["x"];dy=self.player_y-hazard["y"]
                a=hazard["angle"]
                local_x=dx*math.cos(a)+dy*math.sin(a)
                local_y=-dx*math.sin(a)+dy*math.cos(a)
                half=hazard.get("size",150)/2
                if abs(local_x)<half+self.player_world_radius and abs(local_y)<half+self.player_world_radius:
                    self.kill_player()
        for e in active:
            if e.get("kind") == "slasher" and self.level3_ranged_attacks_suspended():
                e["attack"] = None
                e["attack_time"] = 0.0
                e["attack_hit_timer"] = 0.0
                e["projectiles"].clear()
                e["l2_burning_projectiles"] = []
            if e.get("kind")=="fencer":
                for pulse in list(e.get("l2_spin_pulses",[])):
                    pulse["age"]+=dt
                    if pulse["age"]<=.2:self.level2_damage_at(pulse["x"],pulse["y"],pulse.get("radius",100))
                    else:e["l2_spin_pulses"].remove(pulse)
            kind=e["kind"]
            dx=self.player_x-e["x"];dy=self.player_y-e["y"]
            distance=max(.001,math.hypot(dx,dy));ux=dx/distance;uy=dy/distance
            if e.get("move_time",0)>0:continue
            e["l2_timer"]+=dt
            stats=self.level2_scaled_stats(e)
            state=e.get("attack")
            if not e.get("alerted") and not state:continue
            if state:
                e["attack_time"]+=dt
                t=e["attack_time"]
                if kind=="swarm" and state=="ground":
                    if t>=1.0 and e["l2_phase"]<3:
                        phase=min(3,int((t-1.0)/0.5)+1)
                        if phase>e["l2_phase"]:
                            e["l2_phase"]=phase
                            radius=stats["swarm_circle"] * ((62,78,94)[phase-1]/94.0)
                            self.level2_damage_at(e["x"],e["y"],radius)
                            for _ in range(20):
                                phi=random.random()*math.tau
                                spread=random.uniform(0,radius)
                                self.spawn_level2_particles(e["x"]+math.cos(phi)*spread,
                                    e["y"]+math.sin(phi)*spread,("#ae7c84",),1,160)
                    if t>=2.5:e["attack"]=None;e["attack_cooldown"]=2.2
                elif kind=="slasher" and state=="slashes":
                    # Attack effects use persistent warning strips, decorative
                    # fireballs, and red moving markers. No spark particles are
                    # spawned by either Slasher attack pattern.
                    duration=e.get("l2_attack_duration", stats["slasher_duration"])
                    if 1.0 <= t <= 1.0 + duration:
                        shape = e.get("l2_shape", "x")
                        if shape == "parallel":
                            # All '=' lanes share an axis and constant spacing.
                            # Test the nearest lane rather than all 6-7 lanes.
                            lanes = e.get("l2_parallel_strikes", ())
                            if lanes:
                                axis_x, axis_y = lanes[0]["dx"], lanes[0]["dy"]
                                origin_x, origin_y = e["l2_origin"]
                                rx, ry = self.player_x-origin_x, self.player_y-origin_y
                                along = rx*axis_x + ry*axis_y
                                if abs(along) <= SLASHER_PARALLEL_HALF_LENGTH:
                                    side = -rx*axis_y + ry*axis_x
                                    gap = e.get("l2_attack_gap", stats["slasher_gap"])
                                    nearest = int(math.floor(side / gap + (len(lanes)-1)*0.5 + 0.5))
                                    if 0 <= nearest < len(lanes):
                                        lane = lanes[nearest]
                                        across = abs((self.player_x-lane["ox"])*axis_y
                                                     - (self.player_y-lane["oy"])*axis_x)
                                        half_width = e.get("l2_attack_width", stats["slasher_width"])*0.5
                                        if across <= half_width + self.player_world_radius:
                                            self.kill_player()
                        else:
                            # The two-line X slash keeps its original 1600-unit
                            # full length and unchanged damage collision.
                            origin_x, origin_y=e.get("l2_origin",(e["x"],e["y"]))
                            half_width=e.get("l2_attack_width",stats["slasher_width"])*0.5
                            for dir_x, dir_y in e.get("l2_lines",()):
                                rx=self.player_x-origin_x;ry=self.player_y-origin_y
                                along=rx*dir_x+ry*dir_y
                                side=abs(rx*dir_y-ry*dir_x)
                                if abs(along)<=800 and side<=half_width+self.player_world_radius:
                                    self.kill_player()
                    if t>=1.0+duration:
                        e["attack"]=None;e["attack_cooldown"]=stats["slasher_cooldown"]
                        e["l2_burning_projectiles"] = []
                elif kind=="fencer" and state=="lunge":
                    # Three lunges: warn, dash/launch, short recovery, repeat.
                    # Record the origin and heading separately for each warning.
                    total=e.get("l2_total_lunges",3)
                    phase_duration={3:1.0,4:.8,5:.6}[total]
                    count = e.get("l2_lunge_count", 0)
                    phase_time = t - count * phase_duration
                    if phase_time >= 0.5 and not e.get("l2_fired"):
                        e["l2_fired"] = True
                        direction_x, direction_y = e.get("attack_dir",(ux,uy))
                        e["l2_dashing"] = 0.1
                        e["projectiles"].append({"x":e["x"],"y":e["y"],"dx":direction_x,
                                                 "dy":direction_y,"life":0.0,"kind":"fencer"})
                    if e.get("l2_dashing",0.0)>0.0:
                        e["l2_dashing"] = max(0.0,e["l2_dashing"]-dt)
                        direction_x, direction_y=e.get("attack_dir",(ux,uy))
                        self.level2_move(e,direction_x*1000,direction_y*1000,dt)
                        if math.hypot(e["x"]-self.player_x,e["y"]-self.player_y) < self.player_world_radius+self.enemy_world_radius:
                            self.kill_player()
                    if phase_time >= phase_duration:
                        count += 1
                        e["l2_lunge_count"] = count
                        if count >= total:
                            e["attack"] = None
                            e["l2_dashing"] = 0.0
                            e["attack_cooldown"] = stats["fencer_cooldown"]
                        else:
                            # Reset aim and warning origin for the next lunge.
                            toward_x=self.player_x-e["x"];toward_y=self.player_y-e["y"]
                            length=max(.001,math.hypot(toward_x,toward_y))
                            e["attack_dir"]=(toward_x/length,toward_y/length)
                            e["l2_lunge_origin"]=(e["x"],e["y"])
                            e["l2_fired"]=False
                            e["l2_dashing"]=0.0
                elif kind=="fencer" and state=="spin":
                    if t>=.6 and t<3.6:
                        # Faster forward movement with bounded steering each frame.
                        old_angle=e.get("l2_spin_heading",math.atan2(uy,ux))
                        target=math.atan2(uy,ux)
                        change=(target-old_angle+math.pi)%(2*math.pi)-math.pi
                        turn_limit=math.radians(stats["fencer_spin_turn"])*dt
                        heading=old_angle+max(-turn_limit,min(turn_limit,change))
                        e["l2_spin_heading"]=heading
                        self.level2_move(e,math.cos(heading)*stats["fencer_spin_speed"],math.sin(heading)*stats["fencer_spin_speed"],dt)
                        previous=e.get("l2_spin_tick",-1)
                        tick=int((t-.6)/.25)
                        if tick!=previous:
                            e["l2_spin_tick"]=tick
                            e.setdefault("l2_spin_pulses",[]).append({"x":e["x"],"y":e["y"],"age":0.0,"radius":stats["fencer_spin_radius"]})
                            spin_angle=t*22.0
                            tip_x=e["x"]+math.cos(spin_angle)*(stats["fencer_spin_radius"]*.9)
                            tip_y=e["y"]+math.sin(spin_angle)*(stats["fencer_spin_radius"]*.9)
                            self.spawn_level2_particles(tip_x,tip_y,("#ff65fc","#ea77ed"),5)
                    if t>=3.6:e["attack"]=None;e["attack_cooldown"]=stats["fencer_cooldown"]
            else:
                e["attack_cooldown"]-=dt
                if kind=="swarm":
                    if id(e) in focused_swarm:
                        self.level2_move(e,ux*stats["swarm_speed"],uy*stats["swarm_speed"],dt)
                        if distance<380 and e["attack_cooldown"]<=0 and random.random()<dt*.3:
                            e.update(attack="ground",attack_time=0.0,aim_x=self.player_x,aim_y=self.player_y,l2_phase=0)
                    if distance<self.player_world_radius+self.enemy_world_radius*.63 and (
                            self.current_level!=3 or id(e) in focused_swarm):
                        self.kill_player()
                elif kind=="slasher":
                    if distance>600:self.level2_move(e,ux*240,uy*240,dt)
                    elif distance<260:
                        a=math.atan2(-uy,-ux)+math.radians(random.uniform(-20,20))
                        self.level2_move(e,math.cos(a)*260,math.sin(a)*260,dt)
                    elif e["l2_timer"]%1.8<.15:
                        a=random.random()*math.tau
                        self.level2_move(e,math.cos(a)*350,math.sin(a)*350,dt)
                    if (id(e) in focused_slasher and distance < 920
                            and e["attack_cooldown"] <= 0
                            and not self.level3_ranged_attacks_suspended()):
                        angle=math.atan2(dy,dx)
                        # Retain both attack types: a two-stroke X and the
                        # six/seven-line parallel pattern.
                        shape=random.choice(("x", "parallel"))
                        if shape=="x":
                            spread=math.pi/4
                            lines=[(math.cos(angle-spread),math.sin(angle-spread)),
                                   (math.cos(angle+spread),math.sin(angle+spread))]
                        else:
                            line_count=random.choice((6,7))
                            # Parallel strokes pass across the player's position,
                            # perpendicular to the enemy-to-player direction.
                            lines=[(-math.sin(angle),math.cos(angle)) for _ in range(line_count)]
                        shift=stats["slasher_offset"]
                        e.update(attack="slashes",attack_time=0.0,l2_shape=shape,l2_lines=lines,
                                 l2_attack_gap=stats["slasher_gap"],l2_attack_width=stats["slasher_width"],
                                 l2_attack_duration=stats["slasher_duration"],
                                 l2_origin=(self.player_x+random.uniform(-shift,shift),
                                            self.player_y+random.uniform(-shift,shift)))
                        if shape == "parallel":
                            self.prepare_slasher_parallel_strikes(e)
                            e.pop("l2_x_strikes", None)
                        else:
                            self.prepare_slasher_x_strikes(e)
                            e.pop("l2_parallel_strikes", None)
                        e["l2_burning_projectiles"] = self.make_slasher_burning_projectiles(e)
                elif kind=="fencer":
                    if e["l2_timer"]%1.0<.20:self.level2_move(e,ux*480,uy*480,dt)
                    elif distance>360:self.level2_move(e,ux*170,uy*170,dt)
                    if id(e) in focused_fencers and distance<440 and e["attack_cooldown"]<=0:
                        action=random.choice(("spin","lunge"))
                        e.update(attack=action,attack_time=0.0,attack_dir=(ux,uy),l2_fired=False,
                                 l2_spin_tick=-1,l2_spin_pulses=[],l2_spin_heading=math.atan2(uy,ux),l2_lunge_count=0,l2_dashing=0.0,
                                 l2_lunge_origin=(e["x"],e["y"]),l2_total_lunges=stats["fencer_lunges"])
            for proj in list(e["projectiles"]):
                if proj.get("kind") != "fencer":
                    continue
                step = 1010 * dt
                nx = proj["x"] + proj["dx"] * step
                ny = proj["y"] + proj["dy"] * step
                proj["life"] += dt
                projectile_radius = stats["fencer_projectile_radius"]
                particle_scale = projectile_radius / 12.0
                hit_player = (math.hypot(nx - self.player_x, ny - self.player_y)
                              < self.player_world_radius + projectile_radius)
                hit_wall = not self.point_is_walkable(nx, ny, 6)
                timed_out = proj["life"] > 3.0
                if hit_player or hit_wall or timed_out:
                    if hit_player:
                        self.kill_player()
                    if hit_player or hit_wall:
                        impact_x, impact_y = nx, ny
                        if hit_wall and not hit_player:
                            # Put the sparks on the actual wall boundary, not
                            # one movement step behind or beyond the wall.
                            start_x, start_y = proj["x"], proj["y"]
                            low, high = 0.0, 1.0
                            for _ in range(8):
                                mid = (low + high) * 0.5
                                tx = start_x + (nx - start_x) * mid
                                ty = start_y + (ny - start_y) * mid
                                if self.point_is_walkable(tx, ty, 6):
                                    low = mid
                                else:
                                    high = mid
                            impact_x = start_x + (nx - start_x) * low
                            impact_y = start_y + (ny - start_y) * low
                        self.spawn_fencer_projectile_impact(
                            impact_x, impact_y, proj["dx"], proj["dy"], projectile_radius)
                    e["projectiles"].remove(proj)
                else:
                    proj["x"], proj["y"] = nx, ny
                    if random.random() < .65:
                        self.spawn_level2_particles(nx, ny, ("#ff65fc", "#e884ff"),
                                                    2, 80, size_scale=particle_scale)

    def draw_level2_enemy_attacks(self):
        # Slasher warning strips, moving markers and fireballs are persistent
        # Canvas objects. Avoid deleting/recreating ~10-25 shapes per slasher
        # each frame; all other effects retain their previous update path.
        slasher_cache = getattr(self, "level2_slasher_visual_cache", None)
        if slasher_cache is None:
            slasher_cache = self.level2_slasher_visual_cache = {}
        # Pure Python metadata avoids expensive Tk itemcget queries, and
        # allows us to leave unchanged static strips alone between frames.
        slasher_meta = getattr(self, "level2_slasher_visual_meta", None)
        if slasher_meta is None:
            slasher_meta = self.level2_slasher_visual_meta = {}
        retained = {item for entry in slasher_cache.values() for item in entry.values()}
        for item in getattr(self, "level2_attack_items", ()):
            if item not in retained:
                self.canvas.delete(item)
        self.level2_attack_items = []
        self.level2_effect_layers = {"highlight": [], "area": [], "part": []}
        # Keep a Slasher's Canvas shapes cached BETWEEN attacks. Previously,
        # ending a 6-7-line attack deleted its ~30 objects, causing the next
        # '=' startup to pay the same large Tcl allocation cost again.
        living_slashers = {id(e) for e in self.enemies
                           if e.get("alive") and e.get("kind") == "slasher"
                           and self.current_level in (2, 3, 4, 5)}
        for enemy_id, objects in list(slasher_cache.items()):
            if enemy_id not in living_slashers:
                for item in objects.values():
                    self.canvas.delete(item)
                del slasher_cache[enemy_id]
                slasher_meta.pop(enemy_id, None)
            else:
                for meta in slasher_meta.get(enemy_id, {}).values():
                    meta["used"] = False

        # Preallocate the full set of potential visuals in small hidden batches
        # while nearby Slashers are not attacking. In particular, a parallel
        # attack needs 7 warning strips, 7 red movers and 21 fireball pieces.
        # Sharing roles with X attacks avoids needless duplicate Canvas items.
        if (self.current_level in (2, 3, 4, 5)
                and not self.in_menu and self.death_phase is None):
            budget = SLASHER_VISUAL_PREWARM_PER_FRAME
            for enemy in self.enemies:
                if budget == 0:
                    break
                if (not enemy.get("alive") or enemy.get("kind") != "slasher"
                        or enemy.get("attack") == "slashes"
                        or abs(enemy["x"] - self.player_x) > 1550
                        or abs(enemy["y"] - self.player_y) > 1550):
                    continue
                enemy_id = id(enemy)
                objects = slasher_cache.setdefault(enemy_id, {})
                records = slasher_meta.setdefault(enemy_id, {})
                for role, kind, color, stipple in SLASHER_VISUAL_PREWARM_SLOTS:
                    if budget == 0:
                        break
                    if role in objects:
                        continue
                    if kind == "polygon":
                        item = self.canvas.create_polygon(0, 0, 0, 0, 0, 0, 0, 0,
                            fill=color, outline="", stipple=stipple, state="hidden")
                    elif kind == "line":
                        item = self.canvas.create_line(0, 0, 0, 0, fill=color,
                            capstyle=tk.ROUND, state="hidden")
                    else:
                        item = self.canvas.create_oval(0, 0, 0, 0, fill=color,
                            outline="", state="hidden")
                    objects[role] = item
                    records[role] = {"fill": color, "stipple": stipple,
                                     "visible": False, "used": False, "coords": None,
                                     "width": 1}
                    budget -= 1

        def slasher_shape(enemy, role, kind, coords, color, category="part", stipple="", width=1,
                          shift=None):
            """Create once; update Tk only when geometry, style or visibility changes."""
            enemy_id = id(enemy)
            objects = slasher_cache.setdefault(enemy_id, {})
            records = slasher_meta.setdefault(enemy_id, {})
            item = objects.get(role)
            meta = records.get(role)
            if item is None or not self.canvas.type(item):
                if coords is None:
                    raise ValueError("New Slasher visual must provide coordinates")
                if kind == "polygon":
                    item = self.canvas.create_polygon(*coords, fill=color, outline="", stipple=stipple)
                elif kind == "line":
                    item = self.canvas.create_line(*coords, fill=color, width=width, capstyle=tk.ROUND)
                else:
                    item = self.canvas.create_oval(*coords, fill=color, outline="")
                objects[role] = item
                meta = records[role] = {"fill": color, "stipple": stipple,
                                        "visible": True, "used": True, "coords": tuple(coords),
                                        "width": width}
            else:
                if meta is None:
                    meta = records[role] = {"fill": color, "stipple": stipple,
                                            "visible": True, "used": False, "coords": None,
                                            "width": width}
                if shift is not None:
                    if shift[0] != 0.0 or shift[1] != 0.0:
                        self.canvas.move(item, *shift)
                    # A shifted static strip's next camera movement uses the
                    # stored projection, not a separate coords snapshot.
                    meta["coords"] = None
                elif coords is not None:
                    as_tuple = tuple(coords)
                    if as_tuple != meta["coords"]:
                        self.canvas.coords(item, *coords)
                        meta["coords"] = as_tuple
                changes = {}
                if meta["fill"] != color:
                    changes["fill"] = color
                    meta["fill"] = color
                if kind == "polygon" and meta["stipple"] != stipple:
                    changes["stipple"] = stipple
                    meta["stipple"] = stipple
                if kind == "line" and meta.get("width") != width:
                    changes["width"] = width
                    meta["width"] = width
                if not meta["visible"]:
                    changes["state"] = "normal"
                    meta["visible"] = True
                if changes:
                    self.canvas.itemconfigure(item, **changes)
                meta["used"] = True
            self.level2_attack_items.append(item)
            self.level2_effect_layers[category].append(item)
            return item

        # Level 4 reuses the Level 2 Swarm/Fencer AI. Draw its warnings,
        # damage circles, projectiles and extra parts there as well.
        if self.current_level not in (2,3,4,5) or (self.current_level==3 and not self.level3_road_active) or (
                self.current_level==2 and getattr(self,"level2_elevator_phase",None) in ("travel","arrival","settle")):return
        stats=self.level2_scaled_stats()
        def polygon(points,fill,stipple="gray50"):
            category="highlight" if stipple=="gray50" else ("part" if stipple=="" else "area")
            coords=[]
            for x,y in points:
                a,b=self.world_to_screen(x,y);coords.extend((a,b))
            item=self.canvas.create_polygon(*coords,fill=fill,outline="",stipple=stipple)
            self.level2_attack_items.append(item)
            self.level2_effect_layers[category].append(item)
        def circle(x,y,r,fill,stipple="gray50",outline=""):
            category="highlight" if stipple=="gray50" else ("part" if stipple=="" else "area")
            a,b=self.world_to_screen(x,y);r*=self.world_to_pixel
            coords=[]
            for degree in range(0,360,5):
                theta=math.radians(degree)
                coords.extend((a+r*math.cos(theta),b+r*math.sin(theta)))
            item=self.canvas.create_polygon(*coords,fill=fill,outline=outline,width=max(1,round(3*self.ui_scale)) if outline else 0,stipple=stipple)
            self.level2_attack_items.append(item)
            self.level2_effect_layers[category].append(item)
        for hazard in getattr(self,"level2_corpse_hazards",[]):
            x,y,a=hazard["x"],hazard["y"],hazard["angle"]
            points=[]
            half=hazard.get("size",150)/2
            for px,py in ((-half,-half),(half,-half),(half,half),(-half,half)):
                points.append((x+px*math.cos(a)-py*math.sin(a),
                               y+px*math.sin(a)+py*math.cos(a)))
            polygon(points,"#eca5b1" if hazard["elapsed"]>=1.0 else "#df9f98", "" if hazard["elapsed"]>=1.0 else "gray50")
        for e in self.enemies:
            if not e.get("alive"):continue
            if e.get("kind")=="fencer":
                for pulse in e.get("l2_spin_pulses",[]):
                    circle(pulse["x"],pulse["y"],pulse.get("radius",100),"#bc5de6","")
            kind=e.get("kind");state=e.get("attack");t=e.get("attack_time",0)
            stats=self.level2_scaled_stats(e)
            if kind=="swarm" and state=="ground":
                if t<1.0:
                    circle(e["x"],e["y"],stats["swarm_circle"],"#df9f98")
                elif e.get("l2_phase",0)>0:
                    # Only the three damaging pulses exist (62 / 78 / 94).
                    phase=min(3,e["l2_phase"])
                    circle(e["x"],e["y"],stats["swarm_circle"]*((62,78,94)[phase-1]/94.0),"#eca5b1","")
            elif kind=="slasher" and state=="slashes":
                # The fireballs, warning quads and red moving markers have
                # stable item IDs for the entire attack: update coordinates
                # rather than allocating dozens of new Tk shapes each frame.
                if t < 1.0:
                    for shot_index, shot in enumerate(e.get("l2_burning_projectiles", ())):
                        if t >= shot["flight_time"]:
                            continue
                        px, py, _ = self.slasher_burning_projectile_position(shot, t)
                        screen_x, screen_y = self.world_to_screen(px, py)
                        size = max(2.0, 13.0 * self.world_to_pixel)
                        tail = max(size * 1.3, 35.0 * self.world_to_pixel)
                        # Fireballs wholly offscreen do not need Tk redraws.
                        wide_view = self.current_level in (3, 5)
                        view_w = self.level3_view_width if wide_view else self.main_size
                        view_h = self.level3_view_height if wide_view else self.main_size
                        margin = tail + size
                        if (screen_x < -margin or screen_x > view_w + margin or
                                screen_y < -margin or screen_y > view_h + margin):
                            continue
                        sx, sy = shot["unit_x"], shot["unit_y"]
                        slasher_shape(e, ("firetrail", shot_index), "line",
                            (screen_x-sx*tail, screen_y-sy*tail, screen_x, screen_y),
                            "#e5440d", width=max(2, int(13.0*self.world_to_pixel)))
                        slasher_shape(e, ("fire", shot_index), "oval",
                            (screen_x-size, screen_y-size, screen_x+size, screen_y+size),
                            "#ff810b")
                        core = size * 0.48
                        slasher_shape(e, ("firecore", shot_index), "oval",
                            (screen_x-core, screen_y-core, screen_x+core, screen_y+core),
                            "#ffcc43")
                duration = e.get("l2_attack_duration", stats["slasher_duration"])
                shape = e.get("l2_shape", "x")
                active = 1.0 <= t < 1.0 + duration
                if shape == "parallel":
                    strokes = e.get("l2_parallel_strikes", ())
                    extent = SLASHER_PARALLEL_HALF_LENGTH
                else:
                    strokes = e.get("l2_x_strikes", ())
                    extent = 800.0
                progress = clamp((t - 1.0) / max(0.001, duration), 0.0, 1.0)
                # A stationary parallel warning only needs a Canvas move when
                # the camera translates. Rebuild its 8-vertex polygon when
                # zoom changes, or on first use for a new attack.
                if shape == "parallel":
                    camera_scale = self.world_to_pixel * self.camera_zoom
                    base_x, base_y = self.world_to_screen(0.0, 0.0)
                    camera_transform = (base_x, base_y, camera_scale)
                for index, lane in enumerate(strokes):
                    if not self.slasher_parallel_lane_visible(lane):
                        continue
                    shift = None
                    points = None
                    if shape == "parallel":
                        last_transform = lane.get("screen_transform")
                        old_item = slasher_cache.get(id(e), {}).get(("warning", index))
                        if (last_transform is not None and old_item is not None
                                and self.canvas.type(old_item) and last_transform[2] == camera_scale):
                            shift = (base_x - last_transform[0], base_y - last_transform[1])
                        else:
                            points = tuple(value for wx, wy in lane["points"]
                                           for value in (base_x + wx*camera_scale, base_y + wy*camera_scale))
                        lane["screen_transform"] = camera_transform
                    else:
                        points = tuple(value for wx, wy in lane["points"]
                                       for value in self.world_to_screen(wx, wy))
                    slasher_shape(e, ("warning", index), "polygon", points,
                                  "#f9583f" if t >= 1.0 else "#f97d3f",
                                  "part" if t >= 1.0 else "highlight",
                                  "" if t >= 1.0 else "gray50", shift=shift)
                    if active:
                        directions = (lane["direction"],) if shape == "parallel" else (1, -1)
                        for direction in directions:
                            travel = direction * (-extent + 2.0 * extent * progress)
                            px, py = self.world_to_screen(
                                lane["ox"] + lane["dx"] * travel,
                                lane["oy"] + lane["dy"] * travel)
                            radius = 20.0 * self.world_to_pixel
                            slasher_shape(e, ("mover", index, direction), "oval",
                                          (px-radius, py-radius, px+radius, py+radius),
                                          "#ed2525")
            elif kind=="fencer" and state=="lunge":
                ux,uy=e["attack_dir"];vx,vy=-uy,ux
                ox,oy=e.get("l2_lunge_origin",(e["x"],e["y"]))
                is_active=e.get("l2_dashing",0.0)>0.0
                if not e.get("l2_fired",False):
                    reach=0.0
                    for step in range(1,181):
                        distance=step*12.0
                        if not self.point_is_walkable(ox+ux*distance,oy+uy*distance,6):
                            break
                        reach=distance
                    half_width=stats["fencer_projectile_radius"]
                    polygon([(ox+vx*half_width,oy+vy*half_width),(ox+ux*reach+vx*half_width,oy+uy*reach+vy*half_width),
                             (ox+ux*reach-vx*half_width,oy+uy*reach-vy*half_width),(ox-vx*half_width,oy-vy*half_width)],
                            "#e884ff", "gray50")
            elif kind=="fencer" and state=="spin":
                # Once spin pulses begin, remove the large warning circle;
                # only the independently spawned damage circles remain.
                if t<.6:
                    circle(e["x"],e["y"],stats["fencer_spin_radius"],"#e884ff","gray50")
                if .6<=t<3.6:
                    a=t*22;ux,uy=math.cos(a),math.sin(a)
                    length=stats["fencer_spin_radius"]*.9
                    polygon([(e["x"],e["y"]),(e["x"]+ux*length-uy*9,e["y"]+uy*length+ux*9),
                             (e["x"]+ux*length+uy*9,e["y"]+uy*length-ux*9),
                             (e["x"]-uy*9,e["y"]+ux*9)],"#560479","")
            if kind=="fencer":
                for proj in e.get("projectiles",[]):
                    if proj.get("kind")=="fencer":circle(proj["x"],proj["y"],stats["fencer_projectile_radius"],"#bc5de6","",outline="#ff65fc")

        # Hide only those cached visuals not emitted this frame (e.g. when
        # fireballs land or a lane leaves the viewport). All other graphics
        # remain visible without redundant Tcl state changes.
        for enemy_id, records in slasher_meta.items():
            objects = slasher_cache.get(enemy_id)
            if objects is None:
                continue
            for role, meta in records.items():
                if meta["visible"] and not meta["used"]:
                    self.canvas.itemconfigure(objects[role], state="hidden")
                    meta["visible"] = False

    def create_enemies(self):
        """Initial enemy population."""
        if getattr(self, "current_level", 1) == 2:
            return
        self.spawn_enemies_for_stages(range(0, STAGES_PER_CHECKPOINT))
        # The only tutorial enemy is at the south end of the side passage.
        for stage_id, rect, count in (
            (-2, self.tutorial_enemy_region, 1),
        ):
            self.stage_definitions.append({
                "index": stage_id, "type": "tutorial", "regions": [rect],
                "enemy_count": count, "unloaded": False,
            })
            self.spawn_enemies_for_stages({stage_id})


    def announce_loop_progress(self, number):
        """Show the milestone only after a real rubble/elevator transition."""
        self.loop_progress_count = max(0, int(number))
        self.loop_progress_suppressed = False
        if self.loop_progress_count > 0:
            self.loop_progress_elapsed = 0.0

    def reset_loop_progress(self):
        """Hide the showcase immediately on touching the ending trigger."""
        self.loop_progress_count = 0
        self.loop_progress_suppressed = True
        self.loop_progress_elapsed = 5.0
        for item in getattr(self, "loop_progress_items", []):
            self.canvas.itemconfigure(item, state="hidden")

    def create_loop_progress_ui(self):
        """Finite five-node HUD: four blue combat loops and orange finale."""
        self.loop_progress_items = []
        self.loop_progress_previous = None
        self.loop_progress_elapsed = 5.0
        self.loop_progress_count = 0
        self.loop_progress_suppressed = False
        u = self.ui_scale
        self.loop_progress_text = self.canvas.create_text(
            -1000, -1000, text="", fill="#ffffff",
            font=("Arial", max(22, int(31*u)), "bold"), state="hidden")
        self.loop_progress_items.append(self.loop_progress_text)
        # Five circular milestones and the connected, completed blue track.
        self.loop_progress_track = self.canvas.create_line(
            -1000,-1000,-900,-900,fill="#ffffff",width=max(6,int(11*u)),
            capstyle=tk.ROUND,state="hidden")
        self.loop_progress_items.append(self.loop_progress_track)
        self.loop_progress_completed = self.canvas.create_line(
            -1000,-1000,-900,-900,fill="#0739ff",width=max(6,int(11*u)),
            capstyle=tk.ROUND,state="hidden")
        self.loop_progress_items.append(self.loop_progress_completed)
        self.loop_progress_nodes=[]
        for i in range(5):
            item=self.canvas.create_oval(-1000,-1000,-900,-900,fill="#ffffff",
                outline="#000000",width=max(3,int(4*u)),state="hidden")
            self.loop_progress_nodes.append(item)
            self.loop_progress_items.append(item)
        self.loop_progress_arrow=self.canvas.create_polygon(
            -1000,-1000,-900,-900,-950,-950,
            fill="#0039ff",outline="#000000",width=max(3,int(4*u)),state="hidden")
        self.loop_progress_items.append(self.loop_progress_arrow)

    def update_loop_progress_ui(self):
        if not hasattr(self, "loop_progress_items") or self.in_menu:
            return
        if ((self.current_level == 3 and (not self.endless_mode or not self.level3_road_active)) or
                self.current_level == 5 or
                getattr(self, "loop_progress_suppressed", False) or
                getattr(self, "loop_progress_count", 0) <= 0):
            for item in self.loop_progress_items:
                self.canvas.itemconfigure(item, state="hidden")
            return
        repetition = self.loop_progress_count
        position = min(4, max(0, repetition - 1))
        self.loop_progress_elapsed=min(5.0,self.loop_progress_elapsed+self.frame_dt)
        t=self.loop_progress_elapsed
        for item in self.loop_progress_items:
            self.canvas.itemconfigure(item,state="normal" if t<5.0 else "hidden")
        if t>=5.0:
            return
        if t<1.0:
            amount=t*t*(3-2*t)
        elif t<4.0:
            amount=1.0
        else:
            q=5.0-t
            amount=q*q*(3-2*q)
        u=self.ui_scale
        # Level 3 uses a resized 1500x1800 viewport; main_size is no
        # longer its horizontal midpoint once the road camera activates.
        center_x=(self.level3_view_width * .5 if self.current_level == 3
                  and self.level3_road_active else self.main_size * .5)
        y=-70*u+amount*135*u
        if self.endless_mode:
            for item in self.loop_progress_items:
                self.canvas.itemconfigure(item,state="hidden")
            self.canvas.itemconfigure(self.loop_progress_text,state="normal",
                 text=f"{self.tr('round_label')} {repetition}")
            self.canvas.coords(self.loop_progress_text,center_x,y)
            self.canvas.tag_raise(self.loop_progress_text)
            return
        self.canvas.itemconfigure(self.loop_progress_text,state="hidden")
        dx=68*u
        r=15*u
        xs=[center_x+(i-2)*dx for i in range(5)]
        self.canvas.coords(self.loop_progress_track,xs[0],y,xs[-1],y)
        done=min(4,max(0,position))
        self.canvas.coords(self.loop_progress_completed,xs[0],y,xs[done],y)
        for i,item in enumerate(self.loop_progress_nodes):
            self.canvas.coords(item,xs[i]-r,y-r,xs[i]+r,y+r)
            self.canvas.itemconfigure(item,fill=("#ff8100" if i==4 else
                 "#0739ff" if i<=position else "#ffffff"))
        x=xs[done]
        self.canvas.coords(self.loop_progress_arrow,x,y+28*u,x-19*u,y+62*u,x+19*u,y+62*u)
        for item in self.loop_progress_items:
            self.canvas.tag_raise(item)

    def create_combat_hud(self):
        """Create health icons and the fixed bottom-left enemy status panel."""
        u = self.ui_scale
        left = max(17, int(24 * u))
        r = 18 * u
        # Align hearts over the enemy bar, clear of its border.
        top = self.main_size - 53*u - 23*u - 5*u - 2*r - 23*u
        for i in range(self.player_max_health):
            cx = left + r + i * 2.8 * r
            cy = top + r
            # Construct each heart as one smooth polygon for easy recoloring.
            coords = []
            for step in range(101):
                theta = 2 * math.pi * step / 100
                hx = 16 * math.sin(theta) ** 3 / 18
                hy = -(13 * math.cos(theta) - 5 * math.cos(2*theta)
                       - 2 * math.cos(3*theta) - math.cos(4*theta)) / 18
                coords.extend((cx + r*hx, cy + r*hy))
            self.health_heart_items.append(self.canvas.create_polygon(
                coords, fill="#f71922", outline="#9e070f", width=max(1, int(2*u)), smooth=True))
        # Save the resting positions; the HUD slides in as one unit.
        self.combat_hud_heart_base = {item: self.canvas.coords(item)[:] for item in self.health_heart_items}
        self.combat_hud_slide = 0.0
        self.combat_hud_offset = self.main_size * 0.20
        self.update_health_hud()

    def update_health_hud(self):
        for i, item in enumerate(self.health_heart_items):
            active = i < self.player_health
            self.canvas.itemconfigure(item,
                fill="#f71922" if active else "#6a6a6a",
                outline="#a20912" if active else "#3d3d3d")
        # Only the manual invincibility toggle (key 3) changes the outline
        # to red. Damage immunity is independent and must never recolor it.
        outer_color = "#CE2029" if self.player_invincible else PLAYER_OUTER
        inner_color = PLAYER_INNER
        if self.player_hit_flash_remaining > 0.0:
            strength = 0.65 * clamp(
                self.player_hit_flash_remaining / PLAYER_HIT_FLASH_TIME, 0.0, 1.0)
            outer_color = blend_color(outer_color, "#ffffff", strength)
            inner_color = blend_color(inner_color, "#ffffff", strength)
        self.canvas.itemconfigure(self.player_inner, fill=inner_color)
        self.canvas.itemconfigure(self.player_outer, fill=outer_color)

    def update_enemy_bar(self):
        """Show active encounters in Levels 1, 2, and 4; never in Level 3."""
        for item in self.enemy_bar_items:
            self.canvas.delete(item)
        self.enemy_bar_items.clear()
        if self.current_level in (3,5):
            # Levels 3 and 5 have their own encounter display.
            # Level 3 uses the ROAD LOOP counter, not the enemy-left bar.
            # Avoid creating and immediately hiding new Canvas shapes each frame.
            self.canvas.itemconfigure(self.enemy_left_text, text="", state="hidden")
            return
        displayed_stages = self.active_enemy_stage_ids
        if self.current_level == 4 and getattr(self, "level4_loops_unlocked", False):
            # All four arenas of the same loop spawn together, so show the
            # entire batch (four Sentries + twelve regular enemy bodies).
            # The arrow and encounter AI still use active_enemy_stage_ids.
            displayed_stages = {a["stage_id"] for a in getattr(self, "level4_arenas", [])}
        enemies = [e for e in self.enemies if e.get("stage") in displayed_stages
                   or (self.current_level == 1 and not self.tutorial_enemy_defeated
                       and e.get("stage") == -2)]
        if self.current_level in (2,4):
            groups={}
            for e in enemies:
                # A missing/None group_id means an independent enemy. Only
                # an actual Swarm group ID is shared by multiple bodies.
                gid=e.get("group_id") or id(e)
                groups.setdefault(gid,[]).append(e)
            enemies=[dict(kind=es[0]["kind"],alive=any(v.get("alive") for v in es)) for es in groups.values()]
        order = {"close":0,"swarm":1,"fencer":2,"slasher":3,
                 "ranged":4,"tutorial":5,"sentry":6}
        enemies.sort(key=lambda e: (not e.get("alive", True), order.get(e.get("kind"), 3)))
        total = len(enemies)
        remaining = sum(bool(e.get("alive", True)) for e in enemies)
        u = self.ui_scale
        x = 20*u
        width = min(self.main_size * 0.64, 460*u)
        h = 23*u
        bottom = (self.level3_view_height if self.current_level == 3
                  and self.level3_road_active else self.main_size)-53*u
        y = bottom-h
        colors = {"close": "#25b932", "ranged": "#ddb124", "tutorial": "#25b932",
                  "swarm":"#F4C2C2","slasher":"#dde327","fencer":"#a552ff",
                  "sentry":"#fff200"}
        if self.current_level in BRAWLER_RANGER_LEVELS:
            colors["ranged"] = LEVEL1_RANGER_BODY
        def add(item):
            self.enemy_bar_items.append(item)
        add(self.canvas.create_rectangle(x-5*u,y-5*u,x+width+5*u,bottom+5*u,
                                         fill="#141414",outline="#777777",width=max(1,int(2*u))))
        if total:
            segment = width/total
            for index,e in enumerate(enemies):
                sx=x+index*segment
                ex=x+(index+1)*segment
                color = colors.get(e.get("kind"), "#9c9c9c") if e.get("alive",True) else "#777777"
                add(self.canvas.create_rectangle(sx,y,ex,bottom,fill=color,outline=""))
        else:
            add(self.canvas.create_rectangle(x,y,x+width,bottom,fill="#777777",outline=""))
        for marker in range(1, max(1,total)):
            sx=x+marker*width/max(1,total)
            add(self.canvas.create_line(sx,y-3*u,sx,y+5*u,fill="black",width=max(2,int(3*u))))
        self.canvas.itemconfigure(self.enemy_left_text, text="", state="hidden")

    def update_combat_hud_slide(self):
        """Slide hearts and enemy bar in from below, then retract at the ending."""
        if not hasattr(self, "combat_hud_heart_base"):
            return
        if self.current_level == 2:
            visible = (getattr(self, "level2_loop_index", 0) >= 1
                       and not getattr(self, "level2_is_ending_layout", False))
        elif self.current_level == 4:
            visible = (not getattr(self,"level4_ending_reached",False)
                       and not self.level_completed)
        elif self.current_level == 5:
            visible = bool(getattr(self,'level5_arena_entered',False))
        else:
            visible = (bool(getattr(self, "level3_road_active", False))
                       if self.current_level == 3 else
                       bool(getattr(self, "tutorial_enemy_defeated", False)))
            # The Level 1 ending can be generated ahead of time: only retract
            # when the player has actually reached its floor.
            if visible and self.ending_area is not None:
                visible = not any(
                    owner == "ending_area" and x1 <= self.player_x <= x2
                    and y1 <= self.player_y <= y2
                    for (x1,y1,x2,y2),owner in zip(self.floor_rects,self.floor_owners))
        target = 1.0 if visible else 0.0
        step = self.frame_dt / 0.65
        if self.combat_hud_slide < target:
            self.combat_hud_slide = min(target, self.combat_hud_slide + step)
        else:
            self.combat_hud_slide = max(target, self.combat_hud_slide - step)
        progress = self.combat_hud_slide
        eased = progress * progress * (3 - 2 * progress)
        shift = self.combat_hud_offset * (1 - eased)
        for index, (item,base) in enumerate(self.combat_hud_heart_base.items()):
            if self.current_level==5 and getattr(self,'level5_arena_entered',False):
                # 2 hearts as a centered row at the bottom of the new viewport.
                u=self.ui_scale
                xmin,xmax=min(base[0::2]),max(base[0::2])
                ymin,ymax=min(base[1::2]),max(base[1::2])
                center_x=(xmin+xmax)*.5;center_y=(ymin+ymax)*.5
                target_x=self.level3_view_width*.5+(index-(len(self.health_heart_items)-1)/2.0)*50*u
                target_y=self.level3_view_height-48*u
                off_x=target_x-center_x
                off_y=target_y-center_y+shift
                self.canvas.coords(item,*[v+(off_x if i%2==0 else off_y)
                    for i,v in enumerate(base)])
            else:
                self.canvas.coords(item, *[v + (shift if i % 2 else 0)
                                            for i,v in enumerate(base)])
        for item in self.enemy_bar_items:
            self.canvas.move(item, 0, shift)

    def update_player_health(self):
        if self.death_phase is not None or self.in_menu:
            return
        dt = self.frame_dt
        self.player_post_regen_penalty_timer = max(
            0.0, self.player_post_regen_penalty_timer - dt)
        if self.player_health == self.player_max_health:
            self.full_health_streak += dt
        else:
            self.full_health_streak = 0.0
        old_immunity = self.player_damage_immunity
        old_flash = self.player_hit_flash_remaining
        self.player_damage_immunity = max(0.0, self.player_damage_immunity - dt)
        self.player_hit_flash_remaining = max(0.0, old_flash - dt)
        if old_flash > 0.0 or (old_immunity > 0.0 and self.player_damage_immunity == 0.0):
            self.update_health_hud()
        if self.player_health < self.player_max_health:
            self.player_time_since_hit += dt
            if self.player_time_since_hit >= 10.0:
                self.player_health += 1
                self.player_time_since_hit = 0.0
                self.player_post_regen_penalty_timer = 2.0
                self.update_health_hud()

    def get_enemy_left_count(self):
        return sum(
            1
            for enemy in self.enemies
            if (
                enemy.get("alive", True)
                and enemy.get("stage")
                in self.active_enemy_stage_ids
            )
        )


    def enemy_attack_values(self, enemy=None):
        d = (enemy.get("boss_spawn_difficulty", self.difficulty) if enemy is not None
             else self.difficulty)
        return {
            "dash_prep": max(0.5, 2.5 - 0.1*d),
            "slash_range": clamp(125 + 5*d, 90, 375),
            "slash_angle": clamp(90 + 5*d, 45, 240),
            "slash_prep": max(0.5, 3.0 - 0.1*d),
            "close_cooldown": max(0.0, 2.1 - 0.15*d),
            # Ranger cooldown begins AFTER its attack/dodge finishes.
            # The warning lasts the full highlight duration before launch.
            "ranged_cooldown": max(0.0, 2.0 - 0.05*d),
            "ranged_highlight": max(0.5, 2.0 - 0.05*d),
            "impact_radius": max(50.0, 100 + 5*d),
            "alert_range": clamp(500 + 25*d, 300, 1000),
        }

    def scaled_enemy_health(self, base_health):
        """Gain one HP per full +5 difficulty, lose one per full -5.

        Truncating toward zero ensures -1 through -4 don't count as -5.
        The health cap applies to each enemy, including swarm members.
        """
        steps = math.trunc(self.difficulty / 5)
        return max(1, min(9, int(base_health) + steps))

    def sentry_difficulty_stats(self, difficulty=None):
        """Sentry stats derived from difficulty; keep all min/max caps.

        5D / 10D mean one step per five/ten whole difficulty points.
        Use truncation toward zero, consistent with ordinary enemy scaling.
        Durations and shot counts are captured at each attack's start, so
        adjustments mid-cast affect the NEXT attack rather than the current one.
        """
        d = self.difficulty if difficulty is None else int(difficulty)
        five_d = math.trunc(d / 5)
        ten_d = math.trunc(d / 10)
        sweep_duration = clamp(5.0 - five_d * 0.5, 3.0, 7.0)
        return {
            "health": int(max(0, 16 + five_d * 2)),
            "sweep_warning": clamp(3.0 - d * 0.1, 1.0, 6.0),
            "sweep_angle": clamp(30.0 + d * 1.5, 15.0, 75.0),
            "sweep_duration": sweep_duration,
            "sweep_beams": int(round(10.0 * sweep_duration)),
            "sweep_variance": clamp(30.0 + d * 1.5, 15.0, 75.0) * 0.5,
            "chain_count": int(clamp(3 + ten_d, 2, 6)),
            "chain_warning": clamp(1.5 - d * 0.05, 0.5, 2.5),
        }

    def award_clean_loop_difficulty(self):
        """Finish a combat loop: +3 only when no damage was taken in it.

        A death (including a manual pause-menu respawn) disqualifies the
        current loop. Start monitoring the next loop immediately afterward.
        """
        if not self.loop_took_damage:
            self.change_difficulty(3)
        self.loop_took_damage = False

    def record_quick_respawn_death(self, manual_respawn=False):
        """Every third actual death within 10 gameplay seconds of respawn is -3.

        The initial death of a new run is not a quick *respawn* death. A
        manual pause-menu respawn is never counted and breaks the streak.
        """
        elapsed = self.seconds_since_respawn
        self.seconds_since_respawn = None
        if manual_respawn:
            self.quick_respawn_death_streak = 0
            return
        if elapsed is not None and elapsed < 10.0:
            self.quick_respawn_death_streak += 1
            if self.quick_respawn_death_streak >= 3:
                self.quick_respawn_death_streak = 0
                self.change_difficulty(-3)
        else:
            self.quick_respawn_death_streak = 0

    def change_difficulty(self, amount):
        """Change difficulty and rescale surviving enemies' maximum HP.

        Preserve each enemy's already-inflicted damage rather than restoring
        health whenever difficulty crosses a five-point threshold.
        """
        previous = self.difficulty
        self.difficulty += int(amount)
        if self.difficulty != previous:
            self.log_difficulty_change()
        self.refresh_cheat_panel()
        ordinary_health_changed = math.trunc(previous / 5) != math.trunc(self.difficulty / 5)
        sentry_health = self.sentry_difficulty_stats()["health"]
        for enemy in getattr(self, "enemies", []):
            if not enemy.get("alive", True):
                continue
            if enemy.get("kind") == "level5_boss":
                # Boss stays at fixed 100 HP regardless of difficulty.
                continue
            if enemy.get("boss_spawn_group") is not None:
                # Smash summons retain their effective spawn-time difficulty.
                continue
            if enemy.get("kind") == "sentry":
                # A live Sentry scales every 3 difficulty; preserve damage taken.
                previous_max = enemy.get("max_hp", sentry_health)
                if previous_max != sentry_health:
                    damage_taken = max(0, previous_max - enemy.get("hp", previous_max))
                    enemy["max_hp"] = sentry_health
                    enemy["hp"] = max(0, sentry_health - damage_taken)
                continue
            if not ordinary_health_changed:
                continue
            base = enemy.get("base_hp", 3 if enemy.get("kind") == "swarm" else 6)
            previous_max = enemy.get("max_hp", max(1, min(9, base + math.trunc(previous / 5))))
            next_max = self.scaled_enemy_health(base)
            damage_taken = max(0, previous_max - enemy.get("hp", previous_max))
            enemy["base_hp"] = base
            enemy["max_hp"] = next_max
            enemy["hp"] = max(1, next_max - damage_taken)

    def kill_enemy(self, enemy):
        """Mark an enemy defeated and apply its existing death effects."""
        if not enemy.get("alive", True):
            return

        enemy["alive"] = False
        if enemy.get("kind") == "level5_boss":
            enemy["boss_dash"] = None
            enemy["boss_splatter"] = None
            enemy["boss_grid"] = None
            enemy["boss_cut"] = None
            enemy["boss_smash"] = None
            enemy["color_key"] = enemy["boss_color"] = None
            enemy["attack"] = None
            enemy["projectiles"].clear()
            enemy["vx"] = enemy["vy"] = 0.0
            enemy["move_time"] = 0.0
            enemy["death_time"] = 0.0
            self.level5_boss_spark(enemy["x"],enemy["y"],"#a020f0",35,260.0)
            if self.current_level == 5 and self.death_phase is None:
                self.unlock_level5_exit()
            return
        if self.current_level == 4:
            for protector in self.enemies:
                if protector.get("kind") != "sentry":
                    continue
                links = protector.get("sentry_guard_links", {})
                for key, item in list(links.items()):
                    if protector is enemy or key == id(enemy):
                        self.canvas.delete(item)
                        getattr(self, "sentry_guard_line_items", set()).discard(item)
                        del links[key]
        if self.current_level in (2,3,4) and enemy.get("kind") == "fencer":
            # Cancel all lingering spin pulses and warning/damage visuals on death.
            enemy["l2_spin_pulses"] = []
            enemy["l2_dashing"] = 0.0
        if self.current_level in (2,3,4) and enemy.get("kind") == "swarm":
            # Fixed, rotated square: short warning, then a five-second hazard.
            if not hasattr(self,"level2_corpse_hazards"):self.level2_corpse_hazards=[]
            self.level2_corpse_hazards.append({"x":enemy["x"],"y":enemy["y"],
                "angle":random.uniform(-math.pi/2,math.pi/2),"elapsed":0.0,"hit_delay":0.0,
                "size":self.level2_scaled_stats()["swarm_death_size"]})
        # Unified difficulty rule for Levels 1-4. Only defeats made after
        # ten continuous seconds at full health qualify. Three members of
        # the same Swarm pack collectively count as ONE defeated enemy;
        # credit the pack on the last living member's death.
        if (self.player_health == self.player_max_health
                and self.full_health_streak >= 10.0):
            qualifies = True
            if enemy.get("kind") == "swarm" and enemy.get("group_id") is not None:
                group_id = enemy["group_id"]
                qualifies = not any(
                    other is not enemy and other.get("alive", True)
                    and other.get("kind") == "swarm"
                    and other.get("group_id") == group_id
                    for other in self.enemies)
            if qualifies:
                self.full_health_kill_units = getattr(self, "full_health_kill_units", 0) + 1
                if self.full_health_kill_units >= 5:
                    self.full_health_kill_units -= 5
                    self.change_difficulty(1)
        if enemy.get("kind") == "sentry":
            # The sentry remains on its plinth as a full-size, stationary dark-gray corpse.
            enemy["attack"] = None
            enemy["attack_time"] = 0.0
            enemy["projectiles"].clear()
            enemy["sentry_beams"].clear()
            enemy["sentry_chain_zones"].clear()
            enemy.get("sentry_lingering_chains", []).clear()
            enemy["sentry_sweep_warning"] = []
            enemy["sentry_guarded"] = False
            enemy["death_time"] = 0.0
            enemy["death_vx"] = enemy["death_vy"] = 0.0
            enemy["vx"] = enemy["vy"] = 0.0
            enemy["move_time"] = 0.0
            # Decorative death only: one fading gray shockwave and exactly
            # ten yellow -> black debris pieces, independent of wall impacts.
            self.start_sentry_death_effect(enemy)
            cannon = enemy.get("sentry_cannon_item")
            if cannon is not None:
                self.canvas.itemconfigure(cannon, fill="#161616", outline="#040404")
            return
        enemy["attack"] = None
        enemy["attack_hit_timer"] = 0.0
        enemy["attack_frozen_on_death"] = None
        enemy["projectiles"].clear()
        enemy["death_time"] = ENEMY_DEATH_DURATION

        dx = enemy["x"] - self.player_x
        dy = enemy["y"] - self.player_y

        base_angle = math.atan2(
            dy,
            dx
        )

        angle = base_angle + math.radians(
            random.uniform(
                -12.0,
                12.0
            )
        )

        speed = ENEMY_DEATH_SPEED * random.uniform(
            0.85,
            1.10
        )

        enemy["death_vx"] = math.cos(angle) * speed
        if (self.current_level >= 3
                and enemy.get("stage") in getattr(self, "level3_tutorial_stage_ids", set())
                and all(not e.get("alive", True) for e in self.enemies
                        if e.get("stage") in getattr(self, "level3_tutorial_stage_ids", set()))):
            self.open_level3_right_path()
        enemy["death_vy"] = math.sin(angle) * speed
        enemy["vx"] = 0.0
        enemy["vy"] = 0.0
        enemy["move_time"] = 0.0


    def point_inside_floor(self, x, y):
        """Return True if a point is inside any generated floor rectangle."""
        for rect in self.floor_rects:
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                return True
        return False

    def point_is_walkable(self, x, y, radius):
        floor_rects = self.floor_rects
        checkpoints = self.checkpoints

        def inside(px, py):
            # Level 2 decorative doors and depth-wall layers are visual only.
            # The walkable floor geometry still defines the actual map edges.
            if getattr(self, "tutorial_active", False):
                # The wide pavement outside the rubble is decorative only.
                # Keep the player inside the tighter central walkable width.
                if 1985 <= py <= 2320 and abs(px) > getattr(
                    self, "tutorial_room1_play_half", float("inf")
                ):
                    return False
                for rect in getattr(self, "tutorial_room1_blockers", []):
                    if (rect[0] <= px <= rect[2]
                            and rect[1] <= py <= rect[3]):
                        return False
            end = self.ending_area
            if end is not None:
                left, top, right, bottom = end["building_bounds"]
                # The final building is solid: the gate is a finish marker,
                # not a walkable corridor into the structure.
                if left <= px <= right and top <= py <= bottom:
                    return False
                # Side-arm rubble blocks passage at the same locations as
                # the decorative piles, not just at the far outside edges.
                for x1, y1, x2, y2 in end["side_blockers"]:
                    if x1 <= px <= x2 and y1 <= py <= y2:
                        return False
            for rect in getattr(self, "level2_custom_blockers", []):
                if rect[0] <= px <= rect[2] and rect[1] <= py <= rect[3]:
                    return False
            for checkpoint in checkpoints:
                blocker = checkpoint["blocker_rect"]
                stripe = checkpoint["stripe_rect"]

                if (
                    not checkpoint["unlocked"]
                    and blocker[0] <= px <= blocker[2]
                    and blocker[1] <= py <= blocker[3]
                ):
                    return False

                if (
                    checkpoint.get("active", True)
                    and checkpoint["unlocked"]
                    and stripe[0] <= px <= stripe[2]
                    and stripe[1] <= py <= stripe[3]
                ):
                    return False

            for x1, y1, x2, y2 in floor_rects:
                if x1 <= px <= x2 and y1 <= py <= y2:
                    return True

            return False

        if not inside(x, y):
            return False
        if not inside(x + radius, y):
            return False
        if not inside(x - radius, y):
            return False
        if not inside(x, y + radius):
            return False
        if not inside(x, y - radius):
            return False

        diagonal = radius * 0.70710678

        if not inside(x + diagonal, y + diagonal):
            return False
        if not inside(x + diagonal, y - diagonal):
            return False
        if not inside(x - diagonal, y + diagonal):
            return False
        if not inside(x - diagonal, y - diagonal):
            return False

        return True


    def debug_clear_current_loop(self):
        """K: defeat the active loop and move to its exit when one exists.

        Level 4 counts all four arenas as ONE loop; Level 3's road section
        is the currently active encounter. This deliberately uses kill_enemy
        so enemy visuals, corpses and on-death effects remain consistent.
        """
        if (self.in_menu or self.death_phase is not None or self.level_completed
                or self.level_exit_phase is not None):
            return 0

        level = self.current_level
        targets = []
        exit_rect = None
        if level == 4:
            if getattr(self, "level4_pending_transition", None) is not None:
                self.complete_level4_area_transition(force=True)
            if getattr(self, "level4_ending_region", None) is not None:
                exit_rect = self.level4_ending_region
            elif getattr(self, "level4_loops_unlocked", False) and getattr(self, "level4_arenas", None):
                ids = {arena["stage_id"] for arena in self.level4_arenas}
                targets = [e for e in self.enemies if e.get("alive", True) and e.get("stage") in ids]
                gate = getattr(self, "level4_current_loop_gate", None)
                if gate is not None and not gate.get("open", False):
                    exit_rect = gate["blue_rect"]
                # Move the progression tracker directly to the last arena.
                # Otherwise it would need four separate game-loop frames to
                # notice all four encounters were cleared.
                self.level4_active_index = len(self.level4_arenas) - 1
                self.active_enemy_stage_ids = {self.level4_arenas[-1]["stage_id"]}
            else:
                targets = [e for e in self.enemies if e.get("alive", True) and e.get("stage") == 400]
                # Starter is an exception: defeating its Sentry opens the gate.
                # Do not teleport to a loop gate before that loop exists.
        elif level == 3:
            if getattr(self, "level3_road_active", False) and self.level3_road_sections:
                section = self.level3_road_sections[self.level3_road_stage]
                targets = [e for e in self.enemies if e.get("alive", True)
                           and e.get("stage") == section["stage_id"]]
                if (not self.endless_mode and
                        self.level3_road_stage == LEVEL3_ROAD_COMBAT_SECTIONS):
                    exit_rect = getattr(self, "level3_ending_exit_rect", None)
            else:
                targets = [e for e in self.enemies if e.get("alive", True) and
                           e.get("kind") == "tutorial"]
        elif level == 2:
            targets = [e for e in self.enemies if e.get("alive", True)]
            exit_rect = (getattr(self, "level2_end_region", None) if getattr(self, "level2_is_ending_layout", False)
                         else getattr(self, "level2_elevator_red", None))
        elif level == 1:
            active = set(getattr(self, "active_enemy_stage_ids", set()))
            targets = [e for e in self.enemies if e.get("alive", True)
                       and (e.get("stage") in active or
                            (not self.tutorial_enemy_defeated and e.get("stage") == -2))]
            pending = [cp for cp in self.checkpoints if cp.get("active", True)
                       and not cp.get("unlocked", False)]
            if pending:
                exit_rect = pending[0].get("blue_rect")
            elif self.ending_area is not None:
                area = self.ending_area
                exit_rect = (area["side_blockers"][0][2], area["cross_top"],
                             area["side_blockers"][1][0], area["finish_y"])
        else:
            return 0

        for enemy in list(targets):
            if enemy.get("alive", True):
                self.kill_enemy(enemy)

        if exit_rect is not None:
            self.player_x, self.player_y = rect_center(exit_rect)
            self.dash_remaining = 0.0
            self.mouse_held = False
        # Keep the bar/arrow correct even before the next game frame.
        if targets:
            self.update_enemy_bar()
        return len(targets)

    def cheat_damage_level5_boss(self):
        """K in Level 5: clear Smash summons and remove 10% of boss HP.

        Just like the other cheats, this only works while the borderless
        cheat window is visible. It can clear allies even when the boss is
        invulnerable; boss damage bypasses the color/ally shield.
        """
        if (self.current_level != 5 or not self.cheat_panel_is_visible()
                or self.death_phase is not None
                or not getattr(self, 'level5_arena_entered', False)):
            return False

        summons = [enemy for enemy in self.enemies
                   if enemy.get('alive', False)
                   and enemy.get('boss_spawn_group') is not None]
        for enemy in summons:
            self.kill_enemy(enemy)
        if summons:
            self.update_enemy_bar()

        boss = getattr(self, 'level5_boss', None)
        if boss is not None and boss.get('alive', False):
            boss['hp'] = max(0, boss['hp'] - max(1, int(round(boss['max_hp'] * .10))))
            boss['body_hit_flash_remaining'] = ENEMY_BODY_HIT_FLASH_TIME
            if boss['hp'] == 0:
                self.kill_enemy(boss)
            self.update_level5_boss_hud()
            return True
        return bool(summons)

    def on_key_press(self, event):
        key = event.keysym.lower()

        # Ctrl+, is the force-quit shortcut (Escape no longer exits).
        # Tkinter's Control modifier is 0x0004 in event.state.
        if key == "comma" and (getattr(event, "state", 0) & 0x0004):
            self.quit_game()
            return "break"

        # P toggles pause only from the three-button panel; confirmation screens
        # require Yes/No. A held P key must not repeatedly toggle the menu.
        if key == "p":
            if not self.pause_key_held:
                self.pause_key_held = True
                if self.paused:
                    if self.pause_confirmation == "main":
                        self.resume_game()
                elif not self.in_menu and self.menu_transition_phase is None:
                    self.pause_game()
            return

        if self.in_menu or self.menu_transition_phase is not None:
            if (self.in_menu and self.menu_transition_phase is None
                    and self.menu_page == "main"
                    and (key in ("period", "kp_decimal", "decimal")
                         or getattr(event, "char", "") == ".")
                    and not self.cheat_toggle_held):
                self.cheat_toggle_held = True
                self.toggle_menu_level_select()
            return

        # The period key independently toggles the cheat window, including
        # while paused. The pause panel stays open and gameplay stays frozen.
        if key in ("period", "kp_decimal", "decimal") or getattr(event, "char", "") == ".":
            now = time.monotonic()
            if not self.cheat_toggle_held and now - self.cheat_toggle_last_time >= 0.18:
                self.cheat_toggle_held = True
                self.cheat_toggle_last_time = now
                self.toggle_cheat_panel()
            return

        # Keep game actions/cheat effects frozen during pause; only the two
        # panel toggles P and period are accepted above.
        if self.paused:
            return

        if key in ("i", "o", "k", "m"):
            # Cheat shortcuts have no effect when the panel is closed.
            if self.cheat_panel_is_visible() and key not in self.cheat_held_keys:
                self.cheat_held_keys.add(key)
                if key == "i":
                    self.change_difficulty(1)
                elif key == "o":
                    self.change_difficulty(-1)
                elif key == "k":
                    if self.current_level == 5:
                        self.cheat_damage_level5_boss()
                    else:
                        self.debug_clear_current_loop()
                elif key == "m":
                    self.player_invincible = not self.player_invincible
                    self.update_health_hud()
                    self.refresh_cheat_panel()
                    print(f"Player invincibility: {'ON' if self.player_invincible else 'OFF'}")
            return

        if self.death_phase is not None:
            return

        if key == "r":
            # Manual reload: only when the magazine is not already full.
            # Set ammo to zero immediately and begin a full reload.
            if (
                self.ammo_current < self.ammo_max
                and not self.reloading
            ):
                self.ammo_current = 0
                self.reloading = True
                self.reload_remaining = RELOAD_TIME
                self.shot_cooldown_remaining = 0.0
                self.update_ammo_display()
                self.update_status_bar()

            return

        if key == "space":
            self.tutorial_space_held = True
            if self.dash_cooldown_remaining <= 0 and self.dash_remaining <= 0:
                dx = int("d" in self.keys_down or "right" in self.keys_down) - int("a" in self.keys_down or "left" in self.keys_down)
                dy = int("s" in self.keys_down or "down" in self.keys_down) - int("w" in self.keys_down or "up" in self.keys_down)
                if dx or dy:
                    length = math.hypot(dx, dy)
                    self.dash_dir_x, self.dash_dir_y = dx / length, dy / length
                    self.dash_remaining = DASH_DURATION
                    self.dash_cooldown_remaining = DASH_COOLDOWN
                    self.dash_trail_timer = 0.0
            return

        # Movement keys only move the player. Dashing is activated by Space
        # while a movement key is held, not by double-tapping a direction.
        self.keys_down.add(key)


    def on_key_release(self, event):
        key = event.keysym.lower()
        if key == "p":
            self.pause_key_held = False
        if key == "space":
            self.tutorial_space_held = False
        self.keys_down.discard(key)
        if key in ("period", "kp_decimal", "decimal") or getattr(event, "char", "") == ".":
            self.cheat_toggle_held = False
        self.cheat_held_keys.discard(key)

    def on_left_press(self, event=None):
        if self.paused:
            return "break"
        if (event is not None and event.widget is self.canvas
                and self.pause_button_available()
                and 12 <= event.x <= 72 and 12 <= event.y <= 72):
            self.pause_game()
            return "break"
        if self.in_menu or self.menu_transition_phase is not None or not self.game_started or self.death_phase is not None:
            return
        self.mouse_held = True
        self.try_fire_weapon()

    def on_left_release(self, event=None):
        if self.in_menu or self.menu_transition_phase is not None or not self.game_started:
            return
        self.mouse_held = False

    def on_right_press(self, event=None):
        if self.paused or self.in_menu or self.menu_transition_phase is not None or not self.game_started:
            return "break"
        self.right_mouse_held = True
        if self.current_level >= 3:
            self.start_bullet_swap()
        return "break"

    def on_right_release(self, event=None):
        self.right_mouse_held = False
        return "break"

    def weapon_color_value(self, color_key):
        """Appearance-only mapping: hit detection still uses red/blue keys."""
        if self.colorblind_mode:
            return COLORBLIND_BULLET_BLUE if color_key == "blue" else COLORBLIND_BULLET_RED
        return COLOR_BULLET_BLUE if color_key == "blue" else COLOR_BULLET_RED

    def active_weapon_color_value(self):
        return self.weapon_color_value(self.current_bullet_color)

    def start_bullet_swap(self):
        if (self.current_level < 3 or self.weapon_swap_remaining > 0
                or self.weapon_swap_cooldown_remaining > 0):
            return
        self.weapon_swap_cooldown_remaining = self.weapon_swap_duration
        if self.reloading:
            # A reload already disables shooting. Swap immediately with no
            # extra shot delay, but still impose a 0.25s repeat-click cooldown.
            self.current_bullet_color = (
                "blue" if self.current_bullet_color == "red" else "red")
        else:
            self.weapon_swap_remaining = self.weapon_swap_duration
            self.laser_hidden_remaining = self.weapon_swap_duration
            self.shot_cooldown_remaining = max(
                self.shot_cooldown_remaining, self.weapon_swap_duration)
        self.update_status_bar()

    def world_to_screen(self, world_x, world_y):
        center_x = self.death_camera_x if self.death_phase is not None and self.death_camera_x is not None else self.player_x
        center_y = self.death_camera_y if self.death_phase is not None and self.death_camera_y is not None else self.player_y
        return (
            self.player_center_x + (world_x - center_x) * self.world_to_pixel * self.camera_zoom,
            self.player_center_y + (world_y - center_y) * self.world_to_pixel * self.camera_zoom
        )

    def enforce_map_layers(self):
        """
        Explicit world draw order, bottom -> top:

            pathway
            pathway decoration
            dark grey pathway effect
            checkpoint blockage / yellow stripe
            enemies
            gun barrel / laser
            buildings
            fog
            player
            shot / dash effects

        The laser and buildings are intentionally below the fog so distance
        darkness affects them. HUD is raised separately above everything.
        """
        for item in getattr(self, "level2_background_items", []):
            self.canvas.tag_lower(item)
        if getattr(self,"current_level",1) == 5:
            # Put the entire stepped hole/wall stack under the walkable floors.
            # Reverse the lowering order so its last item (the black hole)
            # remains in front of the outward wall bands but behind the arena.
            for item in reversed(getattr(self,"level5_background_items",[])):
                self.canvas.tag_lower(item)
        # Only the fixed Level 3 entrance building belongs behind the walls
        # and street floor. Normal buildings and rubble keep their own layers.
        if getattr(self, "current_level", 1) in (3,4,5):
            for entry in getattr(self, "level3_scene_items", []):
                if "large_building" in entry["tags"]:
                    self.canvas.tag_raise(entry["item"])
        for item in getattr(
            self,
            "map_rect_items",
            []
        ):
            self.canvas.tag_raise(item)

        # The road is the first layer above the base pathway; the car is
        # immediately above the road, including its lane markings/curb.
        for item in getattr(self, "tutorial_road_items", []):
            self.canvas.tag_raise(item)
        for item in getattr(self, "tutorial_car_items", []):
            self.canvas.tag_raise(item)

        # Floor and crossed lines are the bottom WORLD layers. All scenery,
        # elevators, doors and walls are drawn above them.
        for item in getattr(self, "dark_pathway_effect_items", []):
            self.canvas.tag_raise(item)
        for item in getattr(self, "floor_decoration_items", []):
            self.canvas.tag_raise(item)

        for checkpoint in getattr(
            self,
            "checkpoints",
            []
        ):
            visuals = checkpoint.get("visuals")

            if visuals is None:
                continue

            self.canvas.tag_raise(
                visuals["stripe_bg"]
            )

            for item in visuals["stripe_items"]:
                self.canvas.tag_raise(item)

            for piece in visuals["block_items"]:
                self.canvas.tag_raise(
                    piece["item"]
                )

            for particle in visuals["particle_items"]:
                self.canvas.tag_raise(
                    particle["item"]
                )

        if getattr(self, "current_level", 1) in (3,4,5):
            for entry in getattr(self, "level3_scene_items", []):
                if "floor_detail" in entry["tags"]:
                    self.canvas.tag_raise(entry["item"])
            if self.current_level == 5:
                # Arena depth is redrawn in this group; raise the bridge LAST
                # so its fine lattice always crosses in front of the rim.
                for entry in self.level3_scene_items:
                    if "level5_mesh" in entry["tags"]:
                        self.canvas.tag_raise(entry["item"])
            if self.current_level == 4:
                # Loop 1's retained approach path overlaps the original
                # 200x200 Sentry plinth. Newly generated floor details would
                # otherwise cover it when the starter Sentry is defeated.
                # Draw the plinth last among floors, yet still beneath enemies,
                # attacks, fog and player. Do not remove it here: its scene
                # item and blocker are deleted only on the shared start/stripe
                # transition, along with the rest of the starter assets.
                for entry in self.level3_scene_items:
                    if "level4_start_sentry_enclosure" in entry["tags"]:
                        self.canvas.tag_raise(entry["item"])

        for enemy, (outer_item, inner_item) in zip(
            getattr(self, "enemies", []), getattr(self, "enemy_shapes", [])
        ):
            self.canvas.tag_raise(outer_item)
            self.canvas.tag_raise(inner_item)
            if enemy.get("cb_icon") is not None:
                self.canvas.tag_raise(enemy["cb_icon"])

        # Gun, breach, and laser are below fog so all receive the darkness effect.
        gun_barrel = getattr(
            self,
            "gun_barrel",
            None
        )

        gun_breach = getattr(
            self,
            "gun_breach",
            None
        )

        laser_line = getattr(
            self,
            "laser_line",
            None
        )

        if gun_barrel is not None:
            self.canvas.tag_raise(
                gun_barrel
            )

        if gun_breach is not None:
            self.canvas.tag_raise(gun_breach)
        if hasattr(self, "gun_breach_rear"):
            self.canvas.tag_raise(self.gun_breach_rear)

        if laser_line is not None:
            self.canvas.tag_raise(
                laser_line
            )

        # Only non-road tutorial scenery belongs in this higher layer.
        road_and_car = set(getattr(self, "tutorial_road_items", []))
        road_and_car.update(getattr(self, "tutorial_car_items", []))
        for item, _, _ in getattr(self, "tutorial_world_items", []):
            if item not in road_and_car:
                self.canvas.tag_raise(item)

        for item in getattr(self,"level2_elevator_doors",[]):
            self.canvas.tag_raise(item)
        for items in getattr(self, "level2_wall_items", []):
            self.canvas.tag_raise(items[0])
        for item in getattr(self, "level2_wall_band_items", []):
            self.canvas.tag_raise(item)
        for items in getattr(self, "level2_door_items", []):
            for item in items:
                self.canvas.tag_raise(item)
        for item,_,_ in getattr(self,"level2_elevator_items",[]):
            self.canvas.tag_raise(item)

        # Elevator floor is scenery: it must never cover the gun, moving
        # slide, laser, or player. Keep doors on their usual scenery layer.
        for weapon_item in (getattr(self,"laser_line",None),
                            getattr(self,"gun_barrel",None),
                            getattr(self,"gun_breach",None),
                            getattr(self,"gun_breach_rear",None)):
            if weapon_item is not None:
                self.canvas.tag_raise(weapon_item)

        # Buildings are also below fog.
        for items in getattr(
            self,
            "building_items",
            []
        ):
            for item in items:
                self.canvas.tag_raise(item)

        if getattr(self, "current_level", 1) in (3,4,5):
            for entry in getattr(self, "level3_scene_items", []):
                if not ({"floor_detail", "large_building"} & entry["tags"]):
                    self.canvas.tag_raise(entry["item"])

        for item, _ in getattr(self, "ending_items", []):
            self.canvas.tag_raise(item)

        darkness_overlay = getattr(
            self,
            "darkness_overlay",
            None
        )

        if darkness_overlay is not None:
            self.canvas.tag_raise(
                darkness_overlay
            )

        # Player stays clear above fog.
        player_outer = getattr(
            self,
            "player_outer",
            None
        )

        player_inner = getattr(
            self,
            "player_inner",
            None
        )

        if player_outer is not None:
            self.canvas.tag_raise(
                player_outer
            )

        if player_inner is not None:
            self.canvas.tag_raise(
                player_inner
            )

        # Momentary combat/movement feedback stays readable over the player.
        for tracer in getattr(
            self,
            "bullet_tracers",
            []
        ):
            self.canvas.tag_raise(
                tracer["item"]
            )

        for particle in getattr(
            self,
            "particles",
            []
        ):
            self.canvas.tag_raise(
                particle["item"]
            )

        for projectile in getattr(self, "bullet_projectiles", []):
            self.canvas.tag_raise(projectile["item"])
            self.canvas.tag_raise(projectile["base_item"])

        for trail in getattr(
            self,
            "dash_trails",
            []
        ):
            self.canvas.tag_raise(
                trail["outer"]
            )
            self.canvas.tag_raise(
                trail["inner"]
            )


    def update_map_visuals(self):
        if self.current_level == 5 and getattr(self,"level5_background_items",[]):
            outside=self.level5_background_items[0]
            width=max(self.level3_view_width,self.main_size)
            height=max(self.level3_view_height,self.main_size)
            # Outside the hole's wall bands is the solid #222222 environment.
            self.canvas.coords(outside,-5,-5,width+5,height+5)
            for item,points in self.level5_wall_background_entries:
                self.canvas.coords(item,*[v for wx,wy in points
                    for v in self.world_to_screen(wx,wy)])
            self.canvas.coords(self.level5_hole_item,
                *[v for wx,wy in self.level5_hole_polygon
                  for v in self.world_to_screen(wx,wy)])
        # --------------------------------------------------------
        # Walkable floor
        # --------------------------------------------------------
        for rect, item in zip(
            self.floor_rects,
            self.map_rect_items
        ):
            x1, y1 = self.world_to_screen(
                rect[0],
                rect[1]
            )

            x2, y2 = self.world_to_screen(
                rect[2],
                rect[3]
            )

            self.canvas.coords(
                item,
                x1, y1,
                x2, y2
            )

        if self.current_level in (3, 4, 5):
            self.update_level3_scene_items()

        # --------------------------------------------------------
        # Dark post-checkpoint pathway effect
        # --------------------------------------------------------
        for rect, owner, item in zip(
            self.floor_rects,
            self.floor_owners,
            self.dark_pathway_effect_items
        ):
            if (
                self.get_floor_color_for_owner(owner)
                == POST_CHECKPOINT_FLOOR_COLOR
            ):
                x1, y1 = self.world_to_screen(
                    rect[0],
                    rect[1]
                )

                x2, y2 = self.world_to_screen(
                    rect[2],
                    rect[3]
                )

                self.canvas.coords(
                    item,
                    x1, y1,
                    x2, y2
                )

                self.canvas.itemconfigure(
                    item,
                    state="normal"
                )
            else:
                self.canvas.itemconfigure(
                    item,
                    state="hidden"
                )

        # --------------------------------------------------------
        # Random pathway-floor decoration
        # --------------------------------------------------------
        for decoration, item in zip(
            self.floor_decorations,
            self.floor_decoration_items
        ):
            if getattr(self,"current_level",1) == 2 and decoration["type"] in ("line","diamond"):
                points = decoration["points"]
                xs = [p[0] for p in points]
                ys = [p[1] for p in points]
                # Only update geometry that overlaps the visible camera.
                camera_x = self.death_camera_x if self.death_phase is not None and self.death_camera_x is not None else self.player_x
                camera_y = self.death_camera_y if self.death_phase is not None and self.death_camera_y is not None else self.player_y
                margin = self.main_size/(2*max(0.01,self.world_to_pixel*self.camera_zoom))+100
                visible = not (max(xs)<camera_x-margin or min(xs)>camera_x+margin or max(ys)<camera_y-margin or min(ys)>camera_y+margin)
                if not visible:
                    self.canvas.itemconfigure(item,state="hidden")
                    continue
                self.canvas.itemconfigure(item,state="normal")
            if decoration["type"] == "line":
                coords = []

                for world_x, world_y in decoration["points"]:
                    screen_x, screen_y = self.world_to_screen(
                        world_x,
                        world_y
                    )
                    coords.extend([screen_x, screen_y])

                self.canvas.coords(
                    item,
                    *coords
                )

            elif decoration["type"] == "diamond":
                coords = []
                for wx, wy in decoration["points"]:
                    sx, sy = self.world_to_screen(wx, wy)
                    coords.extend((sx, sy))
                self.canvas.coords(item, *coords)

            elif decoration["type"] == "oval":
                x1, y1 = self.world_to_screen(
                    decoration["cx"] - decoration["rx"],
                    decoration["cy"] - decoration["ry"]
                )
                x2, y2 = self.world_to_screen(
                    decoration["cx"] + decoration["rx"],
                    decoration["cy"] + decoration["ry"]
                )

                self.canvas.coords(
                    item,
                    x1, y1,
                    x2, y2
                )

            else:
                rect = decoration["rect"]

                x1, y1 = self.world_to_screen(
                    rect[0],
                    rect[1]
                )
                x2, y2 = self.world_to_screen(
                    rect[2],
                    rect[3]
                )

                self.canvas.coords(
                    item,
                    x1, y1,
                    x2, y2
                )

        # --------------------------------------------------------
        # Level 2 background, walls, and blocked doorways
        # --------------------------------------------------------
        if getattr(self, "current_level", 1) == 2:
            self.update_level2_visuals()
            self.update_level2_elevator_visuals()
            self.update_level2_ending_scenery()

        # --------------------------------------------------------
        # Buildings as solid city blocks with subtle depth
        # --------------------------------------------------------
        for building, items in zip(
            self.building_rects,
            self.building_items
        ):
            base, layer1, layer2, roof = items

            x1, y1 = self.world_to_screen(
                building[0],
                building[1]
            )

            x2, y2 = self.world_to_screen(
                building[2],
                building[3]
            )

            world_cx, world_cy = rect_center(
                building
            )

            to_building_x = (
                world_cx - self.player_x
            )

            to_building_y = (
                world_cy - self.player_y
            )

            distance = math.hypot(
                to_building_x,
                to_building_y
            )

            if distance > 0.001:
                nx = to_building_x / distance
                ny = to_building_y / distance
            else:
                nx = 0.0
                ny = -1.0

            # Much smaller parallax shift than before. The building remains
            # one coherent block instead of looking like several displaced
            # copies of the same rectangle.
            roof_shift = (
                7.0
                + min(distance / 900.0, 1.0) * 5.0
            ) * self.ui_scale

            offset_x = nx * roof_shift
            offset_y = ny * roof_shift

            inset1 = max(
                8,
                int(round(13 * self.ui_scale))
            )

            inset2 = max(
                14,
                int(round(24 * self.ui_scale))
            )

            inset3 = max(
                20,
                int(round(35 * self.ui_scale))
            )

            # Full block silhouette.
            self.canvas.coords(
                base,
                x1, y1,
                x2, y2
            )

            # Recessed upper surfaces create depth without stretching the
            # whole building away from its footprint.
            self.canvas.coords(
                layer1,
                x1 + inset1,
                y1 + inset1,
                x2 - inset1,
                y2 - inset1
            )

            self.canvas.coords(
                layer2,
                x1 + inset2,
                y1 + inset2,
                x2 - inset2,
                y2 - inset2
            )

            self.canvas.coords(
                roof,
                x1 + inset3 + offset_x,
                y1 + inset3 + offset_y,
                x2 - inset3 + offset_x,
                y2 - inset3 + offset_y
            )

        # Explicitly restore the world draw order every frame so streamed
        # pathway rectangles can never cover buildings/checkpoint visuals.
        self.enforce_map_layers()


    def player_inside_rect(self, rect):
        if rect is None:
            return False

        return (
            rect[0] <= self.player_x <= rect[2]
            and rect[1] <= self.player_y <= rect[3]
        )

    def create_checkpoint_visuals(self):
        for checkpoint in self.checkpoints:
            if checkpoint.get("visuals") is not None:
                continue

            blue_item = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill="",
                outline="",
                width=0,
                state=(
                    "normal"
                    if checkpoint.get("active", True)
                    else "hidden"
                )
            )

            stripe_bg = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill="#ffe600",
                outline="#171717",
                width=max(1, int(round(2 * self.ui_scale))),
                state="hidden"
            )

            stripe_items = [
                self.canvas.create_polygon(
                    -1000, -1000,
                    -900, -1000,
                    -900, -900,
                    -1000, -900,
                    fill="#090909",
                    outline="",
                    state="hidden"
                )
                for _ in range(10)
            ]

            block_items = []
            bx1, by1, bx2, by2 = checkpoint["blocker_rect"]
            bw = bx2 - bx1
            bh = by2 - by1
            center_x = (bx1 + bx2) / 2
            center_y = (by1 + by2) / 2

            for ox, oy, width_scale, height_scale, angle in LEVEL1_RUBBLE_SLAB_SPECS:
                item = self.canvas.create_polygon(
                    -1000, -1000,
                    -900, -1000,
                    -900, -900,
                    -1000, -900,
                    fill="#303030",
                    outline="#050505",
                    width=max(2, int(round(3 * self.ui_scale)))
                )

                block_items.append({
                    "item": item,
                    "center_x": center_x + ox * bw,
                    "center_y": center_y + oy * bh,
                    "width": bw * width_scale,
                    "height": bh * height_scale,
                    "angle": angle,
                    "vx": 0.0,
                    "vy": 0.0,
                    "angular_v": 0.0,
                    "time": CHECKPOINT_EXPLOSION_DURATION,
                    "duration": CHECKPOINT_EXPLOSION_DURATION
                })

            checkpoint["visuals"] = {
                "blue_item": blue_item,
                "stripe_bg": stripe_bg,
                "stripe_items": stripe_items,
                "block_items": block_items,
                "particle_items": []
            }

    def rebuild_world_visuals(self):
        """Rebuild floor/building/decoration Canvas items after old stages unload."""
        for item in getattr(self, "map_rect_items", []):
            self.canvas.delete(item)

        for item in getattr(
            self,
            "dark_pathway_effect_items",
            []
        ):
            self.canvas.delete(item)

        for item in getattr(self, "floor_decoration_items", []):
            self.canvas.delete(item)

        for items in getattr(self, "building_items", []):
            for item in items:
                self.canvas.delete(item)

        if self.current_level not in (3, 4, 5):
            # Levels 3-5 define their world geometry explicitly.
            # Clearing them here silently erases Level 4's room buildings.
            self.building_rects.clear()
            self.floor_decorations.clear()
            self.generate_pathside_city()
            self.generate_floor_decorations()

        self.map_rect_items = [
            self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=(LEVEL2_FLOOR_COLOR if self.current_level == 2 else MAP_FLOOR_COLOR),
                outline=""
            )
            for _ in self.floor_owners
        ]

        for item in getattr(
            self,
            "dark_pathway_effect_items",
            []
        ):
            self.canvas.delete(item)

        self.dark_pathway_effect_items = [
            self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=POST_CHECKPOINT_FLOOR_COLOR,
                outline="",
                stipple="gray50",
                state="hidden"
            )
            for _ in self.floor_owners
        ]

        self.floor_decoration_items = []

        for decoration in self.floor_decorations:
            if decoration["type"] == "line":
                item = self.canvas.create_line(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    width=max(
                        1,
                        int(round(
                            decoration["width"]
                            * self.ui_scale
                        ))
                    ),
                    smooth=True
                )
            elif decoration["type"] == "diamond":
                item = self.canvas.create_polygon(
                    *([-1000, -1000] * 4),
                    fill=decoration["color"], outline=decoration["outline"],
                    width=max(1, int(round(decoration["width"] * self.ui_scale)))
                )
            elif decoration["type"] == "oval":
                item = self.canvas.create_oval(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    outline=""
                )
            else:
                item = self.canvas.create_rectangle(
                    -1000, -1000,
                    -900, -900,
                    fill=decoration["color"],
                    outline=""
                )

            self.floor_decoration_items.append(item)

        self.building_items = []

        for _ in self.building_rects:
            base = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_BASE_COLOR,
                outline=BUILDING_OUTLINE_COLOR,
                width=max(1, int(round(2 * self.ui_scale)))
            )

            layer1 = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_MID_COLOR,
                outline=""
            )

            layer2 = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill="#222222",
                outline=""
            )

            roof = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=BUILDING_ROOF_COLOR,
                outline="#343434",
                width=max(1, int(round(2 * self.ui_scale)))
            )

            self.building_items.append(
                (base, layer1, layer2, roof)
            )

        self.enforce_map_layers()

    def unload_first_four_stages(self):
        """Delete old enemies and geometry from stages 0-3."""
        remove_ids = {0, 1, 2, 3}

        # Remove enemy shapes and data belonging to the old stages.
        new_enemies = []
        new_shapes = []

        for enemy, shape_pair in zip(
            self.enemies,
            self.enemy_shapes
        ):
            if enemy.get("stage") in remove_ids:
                self.canvas.delete(shape_pair[0])
                self.canvas.delete(shape_pair[1])
                continue

            new_enemies.append(enemy)
            new_shapes.append(shape_pair)

        self.enemies = new_enemies
        self.enemy_shapes = new_shapes

        # Remove floor geometry owned by stages 0-3.
        new_floor = []
        new_owners = []

        for rect, owner in zip(
            self.floor_rects,
            self.floor_owners
        ):
            if owner in remove_ids:
                continue

            new_floor.append(rect)
            new_owners.append(owner)

        self.floor_rects = new_floor
        self.floor_owners = new_owners

        self.path_segments = [
            segment
            for segment in self.path_segments
            if segment.get("stage") not in remove_ids
        ]

        self.arena_rects = [
            arena
            for arena in self.arena_rects
            if arena.get("stage") not in remove_ids
        ]

        for stage in self.stage_definitions:
            if stage["index"] in remove_ids:
                stage["unloaded"] = True

        self.rebuild_world_visuals()

    def advance_after_checkpoint(self, checkpoint):
        """
        Move the endless stream forward by one five-stage batch.
        """
        completed_ids = list(
            checkpoint["required_stages"]
        )

        next_start = (
            max(completed_ids) + 1
        )

        # The test ending already exists in the world; simply unlock access
        # to it at checkpoint 0, without creating more combat stages.
        if ENDING_TEST_FIRST_LOOP and checkpoint["index"] == 0:
            self.unload_completed_batch(completed_ids)
            self.unload_tutorial_after_checkpoint()
            self.active_enemy_stage_ids = set()
            self.create_checkpoint_visuals()
            self.rebuild_world_visuals()
            self.enforce_map_layers()
            return

        # For the first transition, restore the pre-generated hidden content.
        if (
            checkpoint["index"] == 0
            and not self.future_content_loaded
        ):
            self.future_content_loaded = True

            for rect, owner in self.future_floor_data:
                self.floor_rects.append(rect)
                self.floor_owners.append(owner)

            self.path_segments.extend(
                self.future_path_segments
            )

            self.arena_rects.extend(
                self.future_arena_rects
            )

            self.future_floor_data = []
            self.future_path_segments = []
            self.future_arena_rects = []

        self.unload_completed_batch(
            completed_ids
        )
        if checkpoint["index"] == 0:
            self.unload_tutorial_after_checkpoint()

        # After three completed five-stage loops, build the final T-shaped
        # entrance rather than streaming a fourth combat batch.
        if checkpoint["index"] == 3 and not self.endless_mode:
            self.build_ending_area(checkpoint)
            self.active_enemy_stage_ids = set()
            self.rebuild_world_visuals()
            self.create_ending_scenery()
            self.create_checkpoint_visuals()
            return

        # Stream the next five-stage loop (up to the third checkpoint).
        self.ensure_next_loop_generated(
            checkpoint
        )

        self.active_enemy_stage_ids = set(
            range(
                next_start,
                next_start + STAGES_PER_CHECKPOINT
            )
        )

        self.loaded_enemy_batch += 1

        self.spawn_enemies_for_stages(
            self.active_enemy_stage_ids
        )

        # Rebuild floor/building/decor visuals after streaming changes.
        self.rebuild_world_visuals()

        # Ensure the next checkpoint has fully-created visible rubble/barrier
        # objects after the rebuild.
        self.create_checkpoint_visuals()


    def build_ending_area(self, checkpoint):
        """Final T junction: a monumental facade with an entrance gate."""
        if self.ending_area is not None:
            return
        cx = (checkpoint["path_rect"][0] + checkpoint["path_rect"][2]) / 2
        seam_y = checkpoint["path_rect"][1]
        width = float(self.generated_path_width)
        half = width / 2
        owner = "ending_area"
        junction_y = seam_y - 510
        arm_half_width = width * 4.0
        arm_depth = width * 0.95
        cross_top = junction_y - arm_depth
        approach = (cx-half, junction_y, cx+half, seam_y+2)
        crossbar = (cx-arm_half_width, cross_top,
                    cx+arm_half_width, junction_y)
        # No extra path extending into the building: the T ends at the gate.
        for r in (approach, crossbar):
            self.add_floor_rect(r, owner=owner)
            self.path_segments.append({"rect":r,"direction":(0,-1),"stage":owner})
        blocker_offset = width * 1.18
        blocker_half = width * 0.24
        side_blockers = [
            (cx-blocker_offset-blocker_half, cross_top,
             cx-blocker_offset+blocker_half, junction_y),
            (cx+blocker_offset-blocker_half, cross_top,
             cx+blocker_offset+blocker_half, junction_y),
        ]
        self.ending_area = {
            "center_x":cx, "junction_y":junction_y, "cross_top":cross_top,
            "arm_left":cx-arm_half_width, "arm_right":cx+arm_half_width,
            "side_blockers":side_blockers,
            "gate_half":min(105.0,width*0.32),
            "finish_y":cross_top + arm_depth*0.52,
            "checkpoint_index":checkpoint["index"],
            "building_bounds":(cx-width*2.65, cross_top-740,
                               cx+width*2.65, cross_top),
        }

    def create_ending_scenery(self):
        """Preset final-stage facade and two rubble-blocked long cross streets."""
        for item, _ in self.ending_items:
            self.canvas.delete(item)
        self.ending_items = []
        e = self.ending_area
        if e is None:
            return
        cx, y = e["center_x"], e["cross_top"]
        width = float(self.generated_path_width)
        l, t, r, b = e["building_bounds"]
        gh = e["gate_half"]

        def shape(rect, color, outline=""):
            item = self.canvas.create_rectangle(
                -1000, -1000, -900, -900,
                fill=color,
                outline=outline,
                width=3 if outline else 0
            )
            self.ending_items.append((item, rect))

        def slab(points, fill="#3e3e3e"):
            item = self.canvas.create_polygon(
                *([-1000, -1000] * len(points)),
                fill=fill,
                outline="#050505",
                width=3
            )
            self.ending_items.append((item, ("poly", points)))

        # Giant fixed building.
        shape((l, t, r, b - 92), "#1b1b1b", "#050505")
        shape((l + 22, t + 20, r - 22, b - 118), "#343434")
        shape((l + 54, t + 52, r - 54, b - 150), "#494949")
        shape((l + 88, t + 86, r - 88, b - 178), "#616161")

        # Bottom facade split into left and right parts, leaving room for the gate.
        shape((l, b - 118, cx - gh - 12, b), "#303030")
        shape((cx + gh + 12, b - 118, r, b), "#303030")

        # Gate: two dark gray panels with a black vertical line between them.
        gate_top = b - 102
        shape((cx - gh, gate_top, cx - 3, b), "#252525")
        shape((cx + 3, gate_top, cx + gh, b), "#252525")
        shape((cx - 3, gate_top, cx + 3, b), "#000000")

        # Predetermined side buildings around the T-shaped ending area.
        left_edge, right_edge = e["arm_left"], e["arm_right"]
        junction = e["junction_y"]
        top_of_road = e["cross_top"]
        # Fixed buildings only in empty lots outside the giant building and
        # outside the T-shaped road. Use a margin around both geometries.
        margin = 26.0
        side_buildings = [
            # Northern strip to the LEFT of the giant building.
            (left_edge + margin, top_of_road - 320,
             l - margin, top_of_road - margin),
            # Northern strip to the RIGHT of the giant building.
            (r + margin, top_of_road - 320,
             right_edge - margin, top_of_road - margin),
            # Beyond the far left and right ends of the road.
            (left_edge - width * 1.20, top_of_road - 330,
             left_edge - margin, junction - margin),
            (right_edge + margin, top_of_road - 330,
             right_edge + width * 1.20, junction - margin),
        ]
        # Ensure no malformed or small buildings if the path width changes.
        side_buildings = [p for p in side_buildings
                          if p[2] - p[0] >= 90 and p[3] - p[1] >= 90]
        for bx1, by1, bx2, by2 in side_buildings:
            shape((bx1, by1, bx2, by2), "#181818", "#050505")
            shape((bx1 + 12, by1 + 12, bx2 - 12, by2 - 12), "#333333")
            shape((bx1 + 30, by1 + 30, bx2 - 30, by2 - 30), "#505050")

        # Blocker hitboxes remain solid but are INVISIBLE: only the debris
        # polygons are drawn; the hitboxes are used by point_is_walkable().
        for x1, y1, x2, y2 in e["side_blockers"]:
            mid_x, mid_y = (x1+x2)/2, (y1+y2)/2
            slab([(x1-10,y1+24),(mid_x+12,y1-5),
                  (x2+16,mid_y-35),(x1+23,mid_y+12)])
            slab([(x1-6,mid_y-32),(x2+20,mid_y+8),
                  (x2-9,y2+12),(x1-18,y2-8)])
            slab([(x1+8,y2-88),(x2+14,y2-120),
                  (x2-4,y2+15),(x1-14,y2-3)])

        # The red outlined test region stops at the inner rubble edges.
        finish_left = e["side_blockers"][0][2]
        finish_right = e["side_blockers"][1][0]
        shape((finish_left, top_of_road, finish_right, e["finish_y"]),
              "", "#ff2929")


    def update_ending_scenery(self):
        for item, geometry in self.ending_items:
            if len(geometry)==2 and geometry[0]=="poly":
                coords=[]
                for x,y in geometry[1]:
                    sx,sy=self.world_to_screen(x,y)
                    coords.extend((sx,sy))
                self.canvas.coords(item,*coords)
            else:
                x1,y1,x2,y2=geometry
                a,b=self.world_to_screen(x1,y1)
                c,d=self.world_to_screen(x2,y2)
                self.canvas.coords(item,a,b,c,d)

    def update_ending_completion(self):
        """Touching either level's end region advances to the next level."""
        if self.level_completed or self.level_exit_phase is not None or self.death_phase is not None:
            return
        if self.current_level == 2 and getattr(self, "level2_is_ending_layout", False):
            x1, y1, x2, y2 = self.level2_end_region
            if x1 <= self.player_x <= x2 and y1 <= self.player_y <= y2:
                self.reset_loop_progress()
                self.begin_level_exit(3)
        elif self.current_level == 1 and self.ending_area is not None:
            e = self.ending_area
            checkpoint = next((c for c in self.checkpoints
                if c["index"] == e["checkpoint_index"]), None)
            if (checkpoint is not None and checkpoint["unlocked"]
                    and e["side_blockers"][0][2] <= self.player_x <= e["side_blockers"][1][0]
                    and e["cross_top"] <= self.player_y <= e["finish_y"]):
                self.reset_loop_progress()
                self.begin_level_exit(2)

    def update_ending_fade(self):
        """Level transitions use an alpha fade over the entire game window."""
        self.update_level_exit()

    def trigger_checkpoint_explosion(self, checkpoint):
        if checkpoint["unlocked"]:
            return

        checkpoint["unlocked"] = True
        if self.current_level == 1:
            # Tutorial rubble is milestone 1; checkpoints 0..3 are 2..5.
            milestone = 1 if checkpoint.get("tutorial") else checkpoint["index"] + 2
            self.announce_loop_progress(milestone)
        visuals = checkpoint["visuals"]


        for piece in visuals["block_items"]:
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(320.0, 620.0)

            piece["vx"] = math.cos(angle) * speed
            piece["vy"] = math.sin(angle) * speed
            piece["angular_v"] = random.uniform(
                -230.0,
                230.0
            )
            piece["time"] = piece["duration"]

        cx, cy = rect_center(
            checkpoint["blocker_rect"]
        )

        for _ in range(28):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(180.0, 620.0)
            radius = random.uniform(4.0, 11.0) * self.ui_scale

            item = self.canvas.create_oval(
                -1000, -1000, -900, -900,
                fill="#ff6a00",
                outline=""
            )

            visuals["particle_items"].append({
                "item": item,
                "world_x": cx,
                "world_y": cy,
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed,
                "radius": radius,
                "time": random.uniform(0.55, 0.95),
                "duration": 0.95,
                "start_color": random.choice([
                    "#ff3b12",
                    "#ff6a00",
                    "#ff9a00"
                ])
            })

        if not checkpoint["activated_next_batch"]:
            checkpoint["activated_next_batch"] = True
            if checkpoint.get("tutorial"):
                # Tutorial completion never awards the +3 clean-loop bonus.
                # Start fresh tracking for the upcoming combat section.
                self.tutorial_enemy_defeated = True
                self.tutorial_active = False
                self.loop_took_damage = False
                self.active_enemy_stage_ids = set(range(0, STAGES_PER_CHECKPOINT))
            else:
                # The first Level 1 checkpoint (index 0) finishes the
                # tutorial-associated opening loop, not a regular loop.
                # Only subsequent full combat loops can earn +3.
                if self.current_level == 1 and checkpoint["index"] == 0:
                    self.loop_took_damage = False
                else:
                    self.award_clean_loop_difficulty()
                self.loop_death_count = 0
                self.death_free_loop_streak = 0
                self.advance_after_checkpoint(checkpoint)

    def update_checkpoints(self):
        dt = self.frame_dt

        for checkpoint in self.checkpoints:
            visuals = checkpoint["visuals"]

            # Blue activation area. Later checkpoints remain hidden until
            # their five-stage section is actually loaded.
            blue = checkpoint["blue_rect"]

            if checkpoint.get("active", True):
                x1, y1 = self.world_to_screen(
                    blue[0],
                    blue[1]
                )

                x2, y2 = self.world_to_screen(
                    blue[2],
                    blue[3]
                )

                self.canvas.coords(
                    visuals["blue_item"],
                    x1, y1,
                    x2, y2
                )

                self.canvas.itemconfigure(
                    visuals["blue_item"],
                    state="normal"
                )
            else:
                self.canvas.itemconfigure(
                    visuals["blue_item"],
                    state="hidden"
                )

            # Stripe is hidden until this checkpoint activates.
            stripe = checkpoint["stripe_rect"]

            if not checkpoint["unlocked"]:
                self.canvas.itemconfigure(
                    visuals["stripe_bg"],
                    state="hidden"
                )

                for item in visuals["stripe_items"]:
                    self.canvas.itemconfigure(
                        item,
                        state="hidden"
                    )

            else:
                sx1, sy1, sx2, sy2 = stripe

                x1, y1 = self.world_to_screen(
                    sx1,
                    sy1
                )

                x2, y2 = self.world_to_screen(
                    sx2,
                    sy2
                )

                stripe_cx, stripe_cy = rect_center(
                    stripe
                )

                distance = math.hypot(
                    self.player_x - stripe_cx,
                    self.player_y - stripe_cy
                )

                fade_start = 170.0
                fade_end = 760.0

                fade_amount = clamp(
                    (distance - fade_start)
                    / (fade_end - fade_start),
                    0.0,
                    1.0
                )

                fade_amount = (
                    fade_amount
                    * fade_amount
                    * (3.0 - 2.0 * fade_amount)
                )

                yellow = blend_color(
                    "#ffe600",
                    MAP_FLOOR_COLOR,
                    fade_amount
                )

                black = blend_color(
                    "#090909",
                    MAP_FLOOR_COLOR,
                    fade_amount
                )

                self.canvas.coords(
                    visuals["stripe_bg"],
                    x1, y1,
                    x2, y2
                )

                self.canvas.itemconfigure(
                    visuals["stripe_bg"],
                    state="normal",
                    fill=yellow,
                    outline=black
                )

                # Draw evenly-spaced caution stripes fully inside the
                # yellow barrier, with black stripe width and yellow gap width
                # kept even.
                stripe_slant = max(
                    18.0,
                    24.0 * self.ui_scale
                )

                barrier_width = max(
                    1.0,
                    x2 - x1
                )

                # Pick a stripe count that fits the barrier nicely.
                stripe_count = max(
                    1,
                    min(
                        len(visuals["stripe_items"]),
                        int(round(
                            barrier_width
                            / max(
                                72.0,
                                96.0 * self.ui_scale
                            )
                        ))
                    )
                )

                # Make the yellow and black sections even:
                # gap_width == stripe_band_width.
                # total_width = count * band + (count - 1) * band
                #             = (2 * count - 1) * band
                stripe_band_width = barrier_width / max(
                    1.0,
                    (2 * stripe_count - 1)
                )

                stripe_band_width = max(
                    16.0,
                    stripe_band_width
                )

                gap_width = stripe_band_width

                used_width = (
                    stripe_count * stripe_band_width
                    + (stripe_count - 1) * gap_width
                )

                start_x = x1 + max(
                    0.0,
                    (barrier_width - used_width) / 2
                )

                for idx, item in enumerate(visuals["stripe_items"]):
                    if idx < stripe_count:
                        top_left = start_x + idx * (
                            stripe_band_width + gap_width
                        )

                        top_right = top_left + stripe_band_width
                        bottom_left = top_left + stripe_slant
                        bottom_right = top_right + stripe_slant

                        # Clip inside the yellow rectangle.
                        top_left = max(x1, top_left)
                        top_right = min(x2, top_right)
                        bottom_left = max(x1, bottom_left)
                        bottom_right = min(x2, bottom_right)

                        visible_width = min(
                            top_right - top_left,
                            bottom_right - bottom_left
                        )

                        if visible_width > 6:
                            self.canvas.coords(
                                item,
                                top_left, y1,
                                top_right, y1,
                                bottom_right, y2,
                                bottom_left, y2
                            )

                            self.canvas.itemconfigure(
                                item,
                                state="normal",
                                fill=black
                            )
                        else:
                            self.canvas.itemconfigure(
                                item,
                                state="hidden"
                            )
                    else:
                        self.canvas.itemconfigure(
                            item,
                            state="hidden"
                        )

            # Blockage / exploding debris.
            remaining_blocks = []

            for piece in visuals["block_items"]:
                if not checkpoint.get("active", True):
                    self.canvas.itemconfigure(
                        piece["item"],
                        state="hidden"
                    )

                    remaining_blocks.append(piece)
                    continue

                self.canvas.itemconfigure(
                    piece["item"],
                    state="normal"
                )

                if checkpoint["unlocked"]:
                    piece["time"] -= dt

                    if piece["time"] <= 0:
                        self.canvas.delete(
                            piece["item"]
                        )
                        continue

                    piece["center_x"] += (
                        piece["vx"] * dt
                    )

                    piece["center_y"] += (
                        piece["vy"] * dt
                    )

                    piece["angle"] += (
                        piece["angular_v"] * dt
                    )

                    piece["vx"] *= 0.985 ** (
                        dt * 60.0
                    )

                    piece["vy"] *= 0.985 ** (
                        dt * 60.0
                    )

                    progress = 1.0 - (
                        piece["time"]
                        / piece["duration"]
                    )

                    scale = max(
                        0.05,
                        1.0 - progress * 0.90
                    )

                    color = blend_color(
                        "#303030",
                        MAP_FLOOR_COLOR,
                        progress
                    )

                else:
                    scale = 1.0
                    color = "#303030"

                cx, cy = self.world_to_screen(
                    piece["center_x"],
                    piece["center_y"]
                )

                half_w = (
                    piece["width"]
                    * self.world_to_pixel
                    * scale
                    / 2
                )

                half_h = (
                    piece["height"]
                    * self.world_to_pixel
                    * scale
                    / 2
                )

                angle = math.radians(
                    piece["angle"]
                )

                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                points = []

                for lx, ly in (
                    (-half_w, -half_h),
                    (half_w, -half_h),
                    (half_w, half_h),
                    (-half_w, half_h)
                ):
                    px = (
                        cx
                        + lx * cos_a
                        - ly * sin_a
                    )

                    py = (
                        cy
                        + lx * sin_a
                        + ly * cos_a
                    )

                    points.extend([
                        px,
                        py
                    ])

                self.canvas.coords(
                    piece["item"],
                    *points
                )

                self.canvas.itemconfigure(
                    piece["item"],
                    fill=color
                )

                remaining_blocks.append(
                    piece
                )

            visuals["block_items"] = (
                remaining_blocks
            )

            # Explosion particles.
            remaining_particles = []

            for particle in visuals["particle_items"]:
                particle["time"] -= dt

                if particle["time"] <= 0:
                    self.canvas.delete(
                        particle["item"]
                    )
                    continue

                particle["world_x"] += (
                    particle["vx"] * dt
                )

                particle["world_y"] += (
                    particle["vy"] * dt
                )

                particle["vx"] *= 0.965 ** (
                    dt * 60.0
                )

                particle["vy"] *= 0.965 ** (
                    dt * 60.0
                )

                progress = 1.0 - (
                    particle["time"]
                    / particle["duration"]
                )

                radius = particle["radius"] * (
                    1.0 - progress * 0.75
                )

                screen_x, screen_y = self.world_to_screen(
                    particle["world_x"],
                    particle["world_y"]
                )

                color = blend_color(
                    particle["start_color"],
                    MAP_FLOOR_COLOR,
                    progress
                )

                self.canvas.coords(
                    particle["item"],
                    screen_x - radius,
                    screen_y - radius,
                    screen_x + radius,
                    screen_y + radius
                )

                self.canvas.itemconfigure(
                    particle["item"],
                    fill=color
                )

                remaining_particles.append(
                    particle
                )

            visuals["particle_items"] = (
                remaining_particles
            )

            # Only unlock when all required stages for THIS checkpoint are
            # clear and the player stands inside its blue region.
            required_ids = set(
                checkpoint["required_stages"]
            )

            enemies_remaining = any(
                enemy.get("alive", True)
                and enemy.get("stage") in required_ids
                for enemy in self.enemies
            )

            if (
                checkpoint.get("active", True)
                and not checkpoint["unlocked"]
                and not enemies_remaining
                and (not checkpoint.get("tutorial") or not any(
                    e.get("alive",True) and e.get("stage")==-2
                    for e in self.enemies))
                and (checkpoint.get("tutorial") or self.player_inside_rect(
                    checkpoint["blue_rect"]
                ))
            ):
                self.trigger_checkpoint_explosion(
                    checkpoint
                )


    def oriented_rect_points(self, center_x, center_y, angle, length, width):
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        half_len = length / 2.0
        half_w = width / 2.0
        perp_x = -sin_a
        perp_y = cos_a
        return [
            center_x - cos_a * half_len + perp_x * half_w,
            center_y - sin_a * half_len + perp_y * half_w,
            center_x + cos_a * half_len + perp_x * half_w,
            center_y + sin_a * half_len + perp_y * half_w,
            center_x + cos_a * half_len - perp_x * half_w,
            center_y + sin_a * half_len - perp_y * half_w,
            center_x - cos_a * half_len - perp_x * half_w,
            center_y - sin_a * half_len - perp_y * half_w,
        ]

    def bullet_shape_points(self, center_x, center_y, angle, length, width):
        """Rounded projectile nose and straight-sided body from the reference."""
        forward_x, forward_y = math.cos(angle), math.sin(angle)
        perp_x, perp_y = -forward_y, forward_x
        radius = width * 0.5
        base = -length * 0.5 + length * 0.16
        dome_center = length * 0.5 - radius
        pts = []
        # Left edge and the forward-facing semicircular cap.
        pts.extend([center_x + forward_x * base + perp_x * radius,
                    center_y + forward_y * base + perp_y * radius])
        for i in range(13):
            theta = math.pi * 0.5 - math.pi * i / 12
            axial = dome_center + radius * math.cos(theta)
            lateral = radius * math.sin(theta)
            pts.extend([center_x + forward_x * axial + perp_x * lateral,
                        center_y + forward_y * axial + perp_y * lateral])
        pts.extend([center_x + forward_x * base - perp_x * radius,
                    center_y + forward_y * base - perp_y * radius])
        return pts

    def update_gun_barrel(self):
        try:
            mouse_screen_x = self.root.winfo_pointerx()
            mouse_screen_y = self.root.winfo_pointery()
        except tk.TclError:
            return

        mouse_x = mouse_screen_x - self.main_x
        mouse_y = mouse_screen_y - self.main_y

        dx = mouse_x - self.player_center_x
        dy = mouse_y - self.player_center_y
        # During Level 5's camera pan/zoom the player can pass directly under
        # the cursor. Retain the previous aim direction for that frame, but
        # ALWAYS update the beam endpoints and visibility; returning here
        # could leave an old, incorrectly clipped laser on screen.
        if abs(dx) >= 0.001 or abs(dy) >= 0.001:
            self.gun_angle = math.atan2(dy, dx)
        cos_a = math.cos(self.gun_angle)
        sin_a = math.sin(self.gun_angle)
        perp_x = -sin_a
        perp_y = cos_a
        half_width = self.gun_width / 2

        start_x = self.player_center_x
        start_y = self.player_center_y
        barrel_end_x = start_x + cos_a * self.gun_length
        barrel_end_y = start_y + sin_a * self.gun_length

        p1 = (start_x + perp_x * half_width, start_y + perp_y * half_width)
        p2 = (barrel_end_x + perp_x * half_width, barrel_end_y + perp_y * half_width)
        p3 = (barrel_end_x - perp_x * half_width, barrel_end_y - perp_y * half_width)
        p4 = (start_x - perp_x * half_width, start_y - perp_y * half_width)

        self.canvas.coords(self.gun_barrel, p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1])

        recoil_progress = 0.0
        if self.gun_recoil_remaining > 0.0:
            recoil_progress = 1.0 - (self.gun_recoil_remaining / GUN_RECOIL_DURATION)
            recoil_progress = clamp(recoil_progress, 0.0, 1.0)
        recoil_back = math.sin(recoil_progress * math.pi) * (self.gun_width * 0.82)
        # The moving slide reaches back into the player's body, rather than
        # floating near the muzzle. Both moving details share the recoil offset.
        breach_length = self.gun_length * 0.95
        breach_center_x = start_x + cos_a * (self.gun_length * 0.475 - recoil_back)
        breach_center_y = start_y + sin_a * (self.gun_length * 0.475 - recoil_back)
        breach_points = self.oriented_rect_points(
            breach_center_x,
            breach_center_y,
            self.gun_angle,
            breach_length,
            self.gun_width * 1.13,
        )
        self.canvas.coords(self.gun_breach, *breach_points)
        # Keep the small dark slide detail near the muzzle rather than at
        # the player end, where the player sprite would cover it. It shares
        # the exact recoil displacement and rotation with the moving slide.
        detail_offset = self.gun_length * 0.82 - recoil_back
        detail_x = start_x + cos_a * detail_offset
        detail_y = start_y + sin_a * detail_offset
        self.canvas.coords(self.gun_breach_rear, *self.oriented_rect_points(
            detail_x, detail_y, self.gun_angle,
            self.gun_length * 0.085, self.gun_width * 0.94,
        ))

        if self.current_level >= 3:
            weapon_color = self.active_weapon_color_value()
            self.canvas.itemconfigure(self.gun_breach_rear, fill=weapon_color)
            self.canvas.itemconfigure(self.laser_line, fill=weapon_color)
        else:
            self.canvas.itemconfigure(self.gun_breach_rear, fill="#353535")
            self.canvas.itemconfigure(self.laser_line, fill=LASER_COLOR)

        laser_end_x, laser_end_y = self.get_ray_window_edge(barrel_end_x, barrel_end_y, cos_a, sin_a)
        self.canvas.coords(self.laser_line, barrel_end_x, barrel_end_y, laser_end_x, laser_end_y)

        self.canvas.itemconfigure(
            self.laser_line,
            state="hidden" if (self.reloading or self.weapon_swap_remaining > 0 or self.laser_hidden_remaining > 0) else "normal"
        )

        # The ordinary world relayer handles layering on Levels 1-4. Level 5
        # also resizes and shifts its camera during the entry animation: keep
        # the laser above its floor/depth geometry instead of lowering it to
        # the back of the entire Canvas (where it can appear to disappear).
        if self.current_level == 5:
            self.canvas.tag_raise(self.laser_line)
        else:
            self.canvas.tag_lower(self.laser_line)
        self.canvas.tag_raise(self.gun_barrel)
        self.canvas.tag_raise(self.gun_breach)
        self.canvas.tag_raise(self.gun_breach_rear)
        self.canvas.tag_raise(self.player_outer)
        self.canvas.tag_raise(self.player_inner)

    def get_barrel_tip(self):
        return (
            self.player_center_x + math.cos(self.gun_angle) * self.gun_length,
            self.player_center_y + math.sin(self.gun_angle) * self.gun_length
        )

    def get_ray_window_edge(self, start_x, start_y, dir_x, dir_y):
        # Laser is a HUD-sized visual; invisible road camera collision bands
        # are player-only. Always terminate at the actual window edges, not
        # the original square viewport used during the tutorial.
        margin = 1.0
        # Both Level 3's scrolling road and Level 5's arena transition have
        # dynamic viewport dimensions. Clipping to the original main_size
        # made Level 5's beam end early (or collapse when the player crossed
        # the old viewport boundary) even though the enlarged Canvas remained.
        view_width = self.level3_view_width if self.current_level in (3, 5) else self.main_size
        view_height = self.level3_view_height if self.current_level in (3, 5) else self.main_size
        distances = []

        if abs(dir_x) > 0.0001:
            t = (view_width - margin - start_x) / dir_x if dir_x > 0 else (margin - start_x) / dir_x
            if t > 0:
                distances.append(t)

        if abs(dir_y) > 0.0001:
            t = (view_height - margin - start_y) / dir_y if dir_y > 0 else (margin - start_y) / dir_y
            if t > 0:
                distances.append(t)

        if not distances:
            return (start_x, start_y)

        t = min(distances)
        return (start_x + dir_x * t, start_y + dir_y * t)

    def update_weapon_state(self):
        dt = self.frame_dt

        if self.gun_recoil_remaining > 0.0:
            self.gun_recoil_remaining = max(0.0, self.gun_recoil_remaining - dt)

        if self.laser_hidden_remaining > 0.0:
            self.laser_hidden_remaining = max(0.0, self.laser_hidden_remaining - dt)

        self.weapon_swap_cooldown_remaining = max(
            0.0, self.weapon_swap_cooldown_remaining - dt)
        previous_swap = self.weapon_swap_remaining
        if self.weapon_swap_remaining > 0.0:
            self.weapon_swap_remaining = max(0.0, self.weapon_swap_remaining - dt)
            if previous_swap > 0.0 and self.weapon_swap_remaining == 0.0 and self.current_level >= 3:
                self.current_bullet_color = "blue" if self.current_bullet_color == "red" else "red"

        if self.shot_cooldown_remaining > 0:
            self.shot_cooldown_remaining = max(
                0.0,
                self.shot_cooldown_remaining - dt
            )

        if self.reloading:
            self.reload_remaining = max(
                0.0,
                self.reload_remaining - dt
            )

            if self.reload_remaining <= 0:
                self.reloading = False
                self.ammo_current = self.ammo_max
                self.update_ammo_display()

        if (
            self.mouse_held
            and not self.reloading
            and self.weapon_swap_remaining <= 0
            and self.shot_cooldown_remaining <= 0
            and self.ammo_current > 0
        ):
            self.try_fire_weapon()


    def try_fire_weapon(self):
        if (self.reloading or self.weapon_swap_remaining > 0
                or self.shot_cooldown_remaining > 0 or self.ammo_current <= 0):
            return

        self.gun_recoil_remaining = GUN_RECOIL_DURATION
        # Only an actual fired shot cancels respawn targeting protection.
        # Clicking with no ammo, while reloading, or during cooldown does not.
        if self.respawn_enemy_ignore_remaining > 0.0:
            self.respawn_enemy_ignore_remaining = 0.0
        self.fire_hitscan()
        self.ammo_current -= 1
        self.shot_cooldown_remaining = SHOT_COOLDOWN
        self.update_ammo_display()

        if self.ammo_current <= 0:
            self.reloading = True
            self.reload_remaining = RELOAD_TIME
            self.update_ammo_display()

    def update_ammo_display(self):
        text_value = f"{self.ammo_current}/{self.ammo_max}"
        self.canvas.itemconfigure(self.ammo_text, text=text_value)
        self.canvas.itemconfigure(self.ammo_shadow, text=text_value)
        self.canvas.itemconfigure(
            self.ammo_text,
            fill="#ff3030" if self.ammo_current <= 0 else "white"
        )

    def update_status_bar(self):
        """The bar above the ammo counter shows weapon readiness."""
        if self.current_level >= 3:
            active_color = self.active_weapon_color_value()
            if self.reloading:
                progress = 1.0 - (self.reload_remaining / RELOAD_TIME)
                fill_color = COLOR_SWAP_GREY
            elif self.weapon_swap_remaining > 0:
                progress = 1.0 - (self.weapon_swap_remaining / max(0.001, self.weapon_swap_duration))
                fill_color = COLOR_SWAP_GREY
            elif self.shot_cooldown_remaining > 0:
                progress = 1.0 - (self.shot_cooldown_remaining / SHOT_COOLDOWN)
                fill_color = active_color
            else:
                progress = 1.0
                fill_color = active_color
        else:
            if self.reloading:
                progress = 1.0 - (
                    self.reload_remaining / RELOAD_TIME
                )
                fill_color = "#ff3030"
            elif self.shot_cooldown_remaining > 0:
                progress = 1.0 - (
                    self.shot_cooldown_remaining / SHOT_COOLDOWN
                )
                fill_color = "#ffffff"
            else:
                progress = 1.0
                fill_color = "#ffffff"

        progress = clamp(progress, 0.0, 1.0)

        fill_right = (
            self.status_bar_left
            + self.status_bar_width * progress
        )

        self.canvas.coords(
            self.status_bar_fill,
            self.status_bar_left,
            self.status_bar_top,
            fill_right,
            self.status_bar_bottom
        )

        self.canvas.itemconfigure(
            self.status_bar_fill,
            fill=fill_color
        )

        if self.current_level >= 3 and self.colorblind_mode:
            self.canvas.itemconfigure(self.hud_bullet_icon_hex, state="hidden")
            self.canvas.itemconfigure(self.hud_bullet_icon_star, state="hidden")
            if self.current_bullet_color == "blue":
                self.canvas.itemconfigure(self.hud_bullet_icon_star, state="normal",
                    fill=COLORBLIND_BULLET_BLUE, outline=COLORBLIND_BULLET_BLUE)
            else:
                self.canvas.itemconfigure(self.hud_bullet_icon_hex, state="normal",
                    fill=COLORBLIND_BULLET_RED, outline=COLORBLIND_BULLET_RED)
        else:
            self.canvas.itemconfigure(self.hud_bullet_icon_hex, state="hidden")
            self.canvas.itemconfigure(self.hud_bullet_icon_star, state="hidden")

    def fire_hitscan(self):
        dir_x = math.cos(
            self.gun_angle
        )

        dir_y = math.sin(
            self.gun_angle
        )

        barrel_x, barrel_y = (
            self.get_barrel_tip()
        )

        # Levels 1, 2 and 4 keep their 500-unit range. Level 3 retains its
        # existing 2500-unit range; Level 5 also reaches 2500 units, including
        # across the black hole (only its actual wall perimeter blocks shots).
        # Fog is a visual effect, not an additional bullet-range limiter.
        weapon_range_world = BULLET_MAX_WORLD_DISTANCE
        if self.current_level == 3:
            weapon_range_world = 2500.0
        elif self.current_level == 5:
            weapon_range_world = LEVEL5_BULLET_RANGE
        max_distance_px = weapon_range_world * self.world_to_pixel

        nearest_enemy = None
        nearest_distance_px = max_distance_px

        impact_x = (
            barrel_x
            + dir_x * max_distance_px
        )

        impact_y = (
            barrel_y
            + dir_y * max_distance_px
        )

        impact_type = "none"

        # --------------------------------------------------------
        # Enemy collision
        # --------------------------------------------------------
        for enemy in self.enemies:
            if not enemy.get("alive", True):
                continue
            if math.hypot(enemy["x"] - self.player_x,
                          enemy["y"] - self.player_y) > weapon_range_world:
                continue

            rel_x, rel_y = (
                self.get_enemy_relative_pixels(
                    enemy
                )
            )

            enemy_screen_x = (
                self.player_center_x
                + rel_x
            )

            enemy_screen_y = (
                self.player_center_y
                + rel_y
            )

            if enemy.get("kind") == "level5_boss":
                hit_distance = self.ray_circle_intersection(
                    barrel_x,barrel_y,dir_x,dir_y,
                    enemy_screen_x,enemy_screen_y,70.0*self.world_to_pixel)
            else:
                hit_distance = self.ray_circle_intersection(
                    barrel_x,barrel_y,dir_x,dir_y,
                    enemy_screen_x,enemy_screen_y,
                    (enemy.get("sentry_world_radius", 80.0) * self.world_to_pixel
                     if enemy.get("kind") == "sentry" else
                     (self.enemy_world_radius*self.world_to_pixel
                      if self.current_level == 5 else self.enemy_radius) *
                     enemy.get("radius_scale", 1.0) *
                     (self.level3_road_zoom if self.current_level == 3
                      and self.level3_road_active else 1.0)))

            if (
                hit_distance is not None
                and 0.0 <= hit_distance
                < nearest_distance_px
            ):
                nearest_enemy = enemy
                nearest_distance_px = hit_distance

                impact_x = (
                    barrel_x
                    + dir_x * hit_distance
                )

                impact_y = (
                    barrel_y
                    + dir_y * hit_distance
                )

                impact_type = "enemy"

        # --------------------------------------------------------
        # Generated map wall collision
        # --------------------------------------------------------
        wall_hit = self.raycast_map_wall(
            barrel_x,
            barrel_y,
            dir_x,
            dir_y,
            max_distance_px
        )

        if wall_hit is not None:
            wall_distance_px = (
                wall_hit["distance_px"]
            )

            if (
                wall_distance_px
                < nearest_distance_px
            ):
                nearest_enemy = None
                nearest_distance_px = (
                    wall_distance_px
                )

                impact_x = wall_hit["x"]
                impact_y = wall_hit["y"]

                impact_type = "wall"

        self.spawn_visual_bullet(
            barrel_x,
            barrel_y,
            impact_x,
            impact_y,
            impact_type,
            nearest_enemy,
            dir_x,
            dir_y,
            self.current_bullet_color,
        )

    def point_inside_level5_hole_for_bullet(self, x, y):
        """Bullet-only pass-through for Level 5's cut-corner black opening.

        The dark space inside the 2800x2800 hole does not stop bullets,
        even if there is no walkable floor underneath. The four 200x200
        missing corners and all wall bands remain solid to shots.
        Player collision still uses the original walkable floor rectangles.
        """
        if self.current_level != 5:
            return False
        cx, cy = self.level5_arena_center
        half = LEVEL5_HOLE_SIZE * 0.5
        central_reach = half - LEVEL5_HOLE_CORNER_CUT
        dx, dy = abs(x - cx), abs(y - cy)
        return (dx <= half and dy <= half
                and (dx <= central_reach or dy <= central_reach))

    def point_is_open_for_bullet(self, x, y):
        """
        A bullet can travel through generated floor, but not through current
        checkpoint rubble, checkpoint barriers, or closed elevator doors.
        """
        if self.current_level == 2 and not getattr(self, "level2_is_ending_layout", False):
            closure = getattr(self, "level2_door_closure", 0.0)
            if closure > 0.001:
                destination = (self.level2_loop_index > 0
                               and self.level2_elevator_phase != "opening"
                               and self.level2_destination_rect is not None)
                cx = (self.level2_destination_rect[0] + self.level2_destination_rect[2]) / 2 if destination else 0.0
                cy = self.level2_destination_rect[3] if destination else 845.0
                half_panel_width = 165.0 * closure
                if cy - 23.0 <= y <= cy - 2.0:
                    if (cx - 165.0 <= x <= cx - 165.0 + half_panel_width or
                            cx + 165.0 - half_panel_width <= x <= cx + 165.0):
                        return False
        for checkpoint in self.checkpoints:
            blocker = checkpoint["blocker_rect"]
            stripe = checkpoint["stripe_rect"]

            if (
                not checkpoint["unlocked"]
                and blocker[0] <= x <= blocker[2]
                and blocker[1] <= y <= blocker[3]
            ):
                return False

            if (
                checkpoint["unlocked"]
                and stripe[0] <= x <= stripe[2]
                and stripe[1] <= y <= stripe[3]
            ):
                return False

        if self.current_level == 3:
            for rect in getattr(self, "level2_custom_blockers", []):
                if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                    return False
        elif self.current_level == 4:
            # Only rubble is bullet-solid. The Sentry's 200x200 plinth
            # intentionally blocks players but never obstructs bullets.
            for rect in getattr(self, "level4_bullet_blockers", []):
                if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                    return False

        # In Level 5, black space *inside* the hole is transparent to
        # bullets. The hole's side walls and cut corners are outside this
        # region and outside walkable floor, so the normal raycast still
        # hits them. Do not change player movement collision.
        if self.point_inside_level5_hole_for_bullet(x, y):
            return True

        return self.point_inside_floor(
            x,
            y
        )

    def raycast_map_wall(
        self,
        start_screen_x,
        start_screen_y,
        dir_x,
        dir_y,
        max_distance_px
    ):
        """
        Ray-march through the generated floor and return the first point
        where the shot leaves the walkable floor union.

        This acts as the current wall/obstacle collision system.
        """
        start_world_x = (
            self.player_x
            + (
                start_screen_x
                - self.player_center_x
            ) / self.world_to_pixel
        )

        start_world_y = (
            self.player_y
            + (
                start_screen_y
                - self.player_center_y
            ) / self.world_to_pixel
        )

        max_distance_world = (
            max_distance_px
            / self.world_to_pixel
        )

        # Small step gives reliable wall contact without being expensive.
        step = 2.0

        previous_distance = 0.0
        distance = step

        while distance <= max_distance_world:
            world_x = (
                start_world_x
                + dir_x * distance
            )

            world_y = (
                start_world_y
                + dir_y * distance
            )

            if not self.point_is_open_for_bullet(
                world_x,
                world_y
            ):
                # Refine the boundary with a short binary search.
                low = previous_distance
                high = distance

                for _ in range(8):
                    mid = (
                        low + high
                    ) / 2.0

                    test_x = (
                        start_world_x
                        + dir_x * mid
                    )

                    test_y = (
                        start_world_y
                        + dir_y * mid
                    )

                    if self.point_is_open_for_bullet(
                        test_x,
                        test_y
                    ):
                        low = mid
                    else:
                        high = mid

                hit_distance_world = low

                hit_world_x = (
                    start_world_x
                    + dir_x
                    * hit_distance_world
                )

                hit_world_y = (
                    start_world_y
                    + dir_y
                    * hit_distance_world
                )

                hit_screen_x, hit_screen_y = (
                    self.world_to_screen(
                        hit_world_x,
                        hit_world_y
                    )
                )

                return {
                    "x": hit_screen_x,
                    "y": hit_screen_y,
                    "distance_px": (
                        hit_distance_world
                        * self.world_to_pixel
                    )
                }

            previous_distance = distance
            distance += step

        return None


    def ray_circle_intersection(self, ray_x, ray_y, dir_x, dir_y, circle_x, circle_y, radius):
        fx = ray_x - circle_x
        fy = ray_y - circle_y
        b = 2.0 * (fx * dir_x + fy * dir_y)
        c = fx * fx + fy * fy - radius * radius
        discriminant = b * b - 4.0 * c
        if discriminant < 0:
            return None

        sqrt_disc = math.sqrt(discriminant)
        t1 = (-b - sqrt_disc) / 2.0
        t2 = (-b + sqrt_disc) / 2.0
        valid = [t for t in (t1, t2) if t >= 0.0]
        return min(valid) if valid else None

    def spawn_visual_bullet(self, start_x, start_y, end_x, end_y, impact_type, target_enemy, dir_x, dir_y, bullet_color_key=None):
        projection_scale = max(0.001, self.world_to_pixel*self.camera_zoom)
        start_world_x = self.player_x + (start_x - self.player_center_x) / projection_scale
        start_world_y = self.player_y + (start_y - self.player_center_y) / projection_scale
        end_world_x = self.player_x + (end_x - self.player_center_x) / projection_scale
        end_world_y = self.player_y + (end_y - self.player_center_y) / projection_scale

        distance_world = math.hypot(end_world_x - start_world_x, end_world_y - start_world_y)
        duration = clamp(distance_world / BULLET_VISUAL_SPEED, BULLET_VISUAL_MIN_TIME, BULLET_VISUAL_MAX_TIME)
        angle = math.atan2(end_world_y - start_world_y, end_world_x - start_world_x)
        item = self.canvas.create_polygon(0, 0, 0, 0, 0, 0, fill="#050505", outline="", smooth=False)
        stripe_color = self.weapon_color_value(bullet_color_key) if self.current_level >= 3 else "#050505"
        base_item = self.canvas.create_polygon(0, 0, 0, 0, 0, 0, 0, 0, fill=stripe_color, outline="")

        projectile = {
            "item": item,
            "base_item": base_item,
            "start_world_x": start_world_x,
            "start_world_y": start_world_y,
            "end_world_x": end_world_x,
            "end_world_y": end_world_y,
            "duration": duration,
            "elapsed": 0.0,
            "impact_type": impact_type,
            "enemy": target_enemy,
            "dir_x": dir_x,
            "dir_y": dir_y,
            "angle": angle,
            "trail_timer": 0.0,
            "bullet_color_key": bullet_color_key,
        }
        self.bullet_projectiles.append(projectile)
        self.spawn_muzzle_particles(start_world_x, start_world_y, angle)

    def spawn_muzzle_particles(self, world_x, world_y, angle):
        """Muzzle flashes remain attached to the moving/rotating gun."""
        muzzle_x, muzzle_y = self.get_barrel_tip()
        for _ in range(9):
            spread_angle = random.uniform(-0.85, 0.85)
            speed = random.uniform(35.0, 125.0) * self.world_to_pixel
            radius = random.uniform(1.8, 4.2) * self.level3_effect_scale()
            item = self.canvas.create_oval(
                muzzle_x-radius, muzzle_y-radius, muzzle_x+radius, muzzle_y+radius,
                fill="#ff9300", outline=""
            )
            self.particles.append({
                "item": item,
                "muzzle_attached": True,
                "forward": 0.0,
                "side": 0.0,
                "forward_v": math.cos(spread_angle) * speed,
                "side_v": math.sin(spread_angle) * speed,
                "radius": radius,
                "time": 0.16,
                "duration": 0.16,
                "start_color": "#ff9300",
                "fade_color": MAP_FLOOR_COLOR,
            })

    def spawn_bullet_trail_particle(self, world_x, world_y):
        sx, sy = self.world_to_screen(world_x, world_y)
        radius = max(2.0, 3.5 * self.level3_effect_scale())
        item = self.canvas.create_oval(
            sx - radius,
            sy - radius,
            sx + radius,
            sy + radius,
            fill=BULLET_TRAIL_COLOR_START,
            outline="",
        )
        self.particles.append({
            "item": item,
            "world_x": world_x,
            "world_y": world_y,
            "vx": 0.0,
            "vy": 0.0,
            "radius": radius,
            "time": BULLET_TRAIL_DURATION,
            "duration": BULLET_TRAIL_DURATION,
            "start_color": BULLET_TRAIL_COLOR_START,
            "fade_color": BULLET_TRAIL_COLOR_END,
        })

    def create_bullet_tracer(self, start_x, start_y, end_x, end_y):
        """
        Keep the yellow tracer fixed to the world position where the shot
        happened instead of keeping it attached to the centered player.
        """
        start_world_x = self.player_x + (
            start_x - self.player_center_x
        ) / self.world_to_pixel

        start_world_y = self.player_y + (
            start_y - self.player_center_y
        ) / self.world_to_pixel

        end_world_x = self.player_x + (
            end_x - self.player_center_x
        ) / self.world_to_pixel

        end_world_y = self.player_y + (
            end_y - self.player_center_y
        ) / self.world_to_pixel

        item = self.canvas.create_line(
            start_x,
            start_y,
            end_x,
            end_y,
            fill=BULLET_TRACER_COLOR,
            width=max(1, int(round(4 * self.level3_effect_scale()))),
            stipple="gray50"
        )

        self.bullet_tracers.append({
            "item": item,
            "time": BULLET_TRACER_DURATION,
            "start_world_x": start_world_x,
            "start_world_y": start_world_y,
            "end_world_x": end_world_x,
            "end_world_y": end_world_y
        })


    def brawler_ranger_body_palette(self, enemy):
        """The displayed outer/inner body colors, shared with hit and corpse FX.

        The red/blue weapon-matching ring and brief active-attack flashes are
        separate indicators and must not recolor blood/debris or the corpse.
        """
        if enemy is None or (self.current_level not in BRAWLER_RANGER_LEVELS
                             and enemy.get("boss_spawn_group") is None):
            return None
        kind = enemy.get("kind")
        if kind == "close":
            return ("#33c12b", "#147c09")
        if kind == "ranged":
            return (LEVEL1_RANGER_OUTLINE, LEVEL1_RANGER_BODY)
        return None

    def create_enemy_hit_particles(self, impact_x, impact_y, enemy=None):
        # Invert the actual camera projection, including Level 5's zoom.
        camera_scale = max(0.001, self.world_to_pixel * self.camera_zoom)
        camera_x = (self.death_camera_x if self.death_phase is not None
                    and self.death_camera_x is not None else self.player_x)
        camera_y = (self.death_camera_y if self.death_phase is not None
                    and self.death_camera_y is not None else self.player_y)
        impact_world_x = camera_x + (impact_x - self.player_center_x) / camera_scale
        impact_world_y = camera_y + (impact_y - self.player_center_y) / camera_scale

        hit_color = {"swarm":"#F4C2C2", "slasher":"#dde327", "fencer":"#a552ff",
                     "ranged":"#48cc79", "tutorial":"#248c21",
                     "sentry":"#fff200", "level5_boss":"#731dc3"}.get(
                         (enemy or {}).get("kind"),"#147c09")
        body_palette = self.brawler_ranger_body_palette(enemy)
        if body_palette is not None:
            # Always match the actual inner body, not an old shared hit color.
            hit_color = body_palette[1]
        for _ in range(HIT_PARTICLE_COUNT):
            if self.current_level == 2 and random.random() >= LEVEL2_ENEMY_PARTICLE_DENSITY:
                continue
            angle = random.uniform(
                0.0,
                math.tau
            )

            # Preserve the old visual speed (~pixels/frame at 60 FPS), but
            # store velocity in world-units/second.
            screen_speed_per_second = random.uniform(
                HIT_PARTICLE_SPEED_MIN,
                HIT_PARTICLE_SPEED_MAX
            ) * self.ui_scale * 60.0

            world_speed = (
                screen_speed_per_second
                / self.world_to_pixel
            )

            radius = random.uniform(
                2.5,
                5.0
            ) * self.level3_effect_scale()

            item = self.canvas.create_oval(
                impact_x - radius,
                impact_y - radius,
                impact_x + radius,
                impact_y + radius,
                fill=hit_color,
                outline=""
            )

            self.particles.append({
                "item": item,
                "world_x": impact_world_x,
                "world_y": impact_world_y,
                "vx": math.cos(angle) * world_speed,
                "vy": math.sin(angle) * world_speed,
                "radius": radius,
                "time": HIT_PARTICLE_DURATION,
                "duration": HIT_PARTICLE_DURATION,
                "start_color": hit_color,
                "fade_color": "#26112f" if (enemy or {}).get("kind") == "level5_boss"
                              else MAP_FLOOR_COLOR
            })


    def create_wall_hit_particles(
        self,
        impact_x,
        impact_y,
        incoming_dir_x,
        incoming_dir_y
    ):
        """
        Spawn world-anchored wall impact particles.

        Their position stays attached to the impact point in the map even if
        the centered player moves while the effect is still visible.
        """
        impact_world_x = self.player_x + (
            impact_x - self.player_center_x
        ) / self.world_to_pixel

        impact_world_y = self.player_y + (
            impact_y - self.player_center_y
        ) / self.world_to_pixel

        base_angle = math.atan2(
            -incoming_dir_y,
            -incoming_dir_x
        )

        spread = math.radians(
            WALL_PARTICLE_SPREAD_DEG
        )

        for _ in range(WALL_PARTICLE_COUNT):
            angle = base_angle + random.uniform(
                -spread,
                spread
            )

            screen_speed_per_second = random.uniform(
                WALL_PARTICLE_SPEED_MIN,
                WALL_PARTICLE_SPEED_MAX
            ) * self.ui_scale * 60.0

            world_speed = (
                screen_speed_per_second
                / self.world_to_pixel
            )

            radius = random.uniform(
                2.0,
                4.5
            ) * self.ui_scale

            item = self.canvas.create_oval(
                impact_x - radius,
                impact_y - radius,
                impact_x + radius,
                impact_y + radius,
                fill="#050505",
                outline=""
            )

            self.particles.append({
                "item": item,
                "world_x": impact_world_x,
                "world_y": impact_world_y,
                "vx": math.cos(angle) * world_speed,
                "vy": math.sin(angle) * world_speed,
                "radius": radius,
                "time": WALL_PARTICLE_DURATION,
                "duration": WALL_PARTICLE_DURATION,
                "start_color": "#050505",
                "fade_color": MAP_FLOOR_COLOR
            })


    def apply_enemy_knockback(self, enemy):
        # No bullet knockback can alter a Brawler/Ranger's locked charge position.
        if self.enemy_is_charging(enemy):
            return
        # Brawlers cannot be pushed by bullets during the full dash action.
        if enemy.get("kind") == "close" and enemy.get("attack") in ("dash_windup", "dash_active", "shortdash"):
            return
        if enemy.get("kind") in ("sentry", "level5_boss"):
            return
        if (enemy.get("kind") == "swarm" and enemy.get("attack") == "ground") or (enemy.get("kind") == "fencer" and enemy.get("attack") in ("spin", "lunge")):
            return
        if enemy.get("attack") is not None:
            return
        dx = enemy["x"] - self.player_x
        dy = enemy["y"] - self.player_y
        length = math.hypot(dx, dy)

        if length < 0.0001:
            dx = math.cos(self.gun_angle)
            dy = math.sin(self.gun_angle)
            length = 1.0

        nx = dx / length
        ny = dy / length
        push = 1.2 if enemy.get("kind")=="swarm" else 1.0
        enemy["vx"] = nx * KNOCKBACK_SPEED * push
        enemy["vy"] = ny * KNOCKBACK_SPEED * push
        enemy["move_time"] = KNOCKBACK_DURATION
        enemy["next_burst"] = max(enemy["next_burst"], KNOCKBACK_DURATION + 0.15)

    def raycast_obstacles_pseudocode(self):
        """
        Reserved for future standalone obstacles.

        Generated map boundaries are already implemented by
        raycast_map_wall(). Future boxes, pillars, destructible objects,
        etc. can be checked here and compared against enemy/wall hit distance.
        """
        pass


    def update_bullet_effects(self):
        dt = self.frame_dt

        remaining_projectiles = []
        for projectile in self.bullet_projectiles:
            if projectile.get("ricochet"):
                projectile["world_x"] += projectile["vx"] * dt
                projectile["world_y"] += projectile["vy"] * dt
                damping = math.exp(-5.0 * dt)
                projectile["vx"] *= damping
                projectile["vy"] *= damping
                speed = math.hypot(projectile["vx"], projectile["vy"])
                if speed < 12.0:
                    self.canvas.delete(projectile["item"])
                    self.canvas.delete(projectile["base_item"])
                    continue
                projectile["angle"] = math.atan2(projectile["vy"], projectile["vx"])
                sx,sy = self.world_to_screen(projectile["world_x"], projectile["world_y"])
                self.canvas.coords(projectile["item"], *self.bullet_shape_points(
                    sx, sy, projectile["angle"], BULLET_VISUAL_LENGTH*self.level3_effect_scale(),
                    BULLET_VISUAL_WIDTH*self.level3_effect_scale()))
                cx=sx-math.cos(projectile["angle"])*BULLET_VISUAL_LENGTH*.405*self.level3_effect_scale()
                cy=sy-math.sin(projectile["angle"])*BULLET_VISUAL_LENGTH*.405*self.level3_effect_scale()
                self.canvas.coords(projectile["base_item"], *self.oriented_rect_points(
                    cx,cy,projectile["angle"],BULLET_VISUAL_LENGTH*.13*self.level3_effect_scale(),
                    BULLET_VISUAL_WIDTH*self.level3_effect_scale()))
                remaining_projectiles.append(projectile)
                continue
            projectile["elapsed"] += dt
            projectile["trail_timer"] += dt
            progress = clamp(projectile["elapsed"] / projectile["duration"], 0.0, 1.0)
            world_x = projectile["start_world_x"] + (projectile["end_world_x"] - projectile["start_world_x"]) * progress
            world_y = projectile["start_world_y"] + (projectile["end_world_y"] - projectile["start_world_y"]) * progress
            sx, sy = self.world_to_screen(world_x, world_y)
            bullet_points = self.bullet_shape_points(
                sx,
                sy,
                projectile["angle"],
                BULLET_VISUAL_LENGTH * self.level3_effect_scale(),
                BULLET_VISUAL_WIDTH * self.level3_effect_scale(),
            )
            self.canvas.coords(projectile["item"], *bullet_points)
            # Separated flat rectangular base behind the rounded upper casing.
            base_cx = sx - math.cos(projectile["angle"]) * BULLET_VISUAL_LENGTH * 0.405 * self.level3_effect_scale()
            base_cy = sy - math.sin(projectile["angle"]) * BULLET_VISUAL_LENGTH * 0.405 * self.level3_effect_scale()
            self.canvas.coords(projectile["base_item"], *self.oriented_rect_points(
                base_cx, base_cy, projectile["angle"],
                BULLET_VISUAL_LENGTH * 0.13 * self.level3_effect_scale(),
                BULLET_VISUAL_WIDTH * self.level3_effect_scale()))

            while progress < 1.0 and projectile["trail_timer"] >= BULLET_TRAIL_SPAWN_INTERVAL:
                projectile["trail_timer"] -= BULLET_TRAIL_SPAWN_INTERVAL
                # Emit behind the casing, not on its nose or at the muzzle.
                back_dist = BULLET_VISUAL_LENGTH * 0.53 / self.world_to_pixel
                trail_x = world_x - math.cos(projectile["angle"]) * back_dist
                trail_y = world_y - math.sin(projectile["angle"]) * back_dist
                self.spawn_bullet_trail_particle(trail_x, trail_y)

            if progress >= 1.0:
                self.canvas.delete(projectile["item"])
                self.canvas.delete(projectile["base_item"])
                impact_x, impact_y = self.world_to_screen(projectile["end_world_x"], projectile["end_world_y"])
                if projectile["impact_type"] == "enemy":
                    enemy = projectile["enemy"]
                    if enemy is not None and enemy.get("alive", True):
                        enemy_color = enemy.get("color_key")
                        wrong_bullet = (self.current_level >= 3 and enemy_color in ("red", "blue")
                                        and projectile.get("bullet_color_key") != enemy_color)
                        invulnerable = self.enemy_is_invulnerable(enemy, projectile.get("bullet_color_key"))
                        if invulnerable:
                            rebound_angle = projectile["angle"] + math.pi + math.radians(random.uniform(-60, 60))
                            projectile["ricochet"] = True
                            projectile["harmless"] = True  # No further enemy collision/damage.
                            projectile["impact_type"] = "none"
                            projectile["enemy"] = None
                            projectile["world_x"], projectile["world_y"] = projectile["end_world_x"], projectile["end_world_y"]
                            projectile["vx"] = math.cos(rebound_angle) * 460.0
                            projectile["vy"] = math.sin(rebound_angle) * 460.0
                            projectile["angle"] = rebound_angle
                            remaining_projectiles.append(projectile)
                            continue
                        self.create_enemy_hit_particles(impact_x, impact_y, enemy)
                        # Flash the inner body without overriding bullet-type
                        # rings, guard indicators, or existing attack colors.
                        enemy["body_hit_flash_remaining"] = ENEMY_BODY_HIT_FLASH_TIME
                        enemy["hp"] = enemy.get("hp", 6) - 1
                        if enemy["hp"] <= 0:
                            self.kill_enemy(enemy)
                        else:
                            self.apply_enemy_knockback(enemy)
                elif projectile["impact_type"] == "wall":
                    self.create_wall_hit_particles(
                        impact_x,
                        impact_y,
                        projectile["dir_x"],
                        projectile["dir_y"],
                    )
                continue

            remaining_projectiles.append(projectile)

        self.bullet_projectiles = remaining_projectiles

        remaining_tracers = []

        for tracer in self.bullet_tracers:
            tracer["time"] -= dt

            if tracer["time"] <= 0:
                self.canvas.delete(
                    tracer["item"]
                )
                continue

            start_x, start_y = self.world_to_screen(
                tracer["start_world_x"],
                tracer["start_world_y"]
            )

            end_x, end_y = self.world_to_screen(
                tracer["end_world_x"],
                tracer["end_world_y"]
            )

            self.canvas.itemconfigure(tracer["item"],width=max(1,int(round(4*self.level3_effect_scale()))))
            self.canvas.coords(
                tracer["item"],
                start_x,
                start_y,
                end_x,
                end_y
            )

            remaining_tracers.append(
                tracer
            )

        self.bullet_tracers = remaining_tracers

        remaining_particles = []

        for particle in self.particles:
            particle["time"] -= dt

            if particle["time"] <= 0:
                self.canvas.delete(
                    particle["item"]
                )
                continue

            if particle.get("muzzle_attached"):
                particle["forward"] += particle["forward_v"] * dt
                particle["side"] += particle["side_v"] * dt
                damping = 0.94 ** (dt * 60.0)
                particle["forward_v"] *= damping
                particle["side_v"] *= damping
            else:
                particle["world_x"] += particle["vx"] * dt
                particle["world_y"] += particle["vy"] * dt
                damping = 0.94 ** (dt * 60.0)
                particle["vx"] *= damping
                particle["vy"] *= damping

            progress = 1.0 - (
                particle["time"]
                / particle["duration"]
            )

            color = blend_color(
                particle["start_color"],
                particle.get(
                    "fade_color",
                    MAP_FLOOR_COLOR
                ),
                progress
            )

            # Cache radius as world units once, then project at current zoom.
            # This also rescales particles still alive during the camera pan.
            radius_world = particle.setdefault("radius_world",
                particle["radius"] / max(0.001,self.level3_effect_scale()))
            radius = radius_world * self.level3_effect_scale() * (
                1.0 - progress * 0.55
            )

            if particle.get("muzzle_attached"):
                tip_x, tip_y = self.get_barrel_tip()
                ca, sa = math.cos(self.gun_angle), math.sin(self.gun_angle)
                screen_x = tip_x + ca * particle["forward"] - sa * particle["side"]
                screen_y = tip_y + sa * particle["forward"] + ca * particle["side"]
            else:
                screen_x, screen_y = self.world_to_screen(
                    particle["world_x"], particle["world_y"]
                )

            self.canvas.coords(
                particle["item"],
                screen_x - radius,
                screen_y - radius,
                screen_x + radius,
                screen_y + radius
            )

            self.canvas.itemconfigure(
                particle["item"],
                fill=color
            )

            remaining_particles.append(
                particle
            )

        self.particles = remaining_particles


    def update_dash_cooldown(self):
        """
        Update the 1.5-second dash cooldown and the small bar below the player.

        The bar appears as soon as a dash starts, refills left-to-right during
        cooldown, then disappears once the dash is available again.
        """
        if self.dash_cooldown_remaining > 0.0:
            self.dash_cooldown_remaining = max(
                0.0,
                self.dash_cooldown_remaining - self.frame_dt
            )

            progress = 1.0 - (
                self.dash_cooldown_remaining
                / DASH_COOLDOWN
            )

            progress = clamp(
                progress,
                0.0,
                1.0
            )

            fill_right = (
                self.dash_bar_left
                + self.dash_bar_width * progress
            )

            self.canvas.coords(
                self.dash_bar_fill,
                self.dash_bar_left,
                self.dash_bar_top,
                fill_right,
                self.dash_bar_bottom
            )

            self.canvas.itemconfigure(
                self.dash_bar_bg,
                state="normal"
            )

            self.canvas.itemconfigure(
                self.dash_bar_fill,
                state="normal"
            )

        else:
            self.canvas.itemconfigure(
                self.dash_bar_bg,
                state="hidden"
            )

            self.canvas.itemconfigure(
                self.dash_bar_fill,
                state="hidden"
            )

    def create_dash_trail(self):
        """Create one player ghost at the current WORLD position."""
        r = self.player_world_radius * self.level3_effect_scale()
        inner_r = max(1.0, r - BASE_RING_THICKNESS*self.level3_effect_scale())

        screen_x, screen_y = self.world_to_screen(
            self.player_x,
            self.player_y
        )

        outer_item = self.canvas.create_oval(
            screen_x - r,
            screen_y - r,
            screen_x + r,
            screen_y + r,
            fill=PLAYER_OUTER,
            outline=""
        )

        inner_item = self.canvas.create_oval(
            screen_x - inner_r,
            screen_y - inner_r,
            screen_x + inner_r,
            screen_y + inner_r,
            fill=PLAYER_INNER,
            outline=""
        )

        self.dash_trails.append({
            "outer": outer_item,
            "inner": inner_item,
            "world_x": self.player_x,
            "world_y": self.player_y,
            "time": DASH_TRAIL_DURATION,
            "duration": DASH_TRAIL_DURATION
        })

    def update_dash_trails(self):
        """Move/fade dash ghosts with the world instead of the player."""
        dt = self.frame_dt
        remaining = []

        for trail in self.dash_trails:
            trail["time"] -= dt

            if trail["time"] <= 0:
                self.canvas.delete(
                    trail["outer"]
                )
                self.canvas.delete(
                    trail["inner"]
                )
                continue

            progress = 1.0 - (
                trail["time"]
                / trail["duration"]
            )

            screen_x, screen_y = self.world_to_screen(
                trail["world_x"],
                trail["world_y"]
            )

            # Shrink slightly while fading, matching the ghosted look in
            # the supplied example.
            radius = self.player_world_radius * self.level3_effect_scale() * (
                1.0 - progress * 0.28
            )

            inner_radius = max(1.0, radius - BASE_RING_THICKNESS*self.level3_effect_scale())

            outer_color = blend_color(
                PLAYER_OUTER,
                MAP_FLOOR_COLOR,
                progress * 0.82
            )

            inner_color = blend_color(
                PLAYER_INNER,
                MAP_FLOOR_COLOR,
                progress * 0.82
            )

            self.canvas.coords(
                trail["outer"],
                screen_x - radius,
                screen_y - radius,
                screen_x + radius,
                screen_y + radius
            )

            self.canvas.coords(
                trail["inner"],
                screen_x - inner_radius,
                screen_y - inner_radius,
                screen_x + inner_radius,
                screen_y + inner_radius
            )

            self.canvas.itemconfigure(
                trail["outer"],
                fill=outer_color
            )

            self.canvas.itemconfigure(
                trail["inner"],
                fill=inner_color
            )

            remaining.append(
                trail
            )

        self.dash_trails = remaining


    def current_combat_batch(self):
        """Current five-stage loop, inferred from the active stage IDs."""
        active = sorted(i for i in self.active_enemy_stage_ids if isinstance(i, int) and i >= 0)
        if not active:
            return None
        first = (active[0] // STAGES_PER_CHECKPOINT) * STAGES_PER_CHECKPOINT
        return list(range(first, first + STAGES_PER_CHECKPOINT))

    def choose_death_hint(self):
        """Select one localized general or current-level hint for each death."""
        hints_en = [
            "Dodge enemy attacks by avoiding the area where the attack lands.",
            "Dashing using Space to quickly gain distance against enemies.",
            "Focus on moving with your left hand, and attack with your right.",
        ]
        level_en = {
            1: ["Don't stop moving to avoid long ranged attacks.",
                "Keep your distance with the enemy to prevent getting swarmed."],
            2: ["Focus on the enemy that attempts to rush you first.",
                "When an enemy has a X highlight, they are immune to damage."
                if self.colorblind_mode else
                "When an enemy has white outline, they are immune to damage."],
            3: ["Swap bullet with your right mouse button."],
            4: ["The central turret is only vulnerable when no enemies are nearby.",
                "Deal with other enemies first while avoiding the turret attacks."],
            5: ["Keep an eye on the boss, it weakness is constantly changing.",
                "Remember to swap bullet with the right mouse button."],
        }
        hints_zh = [
            "避開敵人攻擊將落下的區域，以閃躲攻擊。",
            "按下空白鍵衝刺，可以快速與敵人拉開距離。",
            "左手專注移動，右手負責瞄準與攻擊。",
        ]
        level_zh = {
            1: ["持續移動，以避開遠距離攻擊。",
                "與敵人保持距離，避免遭到包圍。"],
            2: ["優先對付試圖衝向你的敵人。",
                "敵人出現 X 標記時，表示其免疫傷害。"
                if self.colorblind_mode else
                "敵人出現白色外框時，表示其免疫傷害。"],
            3: ["使用滑鼠右鍵切換子彈。"],
            4: ["附近沒有其他敵人時，中央砲塔才會受到傷害。",
                "先處理其他敵人，同時避開砲塔攻擊。"],
            5: ["注意頭目，它的弱點會不斷改變。",
                "記得使用滑鼠右鍵切換子彈。"],
        }
        if self.menu_language == "zh":
            return random.choice(hints_zh + level_zh.get(self.current_level, []))
        return random.choice(hints_en + level_en.get(self.current_level, []))

    def enemy_is_charging(self, enemy):
        """Only telegraph/windup phases; active dashes are intentionally mobile."""
        return enemy.get("attack") in CHARGING_ATTACKS.get(enemy.get("kind"), ())

    def kill_player(self, source=None):
        manual_respawn = source == "pause_respawn"
        # Manual respawn is deliberate: bypass immunity and cause a fatal hit.
        if not manual_respawn and (self.player_invincible or self.player_damage_immunity > 0
                                  or self.dash_remaining > 0.0):
            return
        if self.death_phase is not None or self.level_completed or self.in_menu:
            return
        if manual_respawn:
            self.player_health = 1
        self.loop_took_damage = True
        # Only real damage (not dash, immunity or invincibility) consumes the
        # post-regeneration penalty. Fatal damage already incurs the existing
        # -1 death penalty, so do not deduct twice for a single hit.
        post_regen_hit = (not manual_respawn and
                          self.player_post_regen_penalty_timer > 0.0)
        self.player_post_regen_penalty_timer = 0.0
        self.player_health -= 1
        if post_regen_hit and self.player_health > 0:
            self.change_difficulty(-1)
        self.player_hit_flash_remaining = PLAYER_HIT_FLASH_TIME
        self.player_time_since_hit = 0.0
        self.full_health_streak = 0.0
        self.full_health_kill_units = 0
        self.update_health_hud()
        if self.player_health > 0:
            self.player_damage_immunity = PLAYER_POST_HIT_IMMUNITY
            self.update_health_hud()
            return
        self.death_phase = "corpse"
        if self.current_level == 4:
            # Protection lines are decorations, not attacks; remove them as
            # soon as the final heart is lost, rather than after respawning.
            self.clear_sentry_guard_links()
        # A manual pause-menu respawn uses the full death/respawn animation
        # but must not count as a difficulty loss or write a difficulty log entry.
        if not manual_respawn:
            self.change_difficulty(-1)
        # This is additional to the ordinary -1 death penalty, and excludes
        # intentional respawns invoked from the Pause Menu.
        self.record_quick_respawn_death(manual_respawn=manual_respawn)
        for enemy in self.enemies:
            enemy["alerted"] = False
            enemy["direct_alert"] = False
            enemy["outside_time"] = 0.0
            # Preserve the existing world-anchored warning until the screen
            # has actually faded to black; then discard it.
            enemy["attack_frozen_on_death"] = None
            # Existing attacks and world-anchored warning marks remain live
            # until the fade becomes fully black.

            enemy["move_time"] = 0.0
        self.death_elapsed = 0.0
        self.death_respawned = False
        # Save the arena camera BEFORE the death fade starts. During the
        # fully black hold, return the viewport/world scale to the pre-arena
        # view without revealing the camera change.
        # Do not change the starting-path death sequence in Levels 1-4.
        if self.current_level == 5 and getattr(self, "level5_arena_entered", False):
            self.level5_death_zoom = {
                "from_view": (self.level3_view_width, self.level3_view_height),
                "from_scale": self.world_to_pixel,
                "from_center": (self.player_center_x, self.player_center_y),
            }
        else:
            self.level5_death_zoom = None
        self.camera_zoom = 1.0
        self.mouse_held = False
        self.right_mouse_held = False
        self.keys_down.clear()
        self.loop_death_count += 1
        self.death_free_loop_streak = 0
        # Leave a dark player-colored corpse at the exact death location.
        if self.death_corpse is not None:
            self.canvas.delete(self.death_corpse["item"])
        x, y = self.world_to_screen(self.player_x, self.player_y)
        corpse = self.canvas.create_oval(
            x - self.player_world_radius*self.level3_effect_scale(),
            y - self.player_world_radius*self.level3_effect_scale(),
            x + self.player_world_radius*self.level3_effect_scale(),
            y + self.player_world_radius*self.level3_effect_scale(),
            fill="#080b35", outline="#101b72", width=max(1,int(round(self.ring_thickness*self.level3_effect_scale()/max(.01,self.ui_scale)*.5))))
        # Push the corpse away from the closest living enemy; fall back to a
        # random direction for Numpad 7 debugging without nearby enemies.
        nearby = [e for e in self.enemies if e.get("alive", True)]
        closest = min(nearby, key=lambda e: (e["x"]-self.player_x)**2 + (e["y"]-self.player_y)**2) if nearby else None
        if closest is not None:
            dx, dy = self.player_x-closest["x"], self.player_y-closest["y"]
            magnitude = math.hypot(dx, dy)
        else:
            dx, dy, magnitude = 1.0, -0.4, math.hypot(1.0, -0.4)
        if magnitude < 0.001:
            dx, dy, magnitude = 1.0, 0.0, 1.0
        self.death_corpse = {"item": corpse, "x": self.player_x, "y": self.player_y,
                             "vx": 65.0*dx/magnitude, "vy": 65.0*dy/magnitude}
        self.death_camera_x, self.death_camera_y = self.player_x, self.player_y
        for sprite in (self.player_outer, self.player_inner, self.gun_barrel, self.gun_breach, self.gun_breach_rear, self.laser_line):
            self.canvas.itemconfigure(sprite, state="hidden")
        if not self.death_overlays:
            black = self.canvas.create_rectangle(0, 0, self.main_size, self.main_size,
                fill="#000000", outline="", state="hidden")
            self.death_overlays = [black]
        self.death_opacity_window = tk.Toplevel(self.root)
        self.death_opacity_window.overrideredirect(True)
        self.death_opacity_window.attributes("-topmost", True)
        self.death_opacity_window.configure(bg="#000000")
        self.death_opacity_window.attributes("-alpha", 0.0)
        self.death_opacity_window.geometry(f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}")
        self.death_opacity_window.withdraw()
        # Each death gets one hint. Its text remains hidden until full blackout.
        self.death_hint_text = self.choose_death_hint()
        self.death_hint_label = tk.Label(
            self.death_opacity_window, text=self.death_hint_text,
            fg="#f0f0f0", bg="#000000", justify="center",
            font=("Arial", max(13, int(21*self.ui_scale)), "bold"),
            wraplength=max(200, int(self.window_width*0.87)),
            borderwidth=0, highlightthickness=0)
        self.death_hint_label.place_forget()

    def respawn_from_death(self):
        self.player_post_regen_penalty_timer = 0.0
        if getattr(self, 'current_level', 1) == 5:
            # Reset the ENTIRE encounter while fully faded to black. This
            # restores the starting road, fog, unretracted mesh, initial
            # zoom/camera, dormant 100-HP boss, attack timers and HUD.
            # In particular, do not respawn directly inside the boss arena.
            for projectile in self.bullet_projectiles:
                for key in ('base_item', 'item'):
                    if projectile.get(key) is not None:
                        self.canvas.delete(projectile[key])
            self.bullet_projectiles.clear()
            for tracer in self.bullet_tracers:
                if tracer.get('item') is not None:
                    self.canvas.delete(tracer['item'])
            self.bullet_tracers.clear()
            for particle in self.particles:
                if particle.get('item') is not None:
                    self.canvas.delete(particle['item'])
            self.particles.clear()
            for trail in self.dash_trails:
                self.canvas.delete(trail['outer'])
                self.canvas.delete(trail['inner'])
            self.dash_trails.clear()
            for item in self.enemy_attack_items:
                self.canvas.delete(item)
            self.enemy_attack_items.clear()
            self.enemy_blasts.clear()
            self.enemy_blast_particles.clear()
            self.prepare_level5_from_menu(reuse_prepared=True)
            # The encounter is rebuilt behind fully opaque black. It must
            # start with a fresh camera rather than replaying death zoom.
            self.level5_death_zoom = None
            self.ammo_current = self.ammo_max
            self.reloading = False
            self.reload_remaining = 0.0
            self.shot_cooldown_remaining = 0.0
            self.weapon_swap_remaining = 0.0
            self.weapon_swap_cooldown_remaining = 0.0
            self.laser_hidden_remaining = 0.0
            self.current_bullet_color = 'red'
            self.dash_remaining = 0.0
            self.dash_cooldown_remaining = 0.0
            self.respawn_immunity = 2.0
            self.player_health = self.player_max_health
            self.player_damage_immunity = 0.0
            self.player_hit_flash_remaining = 0.0
            self.player_time_since_hit = 0.0
            self.player_post_regen_penalty_timer = 0.0
            self.update_health_hud()
            self.update_ammo_display()
            self.update_status_bar()
            return
        if getattr(self, "current_level", 1) == 4:
            # Also clear stale per-enemy link IDs before recreating the loop.
            self.clear_sentry_guard_links()
        if getattr(self, "current_level", 1) == 3:
            if self.level3_road_active:
                # Keep already-cleared sections and the tutorial. Only reset
                # the checkpoint section's close-range enemies.
                checkpoint = min(self.level3_checkpoint_stage, len(self.level3_road_sections)-1)
                section = self.level3_road_sections[checkpoint]
                self.level3_road_stage = checkpoint
                # If death interrupted the camera pan, clear deferred corpses
                # now; there is no completed transition to clean them later.
                if self.level3_pan is not None:
                    previous_stage = self.level3_pan.get("previous_stage")
                    if previous_stage is not None:
                        self.unload_level3_road_section(previous_stage, rebuild=False)
                        following = checkpoint + 1
                        if self.endless_mode or following <= LEVEL3_ROAD_COMBAT_SECTIONS:
                            self.load_level3_road_section(following, rebuild=False)
                        self.rebuild_world_visuals()
                self.level3_pan = None
                self.prepare_level3_road_fog()
                self.level3_road_camera_x, self.level3_road_camera_y = section["center"]
                self.player_x, self.player_y = section["center"]
                self.level3_road_transition = 1.0
                self.level3_ending_resize_progress = (1.0 if (not self.endless_mode and checkpoint == LEVEL3_ROAD_COMBAT_SECTIONS) else 0.0)
                self.level3_road_finish = False
                self.level_completed = False
                # Restore the correct square viewport at the ending checkpoint
                # instead of briefly reverting to the narrower combat-road view.
                ending_checkpoint = (not self.endless_mode and
                                     checkpoint == LEVEL3_ROAD_COMBAT_SECTIONS)
                target_window = (self.level3_ending_window if ending_checkpoint
                                 else self.level3_target_window)
                self.apply_level3_viewport(*target_window)
                if ending_checkpoint:
                    self.prepare_level3_ending_fog()
                    self.world_to_pixel = min(target_window[0]/1800.0,
                                              target_window[1]/1800.0)
                else:
                    self.world_to_pixel = min(target_window[0]/1500.0,
                                              target_window[1]/1800.0)
                self.level3_road_zoom = self.world_to_pixel / self.ui_scale
                self.player_center_x = self.level3_view_width * 0.5
                self.player_center_y = self.level3_view_height * 0.5
                self.sync_level3_player_camera(self.level3_road_zoom)
                self.level3_camera_barrier_rects = self.level3_camera_barriers()
                stage_id = section["stage_id"]
                kept_enemies, kept_shapes = [], []
                for enemy, shapes in zip(self.enemies, self.enemy_shapes):
                    if enemy.get("stage") == stage_id:
                        for item in shapes:
                            self.canvas.delete(item)
                        if enemy.get("cb_icon") is not None:
                            self.canvas.delete(enemy["cb_icon"])
                    else:
                        kept_enemies.append(enemy)
                        kept_shapes.append(shapes)
                self.enemies, self.enemy_shapes = kept_enemies, kept_shapes
                self.level3_spawned_road_stages.discard(checkpoint)
                self.level2_corpse_hazards=[]
                self.spawn_level3_road_section(checkpoint)
                self.update_enemy_bar()
            else:
                # Death inside the tutorial still restarts its starting room.
                self.prepare_level3_from_menu()
            self.ammo_current = self.ammo_max
            self.reloading = False
            self.reload_remaining = 0.0
            self.shot_cooldown_remaining = 0.0
            self.weapon_swap_remaining = 0.0
            self.weapon_swap_cooldown_remaining = 0.0
            self.current_bullet_color = "red"
            self.dash_remaining = 0.0
            self.dash_cooldown_remaining = 0.0
            self.respawn_immunity = 2.0
            self.player_health = self.player_max_health
            self.player_damage_immunity = 0.0
            self.player_hit_flash_remaining = 0.0
            self.player_time_since_hit = 0.0
            self.player_post_regen_penalty_timer = 0.0
            self.update_health_hud()
            self.update_ammo_display()
            self.update_status_bar()
            return
        if getattr(self, "current_level", 1) == 4:
            if getattr(self,"level4_loops_unlocked",False):
                # If death occurred between a cleared gate and the new entry,
                # advance to the new checkpoint before respawning.
                self.complete_level4_area_transition(force=True)
                self.player_x,self.player_y = self.level4_checkpoint_point
                if self.level4_ending_region is None:
                    # Recreate only the current loop's encounter. The old
                    # loop stays deleted and the caution stripe stays solid.
                    stages={a["stage_id"] for a in self.level4_arenas}
                    survivors=[];survivor_shapes=[]
                    for enemy,shapes in zip(self.enemies,self.enemy_shapes):
                        if enemy.get("stage") in stages:
                            for item in shapes:self.canvas.delete(item)
                            for key in ("cb_icon","invul_icon","sentry_cannon_item"):
                                if enemy.get(key) is not None:self.canvas.delete(enemy[key])
                        else:
                            survivors.append(enemy);survivor_shapes.append(shapes)
                    self.enemies,self.enemy_shapes=survivors,survivor_shapes
                    for effect in getattr(self,"sentry_death_effects",[]):
                        self.canvas.delete(effect["ring"])
                        for piece in effect["debris"]:
                            self.canvas.delete(piece["item"])
                    self.sentry_death_effects=[]
                    for particle in getattr(self,"sentry_fx_particles",[]):
                        self.canvas.delete(particle["item"])
                    self.sentry_fx_particles=[]
                    self.level2_corpse_hazards.clear()
                    self.level4_active_index=0
                    self.active_enemy_stage_ids.clear()
                    for arena in self.level4_arenas:
                        self.spawn_level4_arena_pack(arena)
                    self.active_enemy_stage_ids={self.level4_arenas[0]["stage_id"]}
            else:
                self.prepare_level4_from_menu(reuse_prepared=True)
                self.player_x, self.player_y = self.level4_spawn_point
            self.player_center_x = self.main_size / 2.0
            self.player_center_y = self.main_size / 2.0
            self.ammo_current = self.ammo_max
            self.reloading = False
            self.reload_remaining = 0.0
            self.shot_cooldown_remaining = 0.0
            self.weapon_swap_remaining = 0.0
            self.weapon_swap_cooldown_remaining = 0.0
            self.current_bullet_color = "red"
            self.dash_remaining = 0.0
            self.dash_cooldown_remaining = 0.0
            self.respawn_immunity = 2.0
            self.player_health = self.player_max_health
            self.player_damage_immunity = 0.0
            self.player_hit_flash_remaining = 0.0
            self.player_time_since_hit = 0.0
            self.keys_down.clear()
            self.update_health_hud()
            self.update_ammo_display()
            self.update_status_bar()
            return
        if getattr(self, "current_level", 1) == 2:
            self.player_x, self.player_y = getattr(self, "level2_respawn_point", (0.0, 650.0))
            self.level2_elevator_phase = None
            self.level2_door_closure = 0.0
            self.level2_elevator_cooldown = 2.0
            # Re-create the current combat batch with Level 2 enemy types only.
            combat_stages = [stage["index"] for stage in self.stage_definitions
                             if stage.get("type") in ("normal", "arena")]
            for shapes in self.enemy_shapes:
                for item in shapes:
                    self.canvas.delete(item)
            self.enemies.clear()
            self.enemy_shapes.clear()
            if self.level2_loop_index > 0 and not getattr(self, "level2_is_ending_layout", False):
                self.spawn_enemies_for_stages(combat_stages)
            self.ammo_current = self.ammo_max
            self.reloading = False
            self.reload_remaining = 0.0
            self.shot_cooldown_remaining = 0.0
            self.dash_remaining = 0.0
            self.dash_cooldown_remaining = 0.0
            self.respawn_immunity = 2.0
            self.player_health = self.player_max_health
            self.player_damage_immunity = 0.0
            self.player_hit_flash_remaining = 0.0
            self.player_time_since_hit = 0.0
            self.player_post_regen_penalty_timer = 0.0
            self.update_health_hud()
            self.update_ammo_display()
            self.update_status_bar()
            return
        batch = self.current_combat_batch()
        # At the start of the game there is no cleared checkpoint: use the
        # first tutorial spawn rather than teleporting into a locked checkpoint.
        eligible = [cp for cp in self.checkpoints if cp.get("unlocked")]
        if eligible:
            cp = max(eligible, key=lambda c: c["index"])
            self.player_x, self.player_y = rect_center(cp["blue_rect"])
        else:
            self.player_x, self.player_y = 0.0, 2125.0
        if not self.tutorial_enemy_defeated:
            # Restore the lone side-path enemy while the tutorial is active.
            survivors, shapes = [], []
            for enemy, visual in zip(self.enemies, self.enemy_shapes):
                if enemy.get("stage") == -2:
                    self.canvas.delete(visual[0])
                    self.canvas.delete(visual[1])
                else:
                    survivors.append(enemy)
                    shapes.append(visual)
            self.enemies, self.enemy_shapes = survivors, shapes
            self.spawn_enemies_for_stages([-2])
        if batch is not None and self.tutorial_enemy_defeated:
            indices = set(batch)
            retained_enemies, retained_shapes = [], []
            for enemy, visual in zip(self.enemies, self.enemy_shapes):
                if enemy.get("stage") in indices:
                    self.canvas.delete(visual[0])
                    self.canvas.delete(visual[1])
                else:
                    retained_enemies.append(enemy)
                    retained_shapes.append(visual)
            self.enemies, self.enemy_shapes = retained_enemies, retained_shapes
            self.cleared_stages.difference_update(indices)
            self.spawn_enemies_for_stages(batch)
        self.ammo_current = self.ammo_max
        self.reloading = False
        self.reload_remaining = 0.0
        self.shot_cooldown_remaining = 0.0
        self.dash_remaining = 0.0
        self.dash_cooldown_remaining = 0.0
        self.respawn_immunity = 2.0
        self.player_health = self.player_max_health
        self.player_damage_immunity = 0.0
        self.player_hit_flash_remaining = 0.0
        self.player_time_since_hit = 0.0
        self.update_health_hud()
        self.update_ammo_display()
        self.update_status_bar()

    def update_level5_death_zoom(self, elapsed):
        """Restore the Level 5 camera invisibly during the full-black hold.

        The encounter reset follows the camera reset while fully obscured,
        so neither the viewport change nor the rebuild appears on fade-in.
        """
        state = getattr(self, "level5_death_zoom", None)
        if state is None or self.death_respawned or self.current_level != 5:
            return
        # Resize the arena camera only while fully black (1.2s -> 1.8s),
        # so the change in viewport scale cannot be seen during fade-out.
        t = clamp((elapsed - DEATH_FADE_OUT_DURATION) / 0.60, 0.0, 1.0)
        eased = t * t * (3.0 - 2.0 * t)
        def interpolate(start, end):
            return start + (end - start) * eased
        start_width, start_height = state["from_view"]
        width = round(interpolate(start_width, self.main_size))
        height = round(interpolate(start_height, self.main_size))
        self.apply_level3_viewport(width, height)
        self.world_to_pixel = interpolate(state["from_scale"], self.ui_scale)
        self.player_center_x = interpolate(state["from_center"][0], width * .5)
        self.player_center_y = interpolate(state["from_center"][1], height * .5)
        self.sync_level3_player_camera(self.world_to_pixel)

    def update_death_effects(self):
        if self.respawn_immunity > 0:
            self.respawn_immunity = max(0.0, self.respawn_immunity - self.frame_dt)

        if self.death_phase is None:
            return

        self.death_elapsed += self.frame_dt
        elapsed = self.death_elapsed
        black = self.death_overlays[0]
        # Animate before projecting the corpse and sizing the fade overlay,
        # so all three follow exactly the same camera frame.
        self.update_level5_death_zoom(elapsed)
        def set_death_opacity(alpha):
            win = getattr(self, "death_opacity_window", None)
            if win is None:
                return
            if alpha <= 0:
                win.withdraw()
            else:
                win.geometry(f"{self.window_width}x{self.window_height}+{self.main_x}+{self.main_y}")
                win.attributes("-alpha", min(1.0, max(0.0, alpha)))
                win.deiconify()
                win.lift()

        # Corpses coast away from the hit while friction gradually stops them.
        corpse = self.death_corpse
        if corpse is not None and not self.death_respawned:
            dt = self.frame_dt
            corpse_radius = self.player_world_radius * 0.68
            next_x = corpse["x"] + corpse["vx"] * dt
            next_y = corpse["y"] + corpse["vy"] * dt
            if self.point_is_walkable(next_x, corpse["y"], corpse_radius):
                corpse["x"] = next_x
            else:
                corpse["vx"] = 0.0
            if self.point_is_walkable(corpse["x"], next_y, corpse_radius):
                corpse["y"] = next_y
            else:
                corpse["vy"] = 0.0
            friction = math.exp(-2.8 * dt)
            corpse["vx"] *= friction
            corpse["vy"] *= friction
            # Keep the death camera anchored at the death location. The corpse
            # still receives knockback, but enemies and scenery do not drift
            # on screen as though they were moving with the player.
            sx, sy = self.world_to_screen(corpse["x"], corpse["y"])
            radius = self.player_world_radius * self.level3_effect_scale() * self.camera_zoom
            self.canvas.coords(corpse["item"], sx-radius, sy-radius, sx+radius, sy+radius)
            self.canvas.tag_raise(corpse["item"])

        # Immediate 1.2s fade-out, 2.0s fully black, then 1.0s fade-in.
        # The Level 5 camera reset runs behind black, never during the visible fade.
        self.camera_zoom = 1.0
        if elapsed < DEATH_FADE_OUT_DURATION:
            set_death_opacity(elapsed / DEATH_FADE_OUT_DURATION)
        elif elapsed < DEATH_BLACK_END:
            set_death_opacity(1.0)
            # Reset at 1.8s, once the hidden Level 5 camera has finished zooming.
            if elapsed >= DEATH_FADE_OUT_DURATION + 0.60 and not self.death_respawned:
                for e in self.enemies:
                    e["attack"] = None
                    e["attack_time"] = 0.0
                    e["attack_frozen_on_death"] = None
                    e["projectiles"].clear()
                self.enemy_blasts.clear()
                self.enemy_blast_particles.clear()
                self.respawn_from_death()
                self.death_respawned = True
                if corpse is not None:
                    self.canvas.delete(corpse["item"])
                    self.death_corpse = None
                self.death_camera_x = self.player_x
                self.death_camera_y = self.player_y
        elif elapsed < DEATH_SEQUENCE_END:
            for sprite in (self.player_outer, self.player_inner, self.gun_barrel,
                           self.gun_breach, self.gun_breach_rear, self.laser_line):
                self.canvas.itemconfigure(sprite, state="normal")
            self.update_gun_barrel()
            set_death_opacity(1.0 - (elapsed - DEATH_BLACK_END) / DEATH_FADE_IN_DURATION)
        else:
            set_death_opacity(0.0)
            try:
                self.death_opacity_window.destroy()
            except (tk.TclError, AttributeError):
                pass
            self.death_opacity_window = None
            self.death_hint_label = None
            self.death_phase = None
            # Begin grace and the 10-second quick-death window only once the
            # player is visible again after respawning.
            self.seconds_since_respawn = 0.0
            self.respawn_enemy_ignore_remaining = RESPAWN_ENEMY_TARGET_GRACE
            # Clear any surviving enemy's acquired target or unfinished attack.
            # Newly spawned enemies and the reset Level 5 boss are covered too.
            for enemy in self.enemies:
                if not enemy.get("alive", True):
                    continue
                enemy["alerted"] = False
                enemy["direct_alert"] = False
                enemy["outside_time"] = 0.0
                enemy["attack"] = None
                enemy["attack_time"] = 0.0
                enemy["attack_hit_timer"] = 0.0
                enemy["move_time"] = 0.0
                enemy["vx"] = enemy["vy"] = 0.0
                enemy.get("projectiles", []).clear()
            self.respawn_immunity = max(self.respawn_immunity, RESPAWN_ENEMY_TARGET_GRACE)
            self.death_camera_x = None
            self.death_camera_y = None
            for sprite in (self.player_outer, self.player_inner, self.gun_barrel,
                           self.gun_breach, self.gun_breach_rear, self.laser_line):
                self.canvas.itemconfigure(sprite, state="normal")
            self.update_gun_barrel()
        self.canvas.itemconfigure(black, state="hidden")

        # Pop the hint upward from the bottom once the screen has gone black.
        # It remains on the opaque overlay throughout the black hold and
        # fades along with the overlay during the 1-second fade-in.
        if self.death_hint_label is not None:
            if elapsed >= DEATH_FADE_OUT_DURATION and elapsed < DEATH_SEQUENCE_END:
                appear = clamp((elapsed - DEATH_FADE_OUT_DURATION) / 0.32, 0.0, 1.0)
                eased = appear*appear*(3.0 - 2.0*appear)
                self.death_hint_label.configure(wraplength=max(200, int(self.window_width*0.87)))
                self.death_hint_label.place(relx=0.5, rely=1.03 - 0.10*eased, anchor="s")
            else:
                self.death_hint_label.place_forget()

        # The main loop keeps player sprites hidden until fade-in begins.
        if self.death_phase is not None and elapsed < DEATH_BLACK_END:
            for sprite in (self.player_outer, self.player_inner, self.gun_barrel,
                           self.gun_breach, self.gun_breach_rear, self.laser_line):
                self.canvas.itemconfigure(sprite, state="hidden")
            self.canvas.tag_raise(black)

    def update_player(self):
        # Do not let WASD/dash fight the scripted Level 5 entry animation.
        if self.current_level == 5 and getattr(self,"level5_entry_transition",None) is not None:
            return
        # Input stays enabled during road camera pans; the camera never drags
        # the player. The invisible screen bands limit movement instead.
        dt = self.frame_dt

        left = (
            "a" in self.keys_down
            or "left" in self.keys_down
        )

        right = (
            "d" in self.keys_down
            or "right" in self.keys_down
        )

        up = (
            "w" in self.keys_down
            or "up" in self.keys_down
        )

        down = (
            "s" in self.keys_down
            or "down" in self.keys_down
        )

        dx = int(right) - int(left)
        dy = int(down) - int(up)

        # Dash now acts only as a temporary speed boost.
        # Movement direction still comes entirely from the currently held keys.
        dashing = self.dash_remaining > 0.0

        if dashing:
            self.dash_remaining = max(
                0.0,
                self.dash_remaining - dt
            )

            self.dash_trail_timer -= dt

            if self.dash_trail_timer <= 0.0:
                self.create_dash_trail()
                self.dash_trail_timer += DASH_TRAIL_INTERVAL

        if dx == 0 and dy == 0:
            return

        if dx != 0 and dy != 0:
            dx *= 0.70710678
            dy *= 0.70710678

        speed_multiplier = (
            DASH_SPEED_MULTIPLIER
            if dashing
            else 1.0
        )

        distance = (
            self.move_speed
            * speed_multiplier
            * dt
        )

        move_x = dx * distance
        move_y = dy * distance

        target_x = (
            self.player_x + move_x
        )

        target_y = (
            self.player_y + move_y
        )

        radius = self.player_world_radius

        # Full movement first.
        if self.level3_player_walkable(
            target_x,
            target_y,
            radius
        ):
            self.player_x = target_x
            self.player_y = target_y
            return

        # Fall back to wall sliding. Hitting a wall no longer cancels the
        # speed boost; the player can continue steering for the remaining
        # dash duration.
        if (
            move_x != 0.0
            and self.level3_player_walkable(
                target_x,
                self.player_y,
                radius
            )
        ):
            self.player_x = target_x

        if (
            move_y != 0.0
            and self.level3_player_walkable(
                self.player_x,
                target_y,
                radius
            )
        ):
            self.player_y = target_y


    def enemy_has_line_of_sight(self, enemy):
        """Check terrain between an enemy and the player for obstruction."""
        dx = self.player_x - enemy["x"]
        dy = self.player_y - enemy["y"]
        distance = math.hypot(dx, dy)
        if distance < 0.001:
            return True
        steps = max(1, math.ceil(distance / 12.0))
        for step in range(1, steps):
            t = step / steps
            if not self.point_is_walkable(enemy["x"] + dx*t, enemy["y"] + dy*t, 2.0):
                return False
        return True

    def enemy_view_radius(self, enemy):
        """Direct player detection radius (world units), not the fog radius.

        The tutorial/template opponent is `kind="tutorial"`. On Level 3
        every other enemy type has the longer 3000-unit awareness radius;
        Level 4 Sentries detect at 850, while ordinary enemies retain 600.
        """
        if self.current_level == 4 and enemy.get("kind") == "sentry":
            return SENTRY_DETECTION_RANGE
        if self.current_level == 3 and enemy.get("kind") != "tutorial":
            return LEVEL3_NON_TEMPLATE_VIEW_RADIUS
        if self.current_level == 5:
            return LEVEL5_ENEMY_VIEW_RADIUS
        return ENEMY_DETECTION_DISTANCE

    def update_enemies(self):
        if self.death_phase is not None or self.respawn_enemy_ignore_remaining > 0.0:
            return
        dt = self.frame_dt
        # Enemy awareness uses world-space radii, independent of camera zoom
        # and the visible fog radius. Each enemy type is checked individually.
        for enemy in self.enemies:
            if not enemy.get("alive", True):
                if enemy["death_time"] > 0:
                    enemy["death_time"] = max(0, enemy["death_time"] - dt)
                    if enemy.get("kind") != "sentry":
                        self.move_enemy_directed(enemy, enemy["death_vx"], enemy["death_vy"], dt)
                    enemy["death_vx"] *= 0.9 ** (dt * 60)
                    enemy["death_vy"] *= 0.9 ** (dt * 60)
                continue
            if enemy.get("kind") == "level5_boss":
                # The boss may move ONLY during its scripted rapid dash.
                continue
            if enemy.get("kind") == "sentry":
                # Its separate attack update checks the 850-unit detection radius.
                continue
            if enemy.get("sentry_chain_lock", 0.0) > 0.0:
                enemy["vx"] = 0.0; enemy["vy"] = 0.0; enemy["move_time"] = 0.0
                enemy["alerted"] = True
                continue
            if self.enemy_is_charging(enemy):
                # Windups must not inherit movement impulses from earlier hits
                # or other enemies, but their attack timers continue normally.
                enemy["vx"] = 0.0
                enemy["vy"] = 0.0
                enemy["move_time"] = 0.0
            if enemy.get("move_time", 0.0) > 0:
                self.move_enemy_directed(enemy,enemy["vx"],enemy["vy"],dt)
                enemy["move_time"] = max(0.0, enemy["move_time"]-dt)
            dist = math.hypot(enemy["x"]-self.player_x,enemy["y"]-self.player_y)
            visible = dist <= self.enemy_view_radius(enemy)
            enemy["direct_alert"] = visible
            if visible:
                enemy["alerted"] = True
                enemy["outside_time"] = 0
            elif enemy["alerted"]:
                enemy["outside_time"] += dt
                timeout = 10.0 if enemy.get("kind") == "ranged" else 5.0
                if enemy["outside_time"] >= timeout:
                    enemy["alerted"] = False
                    enemy["attack"] = None
                    enemy["projectiles"].clear()
        # One-hop alert propagation: only enemies directly seeing the player
        # can alert a nearby ally; relayed alerts cannot propagate further.
        direct_sources = [e for e in self.enemies if e.get("alive", True)
                          and e.get("direct_alert", False)]
        for ally in self.enemies:
            if not ally.get("alive", True) or ally.get("kind") in ("tutorial", "sentry", "level5_boss"):
                continue
            if any(src is not ally and src.get("kind") != "tutorial"
                   and math.hypot(ally["x"]-src["x"], ally["y"]-src["y"]) <= self.enemy_attack_values()["alert_range"]
                   for src in direct_sources):
                ally["alerted"] = True
                ally["outside_time"] = 0.0
        self.resolve_enemy_collisions()

    def attack_player_if_in_range(self, enemy, range_limit):
        if self.respawn_immunity > 0 or self.death_phase is not None:
            return
        if math.hypot(self.player_x-enemy["x"],self.player_y-enemy["y"]) <= range_limit:
            self.kill_player()

    def point_in_oriented_rect(self, px, py, cx, cy, angle, length, width, extra=0.0):
        dx, dy = px - cx, py - cy
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        local_x = dx * cos_a + dy * sin_a
        local_y = -dx * sin_a + dy * cos_a
        return (abs(local_x) <= length * 0.5 + extra and abs(local_y) <= width * 0.5 + extra)

    def enemy_is_invulnerable(self, enemy, bullet_color_key=None):
        kind = enemy.get("kind")
        if kind == "level5_boss":
            if not getattr(self, "level5_arena_entered", False) or not enemy.get("alerted", False):
                return True
            if any(other is not enemy and other.get("alive", False) for other in self.enemies):
                return True
            key = enemy.get("boss_color")
            return key not in ("red", "blue") or (bullet_color_key is not None and bullet_color_key != key)
        wrong_bullet = (self.current_level >= 3 and enemy.get("color_key") in ("red", "blue")
                        and bullet_color_key is not None and bullet_color_key != enemy.get("color_key"))
        if kind == "sentry":
            return bool(enemy.get("sentry_guarded", False))
        return (wrong_bullet
                or (kind == "swarm" and enemy.get("attack") == "ground")
                or self.level2_slasher_shielded(enemy)
                or enemy.get("sentry_chain_lock", 0.0) > 0.0)

    def spawn_sentry_enemy(self, x, y, stage_id):
        """Stationary, difficulty-scaled cannon on a 200x200 plinth."""
        self.sentry_impact_flashes = []
        max_hp = self.sentry_difficulty_stats()["health"]
        enemy = {
            "kind": "sentry", "base_hp": 16, "max_hp": max_hp, "hp": max_hp,
            "alerted": False, "direct_alert": False, "outside_time": 0.0,
            "attack": None, "attack_time": 0.0, "attack_cooldown": 0.0,
            "aim_x": x, "aim_y": y, "attack_dir": (1.0, 0.0),
            "projectiles": [], "attack_warning": False,
            "x": x, "y": y, "vx": 0.0, "vy": 0.0, "move_time": 0.0,
            "stage": stage_id, "alive": True,
            "death_time": 0.0, "death_duration": ENEMY_DEATH_DURATION,
            "death_vx": 0.0, "death_vy": 0.0,
            "radius_scale": 1.0, "color_key": None, "sentry_world_radius": 80.0,
            "sentry_guarded": False,
            "sentry_guard_links": {},
            "sentry_cannon_angle": -math.pi / 2,
            "sentry_cannon_item": None,
            "sentry_cooldowns": {"sweep": 1.0, "chain": 1.0},
            "sentry_next_attack": "sweep",
            "sentry_sweep_angle": 0.0,
            "sentry_sweep_from": 0.0,
            "sentry_attack_stats": None,
            "sentry_fired": 0,
            "sentry_beams": [],
            "sentry_chain_zones": [],
            # Active Chain casting ends on its third strike (6s); the three
            # damage zones/links linger independently for another five seconds.
            "sentry_lingering_chains": [],
            "sentry_chain_from": 0.0,
            "sentry_chain_to": 0.0,
        }
        self.enemies.append(enemy)
        if hasattr(self, "canvas"):
            outer = self.canvas.create_oval(-1000, -1000, -900, -900,
                fill="#a29b00", outline="", state="hidden")
            inner = self.canvas.create_oval(-1000, -1000, -900, -900,
                fill="#fff200", outline="", state="hidden")
            enemy["sentry_cannon_item"] = self.canvas.create_polygon(
                0, 0, 0, 0, 0, 0, fill="#464646", outline="#080808",
                width=max(1, int(2 * self.ui_scale)), state="hidden")
            self.enemy_shapes.append((outer, inner))
        return enemy

    def sentry_aim_angle(self, enemy, px, py):
        return math.atan2(py - enemy["y"], px - enemy["x"])

    def sentry_turn_cannon(self, enemy, start_angle, target_angle, progress):
        """Ease along the shortest angle toward the captured target."""
        blend = clamp(progress, 0.0, 1.0)
        blend = blend * blend * (3.0 - 2.0 * blend)
        delta = (target_angle - start_angle + math.pi) % math.tau - math.pi
        enemy["sentry_cannon_angle"] = start_angle + delta * blend

    def sentry_beam_distance(self, enemy, angle, limit=SENTRY_SWEEP_RANGE):
        """Stop a beam at the first map wall, never past its range limit.

        The sentry's central bullet-permeable plinth is intentionally ignored;
        actual map edges and solid surrounding buildings stop its lightning.
        """
        x0, y0 = enemy["x"], enemy["y"]
        ux, uy = math.cos(angle), math.sin(angle)
        step = 10.0
        distance = step
        buildings = self.building_rects if self.current_level == 4 else ()
        # Other solid barriers block lightning; the plinth containing the
        # muzzle does not (the same exception used for player bullets).
        blocking_rects = [rect for rect in self.level2_custom_blockers
                          if not (rect[0] <= x0 <= rect[2] and rect[1] <= y0 <= rect[3])]
        def blocked_at(px, py):
            return (not self.point_is_open_for_bullet(px, py)
                    or any(l <= px <= r and t <= py <= b for l,t,r,b in buildings)
                    or any(l <= px <= r and t <= py <= b for l,t,r,b in blocking_rects))
        while distance <= limit:
            px, py = x0 + ux * distance, y0 + uy * distance
            if blocked_at(px, py):
                # Binary-refine the collision point to avoid a visible gap.
                low, high = max(0.0, distance-step), distance
                for _ in range(5):
                    mid = (low+high)*0.5
                    qx, qy = x0+ux*mid, y0+uy*mid
                    if blocked_at(qx,qy): high=mid
                    else: low=mid
                return low
            distance += step
        return limit

    def sentry_sweep_highlight_points(self, enemy, angle):
        """Difficulty-scaled warning cone, clipped to the actual map walls."""
        stats = enemy.get("sentry_attack_stats") or self.sentry_difficulty_stats()
        half_angle = stats["sweep_angle"] * 0.5
        points = [(enemy["x"], enemy["y"])]
        for i in range(25):
            shot_angle = angle + math.radians(-half_angle + 2.0 * half_angle * i / 24.0)
            distance = self.sentry_beam_distance(enemy, shot_angle)
            points.append((enemy["x"]+math.cos(shot_angle)*distance,
                           enemy["y"]+math.sin(shot_angle)*distance))
        return points

    def spawn_sentry_fx_particle(self, x, y, vx, vy, size, duration,
                                 kind="area", color="#ffef43"):
        """Create one world-anchored sentry particle, independent of player FX.

        Squares are used for muzzle bursts; circular fragments for impacts,
        active damage zones and smoke. All graphics use light Canvas objects
        with colour/stipple fading, avoiding expensive alpha images.
        """
        if not hasattr(self, "sentry_fx_particles"):
            self.sentry_fx_particles = []
        px, py = self.world_to_screen(x, y)
        if kind == "muzzle":
            item = self.canvas.create_rectangle(px, py, px, py, fill=color, outline="")
        else:
            item = self.canvas.create_oval(px, py, px, py, fill=color, outline="",
                stipple="gray50" if kind in ("smoke", "guard") else "")
        self.sentry_fx_particles.append({
            "item": item, "kind": kind, "x": x, "y": y,
            "vx": vx, "vy": vy, "size": size, "elapsed": 0.0,
            "duration": duration, "start_color": color,
        })

    def sentry_emit_muzzle_particles(self, enemy, angle, count=10):
        """Emit yellow square sparks across the cannon's entire mouth edge.

        The muzzle spans half of SENTRY_CANNON_WIDTH on either side of the axis,
        1.16 turret radii away from its centre (matching its drawn geometry).
        Each spark starts at a different location on this line, then spreads
        outward in a direction within +/-15 degrees of the cannon's aim.
        """
        radius = enemy.get("sentry_world_radius", 80.0)
        forward_x, forward_y = math.cos(angle), math.sin(angle)
        side_x, side_y = -forward_y, forward_x
        mouth_x = enemy["x"] + forward_x * (radius * 1.16)
        mouth_y = enemy["y"] + forward_y * (radius * 1.16)
        mouth_half_width = SENTRY_CANNON_WIDTH * 0.5
        for _ in range(max(0, int(count))):
            offset = random.uniform(-mouth_half_width, mouth_half_width)
            x = mouth_x + side_x * offset
            y = mouth_y + side_y * offset
            # Thirty-degree total cone, centered on the cannon direction.
            muzzle_spread_deg = 30.0
            direction = angle + math.radians(random.uniform(
                -muzzle_spread_deg * 0.5, muzzle_spread_deg * 0.5))
            speed = random.uniform(155.0, 315.0)
            self.spawn_sentry_fx_particle(x, y,
                math.cos(direction) * speed, math.sin(direction) * speed,
                size=random.uniform(6.0, 12.0), duration=random.uniform(.46, .78),
                kind="muzzle", color=random.choice(("#fff900", "#fff23b", "#ffdc00")))

    def clear_sentry_guard_links(self):
        """Immediately discard all protection-line graphics on death/reset.

        Clear each Sentry's own line lookup as well as the global item set.
        Otherwise a respawned or reused Sentry can retain stale Canvas IDs
        and its protection link may remain drawn throughout the death fade.
        """
        for enemy in self.enemies:
            links = enemy.get("sentry_guard_links")
            if links is not None:
                for line in links.values():
                    self.canvas.delete(line)
                links.clear()
        for line in getattr(self, "sentry_guard_line_items", set()):
            self.canvas.delete(line)
        self.sentry_guard_line_items = set()

    def update_sentry_guard_links(self, sentry):
        """Orange, half-visible lines from protecting allies to this Sentry.

        Each pair owns a single Canvas line which is repositioned as allies
        move; it is removed immediately when protection ends. The shared
        item set ensures the links are also deleted when Level 4 is rebuilt.
        """
        links = sentry.setdefault("sentry_guard_links", {})
        if not hasattr(self, "sentry_guard_line_items"):
            self.sentry_guard_line_items = set()
        active = set()
        if sentry.get("alive", True) and self.death_phase is None:
            for ally in self.enemies:
                if ally is sentry or not ally.get("alive", True):
                    continue
                if math.hypot(ally["x"] - sentry["x"], ally["y"] - sentry["y"]) > SENTRY_GUARD_RADIUS:
                    continue
                key = id(ally)
                active.add(key)
                line = links.get(key)
                if line is None:
                    line = self.canvas.create_line(0, 0, 0, 0,
                        fill="#ff9400", width=max(2, int(round(3*self.world_to_pixel))),
                        stipple="gray50", state="normal")
                    links[key] = line
                    self.sentry_guard_line_items.add(line)
                ax, ay = self.world_to_screen(ally["x"], ally["y"])
                sx, sy = self.world_to_screen(sentry["x"], sentry["y"])
                self.canvas.coords(line, ax, ay, sx, sy)
                self.canvas.itemconfigure(line,
                    width=max(2, int(round(3*self.world_to_pixel))), state="normal")
        for key in list(links):
            if key not in active:
                item = links.pop(key)
                self.canvas.delete(item)
                self.sentry_guard_line_items.discard(item)

    def sentry_emit_damage_area_particles(self, x, y, count=6):
        """Swarm-corpse-style continuous embers across active damage areas."""
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(35.0, 105.0)
            self.spawn_sentry_fx_particle(x, y,
                math.cos(angle) * speed, math.sin(angle) * speed - 12.0,
                size=random.uniform(3.0, 6.5), duration=random.uniform(.28, .54),
                kind="area", color=random.choice(("#fff173", "#ffdb36", "#dcb747")))

    def update_sentry_fx_particles(self, dt):
        """Animate yellow-to-black debris, active-area embers and drifting smoke."""
        for particle in list(getattr(self, "sentry_fx_particles", [])):
            particle["elapsed"] += dt
            elapsed = particle["elapsed"]
            duration = particle["duration"]
            if elapsed >= duration:
                self.canvas.delete(particle["item"])
                self.sentry_fx_particles.remove(particle)
                continue
            kind = particle["kind"]
            progress = clamp(elapsed / duration, 0.0, 1.0)
            particle["x"] += particle["vx"] * dt
            particle["y"] += particle["vy"] * dt
            px, py = self.world_to_screen(particle["x"], particle["y"])
            if kind == "guard":
                # The particle traverses the full ally -> Sentry line, becoming
                # smaller, darker and more transparent as it approaches.
                start_x, start_y = particle["source"]
                finish_x, finish_y = particle["destination"]
                particle["x"] = start_x + (finish_x - start_x) * progress
                particle["y"] = start_y + (finish_y - start_y) * progress
                px, py = self.world_to_screen(particle["x"], particle["y"])
                size = max(.4, particle["size"] * (1.0 - progress)) * self.world_to_pixel
                color = blend_color(particle["start_color"], "#050505", progress)
                stipple = "gray50" if progress < .48 else "gray25" if progress < .8 else "gray12"
            elif kind == "smoke":
                # First three seconds: a half-visible puff drifts upward.
                # After that: gradually vanish over the final 1.2 seconds.
                fade = clamp((elapsed - 3.0) / max(.001, duration - 3.0), 0.0, 1.0)
                scale = 1.0 + .35 * min(1.0, elapsed / 3.0)
                size = particle["size"] * self.world_to_pixel * scale
                color = blend_color(particle["start_color"], MAP_FLOOR_COLOR, fade)
                stipple = ("gray50" if fade < .35 else
                           "gray25" if fade < .7 else "gray12")
            else:
                size = max(.35, particle["size"] * (1.0 - progress) ** 1.2) * self.world_to_pixel
                if kind in ("muzzle", "impact"):
                    darkening = clamp(progress / .74, 0.0, 1.0)
                    color = blend_color(particle["start_color"], "#040404", darkening)
                    if progress > .74:
                        color = blend_color(color, MAP_FLOOR_COLOR, (progress-.74)/.26)
                else:
                    color = blend_color(particle["start_color"], MAP_FLOOR_COLOR, progress)
                stipple = ("" if progress < .44 else
                           "gray75" if progress < .65 else
                           "gray50" if progress < .83 else "gray25")
            self.canvas.coords(particle["item"], px-size, py-size, px+size, py+size)
            self.canvas.itemconfigure(particle["item"], fill=color, stipple=stipple)

    def start_sentry_smoke(self, enemy):
        """Several 50%-visible circles drift up for 3s, then fade away."""
        for _ in range(11):
            x = enemy["x"] + random.uniform(-15.0, 15.0)
            y = enemy["y"] + random.uniform(-15.0, 15.0)
            self.spawn_sentry_fx_particle(x, y,
                vx=random.uniform(-4.0, 4.0), vy=-random.uniform(13.0, 28.0),
                size=random.uniform(11.0, 23.0), duration=4.2,
                kind="smoke", color=random.choice(("#303030", "#494949", "#565656")))

    def start_sentry_death_effect(self, enemy):
        """One growing gray ring + ten independently animated yellow debris.

        Tk Canvas has no per-shape alpha. Fading combines reduced stipple
        coverage with color blending, without loading images every frame.
        Every piece is world-anchored so a moving camera cannot drag it.
        """
        if not hasattr(self, "sentry_death_effects"):
            self.sentry_death_effects = []
        x, y = enemy["x"], enemy["y"]
        sx, sy = self.world_to_screen(x, y)
        ring = self.canvas.create_oval(sx, sy, sx, sy,
            fill="", outline="#bcbcbc", width=7)
        debris = []
        for i in range(10):
            angle = (math.tau * i / 10.0) + random.uniform(-0.18, 0.18)
            item = self.canvas.create_polygon(sx, sy, sx, sy, sx, sy, sx, sy,
                fill="#fff100", outline="")
            debris.append({
                "item": item, "angle": angle,
                "speed": random.uniform(185.0, 365.0),
                "size": random.uniform(15.0, 29.0),
                "spin": random.uniform(-6.0, 6.0),
                "rotation": random.uniform(0.0, math.tau),
                "duration": random.uniform(0.84, 1.16),
            })
        self.sentry_death_effects.append({
            "x": x, "y": y, "time": 0.0,
            "duration": 1.12, "ring": ring, "debris": debris,
        })
        self.start_sentry_smoke(enemy)

    def start_sentry_chain_landing_effect(self, x, y):
        """Small yellow shockwave + six shrinking fragments at a Chain strike.

        Uses the same world-anchored ring/debris animation as Sentry death,
        but scaled down with a shorter lifetime and a yellow shockwave.
        """
        if not hasattr(self, "sentry_death_effects"):
            self.sentry_death_effects = []
        sx, sy = self.world_to_screen(x, y)
        ring = self.canvas.create_oval(sx, sy, sx, sy,
            fill="", outline="#fff200", width=max(2, int(5*self.world_to_pixel)))
        fragments = []
        for i in range(6):
            angle = math.tau*i/6.0 + random.uniform(-0.24, 0.24)
            item = self.canvas.create_polygon(sx, sy, sx, sy, sx, sy, sx, sy,
                fill="#fff200", outline="")
            fragments.append({
                "item": item, "angle": angle,
                "speed": random.uniform(100.0, 200.0),
                "size": random.uniform(6.0, 13.0),
                "spin": random.uniform(-5.0, 5.0),
                "rotation": random.uniform(0.0, math.tau),
                "duration": random.uniform(0.38, 0.58),
            })
        self.sentry_death_effects.append({
            "kind": "chain_landing", "x": x, "y": y, "time": 0.0,
            "duration": 0.60, "ring": ring, "debris": fragments,
        })

    def start_ranger_impact_explosion(self, x, y, radius):
        """Opaque turret-style ring and ten expanding, darkening fragments.

        Unlike a Sentry death there is no smoke. Its ring grows to the same
        physical radius as the Ranger's damaging circular impact.
        """
        if not hasattr(self, "sentry_death_effects"):
            self.sentry_death_effects = []
        sx, sy = self.world_to_screen(x, y)
        ring = self.canvas.create_oval(sx, sy, sx, sy,
            fill="", outline=LEVEL1_RANGER_ATTACK, width=6)
        fragments = []
        for i in range(10):
            angle = math.tau*i/10.0 + random.uniform(-0.22, 0.22)
            item = self.canvas.create_polygon(sx, sy, sx, sy, sx, sy, sx, sy,
                fill=LEVEL1_RANGER_ATTACK, outline="")
            fragments.append({
                "item": item, "angle": angle,
                "speed": random.uniform(0.7, 1.6) * radius * (0.86 / 0.50),
                "size": random.uniform(0.09, 0.19) * radius,
                "spin": random.uniform(-6.0, 6.0),
                "rotation": random.uniform(0.0, math.tau),
                "duration": random.uniform(0.30, 0.50),
            })
        self.sentry_death_effects.append({
            "kind": "ranger_impact", "x": x, "y": y,
            "time": 0.0, "duration": 0.50,
            "radius": radius, "ring": ring, "debris": fragments,
        })

    def update_sentry_death_effects(self, dt):
        """Grow, fade, darken and retire the stationary sentry's death FX."""
        for fx in list(getattr(self, "sentry_death_effects", [])):
            fx["time"] += dt
            elapsed = fx["time"]
            life = fx["duration"]
            progress = clamp(elapsed / life, 0.0, 1.0)
            sx, sy = self.world_to_screen(fx["x"], fx["y"])
            mini = fx.get("kind") == "chain_landing"
            ranger = fx.get("kind") == "ranger_impact"
            radius = (((0.30 + 0.70 * progress) * fx["radius"]) if ranger else
                      (10.0 + 78.0 * progress) if mini else
                      (34.0 + 185.0 * progress)) * self.world_to_pixel
            self.canvas.coords(fx["ring"], sx-radius, sy-radius,
                               sx+radius, sy+radius)
            ring_stipple = ("" if ranger or progress < 0.28 else
                            "gray75" if progress < 0.52 else
                            "gray50" if progress < 0.75 else "gray25")
            ring_width = ((6.0 - 3.0*progress) if ranger else
                          (5.5 - 3.5*progress) if mini else
                          (11.0 - 8.0*progress))
            self.canvas.itemconfigure(fx["ring"],
                width=max(1, int(round(ring_width * self.world_to_pixel))),
                outline=blend_color(LEVEL1_RANGER_ATTACK if ranger else
                                    "#fff200" if mini else "#c8c8c8",
                                    MAP_FLOOR_COLOR, progress),
                outlinestipple=ring_stipple)
            for debris in fx["debris"]:
                t = clamp(elapsed / debris["duration"], 0.0, 1.0)
                if t >= 1.0:
                    self.canvas.itemconfigure(debris["item"], state="hidden")
                    continue
                # The pieces move outward and slow toward the end.
                distance = debris["speed"] * elapsed * (1.0 - 0.25*t)
                a = debris["angle"]
                cx = fx["x"] + math.cos(a)*distance
                cy = fx["y"] + math.sin(a)*distance
                px, py = self.world_to_screen(cx, cy)
                half = max(.5, debris["size"] * (1.0-t)**1.35) * self.world_to_pixel * .5
                rotation = debris["rotation"] + debris["spin"]*elapsed
                cos_a, sin_a = math.cos(rotation), math.sin(rotation)
                corners = []
                for dx,dy in ((-half,-half),(half,-half),(half,half),(-half,half)):
                    corners.extend((px+dx*cos_a-dy*sin_a, py+dx*sin_a+dy*cos_a))
                self.canvas.coords(debris["item"], *corners)
                # Fully bright -> black, then dissolve against the floor.
                darkening = clamp(t / 0.7, 0.0, 1.0)
                color = blend_color(LEVEL1_RANGER_ATTACK if ranger else "#fff200",
                                    "#030303", darkening)
                if t > 0.72:
                    color = blend_color(color, MAP_FLOOR_COLOR, (t-.72)/.28)
                stipple = ("" if ranger or t < .42 else
                           "gray75" if t < .65 else
                           "gray50" if t < .83 else "gray25")
                self.canvas.itemconfigure(debris["item"], state="normal",
                                          fill=color, stipple=stipple)
            if elapsed >= max(life, max(d["duration"] for d in fx["debris"])):
                self.canvas.delete(fx["ring"])
                for debris in fx["debris"]:
                    self.canvas.delete(debris["item"])
                self.sentry_death_effects.remove(fx)

    def sentry_make_impact(self, x, y, count=12, radius=35.0,
                           incoming_angle=None):
        """Slightly larger player-wall-style fragments, starting bright yellow.

        A wall hit sprays backwards over the same +/-50-degree spread as the
        player's bullet impacts. Chain impacts scatter in all directions.
        """
        count = max(1, count)
        spread = math.radians(WALL_PARTICLE_SPREAD_DEG)
        for _ in range(count):
            direction = (random.uniform(0.0, math.tau)
                         if incoming_angle is None else
                         incoming_angle + math.pi + random.uniform(-spread, spread))
            speed = random.uniform(WALL_PARTICLE_SPEED_MIN,
                                   WALL_PARTICLE_SPEED_MAX) * 60.0 * self.ui_scale / max(.001, self.world_to_pixel)
            self.spawn_sentry_fx_particle(x, y,
                math.cos(direction) * speed, math.sin(direction) * speed,
                size=random.uniform(4.0, 7.0), duration=WALL_PARTICLE_DURATION,
                kind="impact", color=random.choice(("#fff200", "#ffe44f", "#ffcd00")))

    def sentry_segment_hits_player(self, x0, y0, x1, y1, width):
        """Collision of a thick finite segment and the player disc."""
        dx,dy=x1-x0,y1-y0
        length_squared=dx*dx+dy*dy
        if length_squared < 0.001:
            return math.hypot(self.player_x-x0,self.player_y-y0) <= width/2+self.player_world_radius
        t=clamp(((self.player_x-x0)*dx+(self.player_y-y0)*dy)/length_squared,0.0,1.0)
        nearest_x=x0+t*dx
        nearest_y=y0+t*dy
        return math.hypot(self.player_x-nearest_x,self.player_y-nearest_y) <= width/2+self.player_world_radius

    def sentry_begin_attack(self, enemy, attack):
        # Other Sentries must finish both their cast and remaining Sweep beams
        # before this Sentry can begin an attack. The same Sentry may still
        # chain its Sweep/Chain attacks immediately, as before.
        if any(other is not enemy and other.get("kind") == "sentry"
               and other.get("alive", True)
               and (other.get("attack") in ("sweep", "chain")
                    or other.get("sentry_beams"))
               for other in self.enemies):
            return False
        self.level4_last_sentry_attacker = enemy
        # Freeze this cast's stats: an in-progress warning/shooting sequence
        # remains internally consistent if difficulty changes mid-attack.
        enemy["sentry_attack_stats"] = self.sentry_difficulty_stats()
        enemy["attack"] = attack
        enemy["attack_time"] = 0.0
        enemy["sentry_cannon_start"] = enemy["sentry_cannon_angle"]
        enemy["sentry_fired"] = 0
        enemy["sentry_beams"].clear()
        enemy["sentry_chain_zones"].clear()
        if attack == "sweep":
            enemy["sentry_sweep_angle"] = self.sentry_aim_angle(enemy,self.player_x,self.player_y)
            enemy["sentry_sweep_warning"] = self.sentry_sweep_highlight_points(enemy,enemy["sentry_sweep_angle"])
        else:
            # First warning at 0s; each later warning begins 2s apart.
            warning = enemy["sentry_attack_stats"]["chain_warning"]
            enemy["sentry_chain_zones"].append({
                "x":self.player_x,"y":self.player_y,"warning_at":0.0,
                "active_at":warning,"fired":False})
            enemy["sentry_chain_from"] = enemy["sentry_cannon_angle"]
            enemy["sentry_chain_to"] = self.sentry_aim_angle(enemy,self.player_x,self.player_y)
        return True

    def sentry_fire_sweep_beam(self, enemy, index):
        """Fire a solid 20-unit beam at 0.1s intervals within the scaled arc."""
        stats = enemy.get("sentry_attack_stats") or self.sentry_difficulty_stats()
        variance = stats["sweep_variance"]
        angle = enemy["sentry_sweep_angle"] + math.radians(random.uniform(-variance, variance))
        x0, y0 = enemy["x"], enemy["y"]
        length = self.sentry_beam_distance(enemy, angle, SENTRY_SWEEP_RANGE)
        x1 = x0 + math.cos(angle) * length
        y1 = y0 + math.sin(angle) * length
        # Keep the cannon at its completed 3-second aiming pose; only
        # the individual beam rays deviate randomly within the warning cone.
        enemy["sentry_beams"].append({
            "x0":x0, "y0":y0, "x1":x1, "y1":y1,
            "width":20.0, "life":0.5, "type":"sweep", "hit_player":False,
        })
        self.sentry_emit_muzzle_particles(enemy, enemy["sentry_cannon_angle"], count=3)
        # Each active beam emits its own swarm-style damage-area particles
        # over its 0.5-second lifetime in update_sentry_attacks().
        if length < SENTRY_SWEEP_RANGE - 0.6:
            self.sentry_make_impact(x1, y1, count=10, incoming_angle=angle)

    def sentry_activate_chain_zone(self, enemy, zone):
        """Activate the impact without drawing a line from turret to circle.

        Links are drawn only between consecutive impact/highlight locations.
        """
        zone["fired"] = True
        angle = self.sentry_aim_angle(enemy, zone["x"], zone["y"])
        enemy["sentry_cannon_angle"] = angle
        self.sentry_emit_muzzle_particles(enemy, angle)
        self.start_sentry_chain_landing_effect(zone["x"], zone["y"])

    def sentry_finish_attack(self, enemy, finished_attack, focused):
        """Alternate attacks immediately, independently of their own cooldowns.

        A completed attack receives its normal ten-second cooldown, but the
        *other* attack can begin in the same update if the player is still
        inside the Sentry's 600-unit trigger radius. Otherwise, the next
        attack remains queued until the player re-enters its trigger range.
        """
        enemy["sentry_cooldowns"][finished_attack] = 10.0
        enemy["attack"] = None
        enemy["attack_time"] = 0.0
        next_attack = "chain" if finished_attack == "sweep" else "sweep"
        enemy["sentry_next_attack"] = next_attack
        # Yield the attack slot when another Sentry is in range and ready.
        # Without a contender, preserve this Sentry's immediate attack swap.
        other_ready = any(
            other is not enemy and other.get("kind") == "sentry"
            and other.get("alive", True)
            and math.hypot(self.player_x-other["x"],
                           self.player_y-other["y"]) <= self.enemy_view_radius(other)
            and (other.get("attack") in ("sweep", "chain")
                 or any(value <= self.frame_dt for value in
                        other.get("sentry_cooldowns", {}).values()))
            for other in self.enemies)
        if focused and enemy.get("alive", False) and not other_ready:
            if self.sentry_begin_attack(enemy, next_attack):
                enemy["sentry_next_attack"] = finished_attack

    def update_sentry_chain_hazards(self, zones, dt):
        """Update active Chain circles and links independently of cannon state.

        An earlier Chain continues to deal damage for five seconds after its
        third strike while the sentry is free to aim and fire the next Sweep.
        """
        for index, zone in enumerate(zones):
            if not zone.get("fired", False):
                continue
            if (self.death_phase is None and
                    math.hypot(self.player_x-zone["x"],
                               self.player_y-zone["y"]) <= 40.0 + self.player_world_radius):
                self.kill_player()
            zone["area_particle_timer"] = zone.get("area_particle_timer", 0.0) + dt
            while zone["area_particle_timer"] >= .17:
                zone["area_particle_timer"] -= .17
                for _ in range(3):
                    angle = random.random() * math.tau
                    rr = 40.0 * math.sqrt(random.random())
                    self.sentry_emit_damage_area_particles(
                        zone["x"] + math.cos(angle) * rr,
                        zone["y"] + math.sin(angle) * rr, count=1)
            if index == 0 or not zones[index - 1].get("fired", False):
                continue
            prev = zones[index - 1]
            if self.death_phase is None and self.sentry_segment_hits_player(
                    prev["x"], prev["y"], zone["x"], zone["y"], 50.0):
                self.kill_player()
            zone["link_particle_timer"] = zone.get("link_particle_timer", 0.0) + dt
            while zone["link_particle_timer"] >= .17:
                zone["link_particle_timer"] -= .17
                ux, uy = zone["x"]-prev["x"], zone["y"]-prev["y"]
                dist = math.hypot(ux, uy) or 1.0
                for _ in range(3):
                    fraction = random.random()
                    lateral = random.uniform(-25.0, 25.0)
                    px = prev["x"] + ux*fraction - uy/dist*lateral
                    py = prev["y"] + uy*fraction + ux/dist*lateral
                    self.sentry_emit_damage_area_particles(px, py, count=1)

    def update_sentry_lingering_chains(self, enemy, dt):
        """Age persistent hazards; they do not occupy an attack/cooldown slot."""
        for chain in list(enemy.get("sentry_lingering_chains", [])):
            chain["remaining"] -= dt
            if chain["remaining"] <= 0.0:
                enemy["sentry_lingering_chains"].remove(chain)
            else:
                self.update_sentry_chain_hazards(chain["zones"], dt)

    def update_sentry_attacks(self, dt):
        if self.respawn_enemy_ignore_remaining > 0.0:
            return
        if self.current_level != 4 or self.death_phase is not None or self.level_exit_phase is not None:
            return
        sentries = [enemy for enemy in self.enemies
                   if enemy.get("kind") == "sentry" and enemy.get("alive", True)]
        busy = any(enemy.get("attack") in ("sweep", "chain")
                   or enemy.get("sentry_beams") for enemy in sentries)
        # Pick at most one new cannon per frame. Prefer a different Sentry
        # after the last attack when two or more are in range and ready.
        selected = None
        if not busy:
            ready = [enemy for enemy in sentries
                     if math.hypot(self.player_x-enemy["x"],
                                   self.player_y-enemy["y"]) <= self.enemy_view_radius(enemy)
                     and any(value <= dt for value in enemy["sentry_cooldowns"].values())]
            if ready:
                last = getattr(self, "level4_last_sentry_attacker", None)
                selected = next((enemy for enemy in ready if enemy is not last), ready[0])
        for enemy in sentries:
            if enemy.get("kind") != "sentry" or not enemy.get("alive",True):
                continue
            # Detection is player-to-sentry distance within 850, with no ally alerts.
            distance_to_player=math.hypot(self.player_x-enemy["x"],self.player_y-enemy["y"])
            focused=distance_to_player<=self.enemy_view_radius(enemy)
            enemy["alerted"]=focused
            enemy["direct_alert"]=focused
            enemy["sentry_guarded"] = any(
                other is not enemy and other.get("alive",True)
                and math.hypot(other["x"]-enemy["x"],other["y"]-enemy["y"])<=SENTRY_GUARD_RADIUS
                for other in self.enemies)
            self.update_sentry_guard_links(enemy)
            cooldowns=enemy["sentry_cooldowns"]
            for name in ("sweep","chain"):
                cooldowns[name]=max(0.0,cooldowns[name]-dt)
            self.update_sentry_lingering_chains(enemy, dt)
            for beam in list(enemy["sentry_beams"]):
                beam["life"]-=dt
                if beam["life"]<=0:
                    enemy["sentry_beams"].remove(beam)
                    continue
                beam["particle_timer"] = beam.get("particle_timer", 0.0) + dt
                while beam["particle_timer"] >= .17:
                    beam["particle_timer"] -= .17
                    for _ in range(3):
                        fraction = random.random()
                        px = beam["x0"] + (beam["x1"]-beam["x0"])*fraction
                        py = beam["y0"] + (beam["y1"]-beam["y0"])*fraction
                        self.sentry_emit_damage_area_particles(px, py, count=1)
                # Persistent beam collider during its whole 0.5-second life.
                if self.death_phase is None and self.sentry_segment_hits_player(
                        beam["x0"],beam["y0"],beam["x1"],beam["y1"],beam.get("width",20.0)):
                    if not beam.get("hit_player",False):
                        beam["hit_player"] = True
                        # A visible impact explosion occurs even while invincible.
                        hit_angle = math.atan2(beam["y1"]-beam["y0"], beam["x1"]-beam["x0"])
                        self.sentry_make_impact(self.player_x,self.player_y,count=11,
                            incoming_angle=hit_angle)
                    self.kill_player()

            attack=enemy.get("attack")
            if attack is None:
                if not focused or enemy is not selected:
                    continue
                preferred=enemy["sentry_next_attack"]
                other="chain" if preferred=="sweep" else "sweep"
                choice=preferred if cooldowns[preferred]<=0 else (other if cooldowns[other]<=0 else None)
                if choice is not None and self.sentry_begin_attack(enemy, choice):
                    enemy["sentry_next_attack"] = "chain" if choice=="sweep" else "sweep"
                continue

            previous_t=enemy["attack_time"]
            t=enemy["attack_time"]=previous_t+dt
            stats = enemy.get("sentry_attack_stats") or self.sentry_difficulty_stats()
            if attack == "sweep":
                warning = stats["sweep_warning"]
                duration = stats["sweep_duration"]
                beam_count = stats["sweep_beams"]
                if t < warning:
                    self.sentry_turn_cannon(enemy, enemy["sentry_cannon_start"],
                        enemy["sentry_sweep_angle"], t / warning)
                else:
                    # Ensure the final warning orientation is reached even if
                    # this frame steps across the exact warning boundary.
                    enemy["sentry_cannon_angle"] = enemy["sentry_sweep_angle"]
                while (enemy["sentry_fired"] < beam_count and
                        t >= warning + enemy["sentry_fired"] * .1):
                    self.sentry_fire_sweep_beam(enemy, enemy["sentry_fired"])
                    enemy["sentry_fired"] += 1
                if t >= warning + duration:
                    self.sentry_finish_attack(enemy, "sweep", focused)
            elif attack == "chain":
                zones = enemy["sentry_chain_zones"]
                count = stats["chain_count"]
                warning = stats["chain_warning"]
                # Each new circle appears exactly two seconds after the last.
                while len(zones) < count and t >= len(zones) * 2.0:
                    idx = len(zones)
                    zones.append({"x": self.player_x, "y": self.player_y,
                        "warning_at": idx * 2.0,
                        "active_at": idx * 2.0 + warning, "fired": False})
                    enemy["sentry_chain_from"] = enemy["sentry_cannon_angle"]
                    enemy["sentry_chain_to"] = self.sentry_aim_angle(
                        enemy, self.player_x, self.player_y)
                selected_index = min(count - 1, int(max(0.0, t - 1e-6) // 2.0))
                selected = zones[min(selected_index, len(zones) - 1)]
                self.sentry_turn_cannon(enemy, enemy["sentry_chain_from"],
                    enemy["sentry_chain_to"], (t - selected["warning_at"]) / warning)
                for zone in zones:
                    if t >= zone["active_at"] and not zone.get("fired", False):
                        self.sentry_activate_chain_zone(enemy, zone)
                final_activation = (count - 1) * 2.0 + warning
                if (t >= final_activation and len(zones) == count and
                        all(zone.get("fired", False) for zone in zones)):
                    # The final strike frees the cannon immediately; existing
                    # circles and links persist separately for another 5s.
                    enemy["sentry_lingering_chains"].append({
                        "zones": [dict(zone) for zone in zones], "remaining": 5.0,
                    })
                    self.sentry_finish_attack(enemy, "chain", focused)
                else:
                    self.update_sentry_chain_hazards(zones, dt)

    def level3_enemy_position_allowed(self, enemy, x, y, radius):
        """Keep a Level 3 road enemy entirely inside its original section.

        Consecutive road floors touch, so the usual terrain collision alone
        cannot stop pursuit, knockback, dashes, or corpse motion crossing the
        invisible boundary. This is intentionally enemy-only; player movement
        and levels 1, 2 and 4 retain their existing walkability rules.
        """
        if self.current_level == 3 and getattr(self,"level3_road_active",False):
            stage=enemy.get("stage")
            if isinstance(stage,int):
                index=stage-300
                if (0 <= index < len(self.level3_road_sections) and
                        (self.endless_mode or index < LEVEL3_ROAD_COMBAT_SECTIONS)):
                    l,t,r,b=self.level3_road_sections[index]["rect"]
                    if not (l+radius<=x<=r-radius and t+radius<=y<=b-radius):
                        return False
        return self.point_is_walkable(x,y,radius)

    def move_enemy_directed(self, enemy, vx, vy, dt, stop_at_wall=False):
        nx = enemy["x"] + vx * dt
        ny = enemy["y"] + vy * dt
        radius=self.enemy_world_radius*enemy.get("radius_scale",1.0)
        if self.level3_enemy_position_allowed(enemy,nx,ny,radius):
            enemy["x"], enemy["y"] = nx, ny
            return True

        # The charged close-quarters dash must stop on its first wall hit.
        # All other movement slides along a wall, retaining any free axis.
        if stop_at_wall:
            return False

        moved = False
        if vx and self.level3_enemy_position_allowed(enemy,nx,enemy["y"],radius):
            enemy["x"] = nx
            moved = True
        if vy and self.level3_enemy_position_allowed(enemy,enemy["x"],ny,radius):
            enemy["y"] = ny
            moved = True
        return moved

    def enemy_dash_clearance(self, enemy):
        dx,dy=enemy.get("attack_dir",(1,0))
        travel=0.0
        while travel + 8.0 <= DASH_ATTACK_MAX_RANGE:
            next_distance=travel+8.0
            if not self.level3_enemy_position_allowed(enemy,enemy["x"]+dx*next_distance,
                                                       enemy["y"]+dy*next_distance,
                                                       self.enemy_world_radius*enemy.get("radius_scale",1.0)):
                break
            travel=next_distance
        return travel

    def start_enemy_attack(self, enemy, attack):
        # A charging Brawler must not carry any previous bullet/collision
        # impulse into the dash. Only its own directed charge moves it.
        if (attack in CHARGING_ATTACKS.get(enemy.get("kind"), ())
                or (enemy.get("kind") == "close" and attack == "shortdash")):
            enemy["vx"] = 0.0
            enemy["vy"] = 0.0
            enemy["move_time"] = 0.0
        enemy["attack"] = attack
        enemy["attack_hit_timer"] = 0.0
        enemy["attack_time"] = 0.0
        dx, dy = self.player_x-enemy["x"], self.player_y-enemy["y"]
        angle = math.atan2(dy,dx)
        if attack == "shortdash":
            angle += math.radians(random.uniform(-20,20))
        elif attack == "dash_windup":
            angle += math.radians(random.uniform(-10,10))
        enemy["attack_dir"] = math.cos(angle), math.sin(angle)
        aim_distance = math.hypot(dx, dy)
        if enemy.get("kind") == "ranged" and aim_distance > RANGED_ATTACK_MAX_RANGE:
            scale = RANGED_ATTACK_MAX_RANGE / aim_distance
            enemy["aim_x"], enemy["aim_y"] = enemy["x"] + dx * scale, enemy["y"] + dy * scale
        else:
            enemy["aim_x"], enemy["aim_y"] = self.player_x, self.player_y
        enemy["dash_travel"] = 0.0
        enemy["dash_range"] = min(DASH_ATTACK_MAX_RANGE, self.enemy_dash_clearance(enemy)) if attack == "dash_windup" else 0.0
        enemy["warning_x"], enemy["warning_y"] = enemy["x"], enemy["y"]
        enemy["warning_dir"] = enemy["attack_dir"]
        enemy["attack_values"] = self.enemy_attack_values(enemy)

    def create_ranged_blast(self, x, y, enemy=None):
        radius = ((enemy or {}).get("attack_values") or self.enemy_attack_values())["impact_radius"]
        is_ranger = ((self.current_level in BRAWLER_RANGER_LEVELS or
                      (enemy or {}).get("boss_spawn_group") is not None)
                     and (enemy or {}).get("kind") == "ranged")
        self.enemy_blasts.append({
            "x": x, "y": y, "time": 0.20, "duration": 0.20,
            "radius": radius,
            "color": LEVEL1_RANGER_ATTACK if is_ranger else "#ff8500",
            "opaque": is_ranger,
        })
        if is_ranger:
            # The Sentry/turret's expanding shockwave and outward debris,
            # recolored for the Ranger. Deliberately spawn NO smoke.
            self.start_ranger_impact_explosion(x, y, radius)
            return
        for _ in range(18):
            a = random.uniform(0, math.tau)
            speed = random.uniform(90, 390)
            self.enemy_blast_particles.append({"x": x, "y": y,
                "vx": math.cos(a)*speed, "vy": math.sin(a)*speed,
                "time": random.uniform(0.20, 0.50)})

    def register_enemy_attack_hit(self, enemy, kind):
        enemy["attack_hit_timer"] = 0.25
        enemy["attack_hit_kind"] = kind
        enemy["hit_x"] = enemy.get("warning_x", enemy["x"])
        enemy["hit_y"] = enemy.get("warning_y", enemy["y"])
        enemy["hit_dir"] = enemy.get("warning_dir", enemy.get("attack_dir", (1, 0)))
        enemy["hit_aim_x"] = enemy.get("aim_x", enemy["x"])
        enemy["hit_aim_y"] = enemy.get("aim_y", enemy["y"])
        enemy["hit_dash_range"] = enemy.get("dash_range", 0.0)

    def begin_ranged_random_dash(self, enemy):
        # Single sideways/random dodge after a completed action. Never chains.
        a = random.uniform(0.0, math.tau)
        enemy["random_dash_dir"] = (math.cos(a), math.sin(a))
        enemy["random_dash_timer"] = 0.16
        enemy["attack"] = "random_dash"
        enemy["attack_time"] = 0.0

    def tutorial_enemy_can_approach(self, enemy):
        """Tutorial enemies wait at close range and while player is at 1 HP.

        This is checked both before a new short dash and during an existing
        dash, so the enemy cannot finish charging after the condition changes.
        Knockback and movement away from the player are unaffected.
        """
        if self.player_health <= 1:
            return False
        distance = math.hypot(enemy["x"] - self.player_x,
                              enemy["y"] - self.player_y)
        return distance > TUTORIAL_APPROACH_STOP_DISTANCE

    def update_enemy_attacks(self):
        if self.respawn_enemy_ignore_remaining > 0.0:
            return
        dt = self.frame_dt
        eligible = {"close": set(), "ranged": set()}
        for kind, limit in (("close", 3), ("ranged", 2)):
            candidates = [e for e in self.enemies if e.get("alive", True) and
                          e.get("alerted", False) and e.get("kind") == kind]
            if self.current_level==3 and self.level3_road_active:
                allowed=(self.level3_road_attack_close if kind=="close"
                         else self.level3_road_attack_ranged)
                candidates=[e for e in candidates if id(e) in allowed]
            candidates.sort(key=lambda e: (e["x"] - self.player_x)**2 + (e["y"] - self.player_y)**2)
            # Outside Level 3, preserve the existing Level 1/2 limits.
            if kind == "ranged" and self.current_level == 3 and self.level3_road_active:
                eligible[kind] = {id(e) for e in candidates}
            else:
                eligible[kind] = {id(e) for e in candidates[:limit]}
        for enemy in self.enemies:
            if not enemy.get("alive", True):
                continue
            enemy["attack_hit_timer"] = max(0.0, enemy.get("attack_hit_timer", 0.0) - dt)
            # Focus controls whether NEW actions start, not whether an existing
            # telegraph or active attack continues during the death transition.
            kind = enemy.get("kind", "close")
            if kind in ("swarm","slasher","fencer", "sentry", "level5_boss"):
                continue
            enemy["attack_cooldown"] -= dt
            if kind == "ranged" and self.level3_ranged_attacks_suspended():
                enemy["attack"] = None
                enemy["attack_time"] = 0.0
                enemy["attack_hit_timer"] = 0.0
                enemy["projectiles"].clear()
                # No ranged telegraphs, launches or impacts while scrolling.
                continue

            # Level 1-style ranged enemies cannot attack beyond 1,250 world
            # units (including when reused in Level 3). If alerted, they
            # walk toward the player instead of casting from out of range.
            if kind == "ranged":
                dx = self.player_x - enemy["x"]
                dy = self.player_y - enemy["y"]
                distance = math.hypot(dx, dy)
                if distance > RANGED_ATTACK_MAX_RANGE:
                    enemy["attack"] = None
                    enemy["attack_time"] = 0.0
                    enemy["attack_hit_timer"] = 0.0
                    enemy["projectiles"].clear()
                    if (enemy.get("alerted", False) and self.death_phase is None
                            and distance > 0.001):
                        step_speed = min(RANGED_APPROACH_SPEED,
                                         (distance - RANGED_ATTACK_MAX_RANGE) / max(dt, 0.001))
                        self.move_enemy_directed(enemy, dx / distance * step_speed,
                                                 dy / distance * step_speed, dt)
                    continue

            # The non-alert-sharing tutorial enemy inflicts contact damage and
            # flees for ten seconds before resuming its usual short-dash pursuit.
            if kind == "tutorial" and self.death_phase is None:
                retreat_left = enemy.get("touch_retreat_remaining", 0.0)
                if retreat_left > 0.0:
                    enemy["touch_retreat_remaining"] = max(0.0, retreat_left - dt)
                    rx, ry = enemy.get("touch_retreat_dir", (1.0, 0.0))
                    self.move_enemy_directed(enemy, rx * 200.0, ry * 200.0, dt)
                    if enemy["touch_retreat_remaining"] <= 0.0:
                        enemy["attack_cooldown"] = 0.0
                    # Contact during retreat does not reset the countdown.
                    continue

                contact_distance = self.enemy_world_radius + self.player_world_radius
                if math.hypot(enemy["x"] - self.player_x, enemy["y"] - self.player_y) <= contact_distance:
                    self.kill_player(source=enemy)
                    away_angle = math.atan2(enemy["y"] - self.player_y,
                                            enemy["x"] - self.player_x)
                    if math.hypot(enemy["x"] - self.player_x, enemy["y"] - self.player_y) < 0.001:
                        away_angle = random.uniform(0.0, math.tau)
                    away_angle += math.radians(random.uniform(-20.0, 20.0))
                    enemy["touch_retreat_dir"] = (math.cos(away_angle), math.sin(away_angle))
                    enemy["touch_retreat_remaining"] = 10.0
                    enemy["attack"] = None
                    enemy["attack_time"] = 0.0
                    enemy["attack_hit_timer"] = 0.0
                    continue
            if (enemy["attack"] is None and enemy.get("attack_hit_timer", 0.0) <= 0 and enemy["attack_cooldown"] <= 0
                    and enemy.get("alerted", False) and self.death_phase is None
                    and (kind != "tutorial" or self.tutorial_enemy_can_approach(enemy))
                    and (kind == "tutorial" or id(enemy) in eligible.get(kind, set()))):
                distance = math.hypot(self.player_x-enemy["x"], self.player_y-enemy["y"])
                if kind == "tutorial":
                    self.start_enemy_attack(enemy, "shortdash")
                elif kind == "close":
                    self.start_enemy_attack(enemy, "slash" if distance < 170 else random.choice(("dash_windup", "shortdash")))
                else:
                    # Rangers use the same ranged blast even at close distance.
                    self.start_enemy_attack(enemy, "ranged")
                if kind == "tutorial":
                    enemy["attack_cooldown"] = 2.0
                elif kind == "close":
                    enemy["attack_cooldown"] = self.enemy_attack_values(enemy)["close_cooldown"]
                # Rangers start their cooldown when the entire attack ends.
            # Continue in-flight animations even after the cast state ends.
            for proj in list(enemy["projectiles"]):
                if proj.get("kind")=="fencer":
                    continue
                proj["elapsed"] += dt
                if proj["elapsed"] >= proj["duration"]:
                    self.create_ranged_blast(proj["tx"], proj["ty"], enemy=enemy)
                    enemy["attack_hit_timer"] = 0.25
                    enemy["attack_hit_kind"] = "impact"
                    enemy["hit_aim_x"], enemy["hit_aim_y"] = proj["tx"], proj["ty"]
                    if (self.respawn_immunity <= 0 and self.death_phase is None
                            and math.hypot(self.player_x-proj["tx"], self.player_y-proj["ty"]) <= proj.get("impact_radius", 80.0)):
                        self.kill_player()
                    enemy["projectiles"].remove(proj)
            attack = enemy["attack"]
            if not attack:
                continue
            enemy["attack_time"] += dt
            t = enemy["attack_time"]
            ux, uy = enemy["attack_dir"]
            values = enemy.get("attack_values", self.enemy_attack_values())
            if attack == "dash_windup":
                # Hold position for one second then charge until the map stops us.
                if t >= values["dash_prep"]:
                    enemy["vx"] = 0.0; enemy["vy"] = 0.0; enemy["move_time"] = 0.0
                    enemy["attack"] = "dash_active"; enemy["attack_time"] = 0.0
            elif attack == "dash_active":
                remaining = enemy.get("dash_range", DASH_ATTACK_MAX_RANGE) - enemy.get("dash_travel", 0.0)
                step = min(1250 * dt, max(0.0, remaining))
                moved = step > 0 and self.move_enemy_directed(enemy, ux*step/dt, uy*step/dt, dt, stop_at_wall=True)
                if moved:
                    enemy["dash_travel"] += step
                    self.attack_player_if_in_range(enemy, self.enemy_world_radius + self.player_world_radius)
                if not moved or enemy["dash_travel"] >= enemy["dash_range"] - 0.01:
                    self.register_enemy_attack_hit(enemy, "dash_active")
                    enemy["attack"] = None
            elif attack == "slash":
                if t >= values["slash_prep"]:
                    self.register_enemy_attack_hit(enemy, "slash")
                    dx, dy = self.player_x-enemy["x"],self.player_y-enemy["y"]
                    if (math.hypot(dx,dy) <= values["slash_range"] and
                        (dx*ux+dy*uy)/max(0.001,math.hypot(dx,dy)) >= math.cos(math.radians(values["slash_angle"] / 2))):
                        self.attack_player_if_in_range(enemy, values["slash_range"])
                    enemy["attack"] = None
            elif attack == "shortdash":
                # Tutorial short dashes stop instantly if the player enters
                # the safe radius or drops to the final heart.
                if kind == "tutorial" and not self.tutorial_enemy_can_approach(enemy):
                    enemy["attack"] = None
                    enemy["attack_time"] = 0.0
                elif not self.move_enemy_directed(enemy,ux*650,uy*650,dt) or t > 0.19:
                    enemy["attack"] = None
            elif attack == "ranged":
                if t >= values["ranged_highlight"]:
                    # Warning phase ends now; projectile flight remains 0.5s.
                    enemy["projectiles"].append({"x":enemy["x"],"y":enemy["y"],"tx":enemy["aim_x"],"ty":enemy["aim_y"],"elapsed":0.0,"duration":0.5,
                                                 "impact_radius": values["impact_radius"]})
                    self.begin_ranged_random_dash(enemy)
            elif attack == "random_dash":
                dx, dy = enemy.get("random_dash_dir", (1.0, 0.0))
                self.move_enemy_directed(enemy, dx*750, dy*750, dt)
                if t >= enemy.get("random_dash_timer", 0.16):
                    enemy["attack"] = None
                    if kind == "ranged":
                        enemy["attack_cooldown"] = values["ranged_cooldown"]

    def draw_enemy_attack_visuals(self):
        # Transient canvas shapes, rebuilt at current camera coordinates.
        for item in self.enemy_attack_items:
            self.canvas.delete(item)
        self.enemy_attack_items = []
        self.sentry_beam_items = []
        self.sentry_highlight_items = []
        self.level5_spawned_highlight_items = []
        spawned_warning_active = False
        def polygon(points, color, translucent=True):
            coords = []
            for x,y in points:
                px,py = self.world_to_screen(x,y); coords.extend((px,py))
            item = self.canvas.create_polygon(*coords,fill=color,outline="",stipple="gray50" if translucent else "")
            self.enemy_attack_items.append(item)
            if spawned_warning_active and translucent:
                self.level5_spawned_highlight_items.append(item)
        def circle(x,y,r,color,translucent=True):
            px,py=self.world_to_screen(x,y); r*=self.world_to_pixel
            points=[]
            for degree in range(0,360,5):
                rad=math.radians(degree)
                points.extend((px+r*math.cos(rad),py+r*math.sin(rad)))
            item = self.canvas.create_polygon(*points,fill=color,outline="",stipple="gray50" if translucent else "")
            self.enemy_attack_items.append(item)
            if spawned_warning_active and translucent:
                self.level5_spawned_highlight_items.append(item)
        # Sentry impact flashes are transient decorations, not persistent beams.
        for flash in list(getattr(self,"sentry_impact_flashes",[])):
            flash["life"] -= self.frame_dt
            if flash["life"] <= 0.0:
                self.sentry_impact_flashes.remove(flash)
                continue
            progress=1.0-flash["life"]/flash["duration"]
            radius=flash["radius"]*(0.35+0.65*progress)
            if flash.get("kind") == "wall":
                flash_color = "#999999" if progress < 0.45 else "#505050"
            else:
                flash_color = "#fff64f" if progress < 0.45 else "#ffcf31"
            circle(flash["x"], flash["y"], radius,
                   flash_color, translucent=True)

        # Every Ranger owns its own world-space warning. Never suppress a
        # warning merely because it overlaps another Ranger's target: doing
        # so causes one attack's highlight to replace the other. Draw their
        # thin outer rings AFTER all translucent fills so both target areas
        # remain distinguishable, even if their centers are close together.
        ranged_warning_borders = []
        def ranged_warning(tx, ty, radius):
            color = (LEVEL1_RANGER_HIGHLIGHT
                     if self.current_level in BRAWLER_RANGER_LEVELS else "#FDBCB4")
            circle(tx, ty, radius, color, translucent=True)
            ranged_warning_borders.append((tx, ty, radius, color,
                                           spawned_warning_active))

        # World-anchored orange impact flash and outward-moving debris.
        dt=self.frame_dt
        for blast in list(self.enemy_blasts):
            blast["time"] -= dt
            if blast["time"] <= 0:
                self.enemy_blasts.remove(blast)
                continue
            circle(blast["x"], blast["y"],
                   blast["radius"]*(0.8+0.2*blast["time"]/blast["duration"]),
                   blast.get("color", "#ff8500"), translucent=not blast.get("opaque", False))
        for particle in list(self.enemy_blast_particles):
            particle["time"] -= dt
            if particle["time"] <= 0:
                self.enemy_blast_particles.remove(particle)
                continue
            particle["x"] += particle["vx"]*dt
            particle["y"] += particle["vy"]*dt
            circle(particle["x"],particle["y"],5.5,"#ff9c23",False)
        for enemy in self.enemies:
            if not enemy.get("alive",True) or enemy.get("kind") in ("swarm", "slasher", "fencer", "level5_boss"):
                continue
            if enemy.get("kind") == "sentry":
                # Guard protection is shown with half-visible yellow sparks
                # traveling from each nearby living ally toward this Sentry.
                t = enemy.get("attack_time",0.0)
                highlight_start = len(self.enemy_attack_items)
                if (enemy.get("attack") == "sweep" and
                        t < (enemy.get("sentry_attack_stats") or self.sentry_difficulty_stats())["sweep_warning"]):
                    polygon(enemy.get("sentry_sweep_warning",[]),"#e5dd3b",translucent=True)
                # Show active Chain warnings and the damage circles/links
                # left behind by previous Chain casts during the next Sweep.
                chain_groups = [(chain["zones"], True) for chain in
                                enemy.get("sentry_lingering_chains", [])]
                if enemy.get("attack") == "chain":
                    chain_groups.append((enemy.get("sentry_chain_zones", []), False))
                for zones, lingering in chain_groups:
                    for index, zone in enumerate(zones):
                        active = zone.get("fired", False) if lingering else t >= zone["active_at"]
                        circle(zone["x"],zone["y"],40.0,
                            "#ffdf00" if active else "#e7df72",translucent=not active)
                        if index > 0:
                            prev = zones[index-1]
                            x0,y0 = self.world_to_screen(prev["x"],prev["y"])
                            x1,y1 = self.world_to_screen(zone["x"],zone["y"])
                            self.enemy_attack_items.append(self.canvas.create_line(
                                x0,y0,x1,y1,
                                fill="#ffdd14" if active else "#c3be52",
                                width=max(2,int(50.0*self.world_to_pixel)),
                                stipple="" if active else "gray50"))
                self.sentry_highlight_items.extend(self.enemy_attack_items[highlight_start:])
                # Beams are straight, solid shapes rather than zigzag lightning.
                # These are deliberately layered BEHIND the cannon and turret.
                for beam in enemy.get("sentry_beams",[]):
                    x0,y0=self.world_to_screen(beam["x0"],beam["y0"])
                    x1,y1=self.world_to_screen(beam["x1"],beam["y1"])
                    item=self.canvas.create_line(x0,y0,x1,y1,
                        fill="#ffdd16",width=max(2,int(beam.get("width",20.0)*self.world_to_pixel)),
                        capstyle=tk.BUTT)
                    self.enemy_attack_items.append(item)
                    self.sentry_beam_items.append(item)
                continue
            attack=enemy.get("attack")
            is_hit = (enemy.get("attack_hit_timer", 0.0) > 0
                      and enemy.get("attack_hit_kind") not in ("dash_active", "impact")
                      and self.death_phase is None)
            spawned_warning_active = (self.current_level == 5
                and enemy.get('boss_spawn_group') is not None
                and not is_hit and enemy.get('attack') != 'dash_active')
            # Thrown-projectile telegraphs remain at the targeted ground
            # position throughout flight; they vanish only on impact, after
            # the short yellow impact flash has been displayed.
            if (not attack or attack == "random_dash") and enemy.get("projectiles"):
                attack = "ranged"
            elif attack == "random_dash":
                attack = None
            # Prioritize the completed attack's yellow impact shape for its
            # full timer, including the close-quarters slash cone.
            if is_hit:
                attack=enemy.get("attack_hit_kind")
            x,y=enemy.get("hit_x",enemy["x"]) if is_hit else enemy.get("warning_x",enemy["x"]),enemy.get("hit_y",enemy["y"]) if is_hit else enemy.get("warning_y",enemy["y"])
            ux,uy=(enemy.get("hit_dir") if is_hit else enemy.get("warning_dir",enemy.get("attack_dir",(1,0)))) or (1,0)
            vx,vy=-uy,ux
            values = enemy.get("attack_values", self.enemy_attack_values())
            if (self.current_level in BRAWLER_RANGER_LEVELS or enemy.get("boss_spawn_group") is not None) and enemy.get("kind") == "close":
                warning_color = (LEVEL1_BRAWLER_ATTACK if is_hit or attack == "dash_active"
                                 else LEVEL1_BRAWLER_HIGHLIGHT)
            elif (self.current_level in BRAWLER_RANGER_LEVELS or enemy.get("boss_spawn_group") is not None) and enemy.get("kind") == "ranged":
                warning_color = (LEVEL1_RANGER_ATTACK if is_hit
                                 else LEVEL1_RANGER_HIGHLIGHT)
            else:
                warning_color = ("#ffdb00" if is_hit else
                                 "#ff2915" if enemy.get("kind") == "close" else "#FDBCB4")
            damage_opaque = ((self.current_level in BRAWLER_RANGER_LEVELS or enemy.get("boss_spawn_group") is not None)
                             and enemy.get("kind") == "ranged" and is_hit)
            if attack in ("dash_windup", "dash_active"):
                d = enemy.get("hit_dash_range",0) if is_hit else enemy.get("dash_range", DASH_ATTACK_MAX_RANGE)
                # Telegraph is exactly one enemy diameter wide.
                half_width = self.enemy_world_radius
                polygon([(x+vx*half_width,y+vy*half_width),
                         (x-vx*half_width,y-vy*half_width),
                         (x+ux*d-vx*half_width,y+uy*d-vy*half_width),
                         (x+ux*d+vx*half_width,y+uy*d+vy*half_width)], warning_color,
                        translucent=not damage_opaque)
            elif attack=="slash":
                points=[(x,y)]
                for i in range(19):
                    spread=math.radians(values["slash_angle"])
                    a=math.atan2(uy,ux)-spread/2+spread*i/18
                    points.append((x+values["slash_range"]*math.cos(a),y+values["slash_range"]*math.sin(a)))
                polygon(points,warning_color,translucent=not damage_opaque)
            elif attack in ("ranged", "impact"):
                tx,ty=(enemy.get("hit_aim_x",x),enemy.get("hit_aim_y",y)) if is_hit else (enemy["aim_x"],enemy["aim_y"])
                if not (attack == "ranged" and enemy.get("projectiles")):
                    # One translucent warning per target: avoid stacking an
                    # additional warning over the projectile landing marker.
                    if attack == "ranged" and not is_hit:
                        ranged_warning(tx, ty, values["impact_radius"])
                    else:
                        circle(tx,ty,values["impact_radius"],warning_color,
                               translucent=not damage_opaque)
            for proj in enemy.get("projectiles",[]):
                if proj.get("kind")=="fencer":
                    continue
                # Its orange warning stays visible for the whole flight.
                ranged_warning(proj["tx"], proj["ty"], proj.get("impact_radius", values["impact_radius"]))
                progress=min(1.0,proj["elapsed"]/proj["duration"])
                # World-space trajectory starts at the throw point, not the
                # enemy's updated position (including during dodges).
                px=proj["x"]+(proj["tx"]-proj["x"])*progress
                py=proj["y"]+(proj["ty"]-proj["y"])*progress
                is_ranger_projectile = ((self.current_level in BRAWLER_RANGER_LEVELS or
                                         enemy.get("boss_spawn_group") is not None)
                                        and enemy.get("kind") == "ranged")
                projectile_color = ("#483C32" if is_ranger_projectile else "#635147")
                # Decorative Ranger shot: smaller and dark brown; the large
                # orange target warning and landing explosion are unchanged.
                size = (13+19*math.sin(math.pi*progress) if is_ranger_projectile
                        else 18+27*math.sin(math.pi*progress))
                circle(px,py,size,projectile_color,translucent=not is_ranger_projectile)

        # Draw every warning boundary after the fills, rather than allowing
        # a later Ranger's translucent circle to hide the earlier edge.
        for tx, ty, radius, color, is_spawned in ranged_warning_borders:
            px, py = self.world_to_screen(tx, ty)
            r = radius * self.world_to_pixel
            item = self.canvas.create_oval(px-r, py-r, px+r, py+r,
                fill="", outline=color,
                width=max(1, round(1.5 * self.world_to_pixel)))
            self.enemy_attack_items.append(item)
            if is_spawned:
                self.level5_spawned_highlight_items.append(item)

    def update_direction_indicator(self):
        # Level 1 uses its own green enemy-arrow trail in tutorial room 2.
        if self.current_level == 1 and getattr(self, 'tutorial_active', False):
            self.canvas.itemconfigure(self.direction_indicator, state='hidden')
            return
        if self.current_level == 5:
            # Before the boss fight, point to the arena center.
            # After the boss is defeated, point to the exit region.
            if self.death_phase is not None or self.in_menu or getattr(self, 'level5_game_complete', False):
                self.canvas.itemconfigure(self.direction_indicator, state='hidden')
                return
            if getattr(self, 'level5_exit_bridge_visible', False):
                # Hide the exit pointer as soon as ANY part of the finishing
                # region is on screen, including during the post-boss zoom.
                # Compare the region's projected bounds with the ACTUAL
                # viewport, rather than its distance from the player.
                region = self.level5_exit_region
                left, top = self.world_to_screen(region[0], region[1])
                right, bottom = self.world_to_screen(region[2], region[3])
                width, height = self.level3_view_width, self.level3_view_height
                if (min(left, right) < width and max(left, right) > 0
                        and min(top, bottom) < height and max(top, bottom) > 0):
                    self.canvas.itemconfigure(self.direction_indicator, state='hidden')
                    return
                target_x, target_y = rect_center(region)
            elif not getattr(self, 'level5_arena_entered', False):
                target_x, target_y = self.level5_arena_center
            else:
                self.canvas.itemconfigure(self.direction_indicator, state='hidden')
                return
            dx, dy = target_x-self.player_x, target_y-self.player_y
            distance = math.hypot(dx,dy)
            if distance < 0.01:
                self.canvas.itemconfigure(self.direction_indicator, state='hidden')
                return
            ux, uy = dx/distance, dy/distance
            vx, vy = -uy, ux
            width, height = self.level3_view_width, self.level3_view_height
            # Keep the tip safely inside the current viewport, independent
            # of the fixed view used later during the boss fight.
            offset = max(35*self.ui_scale,
                min(width,height)*.39 - 18*self.ui_scale)
            center_x = self.player_center_x + ux*offset
            center_y = self.player_center_y + uy*offset
            r = 15*self.ui_scale
            self.canvas.coords(self.direction_indicator,
                center_x+ux*r*1.65, center_y+uy*r*1.65,
                center_x-ux*r+vx*r, center_y-uy*r+vy*r,
                center_x-ux*r-vx*r, center_y-uy*r-vy*r)
            self.canvas.itemconfigure(self.direction_indicator,
                fill='#ffb347', state='normal')
            return
        # Level 3 only uses the direction pointer during its tutorial.
        # Hide it as soon as the road entrance is crossed, including while
        # its camera pans between sections and after checkpoint respawns.
        if self.current_level == 3 and getattr(self, "level3_road_active", False):
            self.direction_target = None
            self.direction_target_kind = None
            self.direction_timer = 0.0
            self.canvas.itemconfigure(self.direction_indicator, state="hidden")
            return
        self.direction_timer -= self.frame_dt
        if self.current_level == 4:
            # Four arenas are spawned together, but active_enemy_stage_ids
            # tracks only the current arena for progression. Search every
            # living enemy in the CURRENT loop before choosing a Sentry.
            if getattr(self, "level4_loops_unlocked", False):
                relevant_stages={arena["stage_id"] for arena in getattr(self, "level4_arenas", ())}
            else:
                relevant_stages=set(self.active_enemy_stage_ids)
            living=[e for e in self.enemies if e.get("alive", True)
                    and e.get("stage") in relevant_stages]
            normal_enemies=[e for e in living if e.get("kind") != "sentry"]
            enemies=normal_enemies if normal_enemies else living
        else:
            enemies=[e for e in self.enemies if e.get("alive",True)
                     and (e.get("stage") in self.active_enemy_stage_ids
                          or (self.current_level == 1 and not self.tutorial_enemy_defeated
                              and e.get("stage") == -2))]
        checkpoint=None
        elevator_target = None
        ending_target = None
        if self.current_level == 4 and not enemies:
            if getattr(self,"level4_ending_region",None) is not None:
                ending_target=rect_center(self.level4_ending_region)
            elif getattr(self,"level4_loops_unlocked",False):
                gate=getattr(self,"level4_current_loop_gate",None)
                if gate is not None and not gate.get("open",False):
                    ending_target=rect_center(gate["blue_rect"])
            elif getattr(self,"level4_front_blocker_rect",None) is not None:
                ending_target=rect_center(self.level4_front_blocker_rect)
        if self.current_level == 2 and getattr(self, "level2_is_ending_layout", False):
            region = getattr(self, "level2_end_region", None)
            if region is not None:
                ending_target = rect_center(region)
        elif not enemies and self.current_level == 3:
            if getattr(self, "level3_road_active", False):
                # Follow the next STREAMED section rather than pointing at
                # the static old Road 10 finish in every intermediate room.
                # In Endless Mode this target keeps moving north indefinitely.
                next_index = self.level3_road_stage + 1
                if (not self.endless_mode and
                        self.level3_road_stage == LEVEL3_ROAD_COMBAT_SECTIONS):
                    ending_target = (rect_center(self.level3_ending_exit_rect)
                                     if self.level3_ending_exit_rect is not None
                                     else self.level3_road_sections[-1]["center"])
                elif next_index < len(self.level3_road_sections):
                    ending_target = self.level3_road_sections[next_index]["center"]
                else:
                    ending_target = (self.level3_road_center_x,
                                     self.level3_road_sections[-1]["rect"][1])
            elif getattr(self, "level3_right_path_open", False) and self.level3_road_sections:
                # Once both tutorial enemies are defeated, guide the player
                # to the actual center of the FIRST road section, not the
                # obsolete target at the end of the former long walkway.
                ending_target = self.level3_road_sections[0]["center"]
            elif getattr(self, "level3_right_blocker_rect", None) is not None:
                ending_target = rect_center(self.level3_right_blocker_rect)
        elif not enemies and self.current_level == 2 and not getattr(self, "level2_is_ending_layout", False):
            # The first Level 2 room contains no enemies; direct the player
            # to the *starting* elevator rather than leaving the arrow blank.
            elevator_target = rect_center(self.level2_elevator_red)
        if not enemies and elevator_target is None and ending_target is None:
            pending=[c for c in self.checkpoints if not c.get("unlocked") and (c.get("tutorial") if self.tutorial_active else not c.get("tutorial"))]
            if pending:
                checkpoint=min(pending,key=lambda c:(rect_center(c["blue_rect"])[0]-self.player_x)**2+(rect_center(c["blue_rect"])[1]-self.player_y)**2)
        interval=0.5
        target_kind = "ending" if ending_target else "elevator" if elevator_target else "checkpoint" if checkpoint else "enemy"
        if (self.direction_timer <= 0 or self.direction_target_kind != target_kind
                or (ending_target is not None and self.direction_target != ending_target)):
            self.direction_timer=interval
            self.direction_target_kind=target_kind
            if ending_target:
                self.direction_target=ending_target
            elif elevator_target:
                self.direction_target=elevator_target
            elif checkpoint:
                self.direction_target=rect_center(checkpoint["blue_rect"])
            elif enemies:
                enemy=min(enemies,key=lambda e:(e["x"]-self.player_x)**2+(e["y"]-self.player_y)**2)
                self.direction_target=(enemy["x"],enemy["y"])
            else:
                self.direction_target=None
        if self.direction_target is None:
            self.canvas.itemconfigure(self.direction_indicator,state="hidden")
            return
        # The pointer is unnecessary as soon as the target enters visible fog.
        visible_radius = self.darkness_end_radius / self.world_to_pixel
        if enemies:
            near = min(enemies, key=lambda e: math.hypot(e["x"]-self.player_x,e["y"]-self.player_y))
            if math.hypot(near["x"]-self.player_x,near["y"]-self.player_y) <= visible_radius:
                self.canvas.itemconfigure(self.direction_indicator,state="hidden")
                return
        if math.hypot(self.direction_target[0]-self.player_x,
                      self.direction_target[1]-self.player_y) <= visible_radius:
            self.canvas.itemconfigure(self.direction_indicator,state="hidden")
            return
        dx=self.direction_target[0]-self.player_x; dy=self.direction_target[1]-self.player_y
        length=max(0.001,math.hypot(dx,dy)); ux,uy=dx/length,dy/length; vx,vy=-uy,ux
        # Fog boundary: position triangle just inside the outer fade edge.
        fog_edge = min(self.darkness_end_radius - 22 * self.ui_scale,
                       self.main_size / 2 - 26 * self.ui_scale)
        cx=self.player_center_x+ux*fog_edge
        cy=self.player_center_y+uy*fog_edge
        r=13*self.ui_scale
        self.canvas.coords(self.direction_indicator,cx+ux*r*1.7,cy+uy*r*1.7,cx-ux*r+vx*r,cy-uy*r+vy*r,cx-ux*r-vx*r,cy-uy*r-vy*r)
        self.canvas.itemconfigure(self.direction_indicator,fill="#ff8800" if (checkpoint or elevator_target or ending_target) else "#37dd28",state="normal")

    def resolve_enemy_collisions(self):
        minimum_distance = BASE_ENEMY_RADIUS * 2 + ENEMY_SEPARATION_GAP
        for i in range(len(self.enemies)):
            for j in range(i + 1, len(self.enemies)):
                a = self.enemies[i]
                b = self.enemies[j]

                if (
                    not a.get("alive", True)
                    or not b.get("alive", True)
                ):
                    continue
                if a.get("kind") == "level5_boss" or b.get("kind") == "level5_boss":
                    # The boss is immovable outside its own scripted dash.
                    continue

                dx = b["x"] - a["x"]
                dy = b["y"] - a["y"]
                distance = math.hypot(dx, dy)

                if distance >= minimum_distance:
                    continue
                # Active Brawler dashes and their windups are unpushable:
                # resolve overlaps by moving the *other* enemy only.
                fixed_a = ((a.get("kind") == "swarm" and a.get("attack") == "ground")
                           or self.enemy_is_charging(a)
                           or (a.get("kind") == "close" and a.get("attack") in
                               ("dash_active", "shortdash")))
                fixed_b = ((b.get("kind") == "swarm" and b.get("attack") == "ground")
                           or self.enemy_is_charging(b)
                           or (b.get("kind") == "close" and b.get("attack") in
                               ("dash_active", "shortdash")))
                if fixed_a and fixed_b:
                    continue

                if distance < 0.0001:
                    angle = random.random() * math.tau
                    nx = math.cos(angle)
                    ny = math.sin(angle)
                    distance = 0.0001
                else:
                    nx = dx / distance
                    ny = dy / distance

                tx = -ny
                ty = nx

                va_n = a["vx"] * nx + a["vy"] * ny
                va_t = a["vx"] * tx + a["vy"] * ty
                vb_n = b["vx"] * nx + b["vy"] * ny
                vb_t = b["vx"] * tx + b["vy"] * ty

                relative_normal_speed = (
                    va_n - vb_n
                )

                # Only exchange normal velocity while they are moving
                # toward one another. This avoids repeated bounce-swapping
                # on consecutive frames while the circles are separating.
                if relative_normal_speed > 0 and not (fixed_a or fixed_b):
                    a["vx"] = (
                        vb_n * nx
                        + va_t * tx
                    )
                    a["vy"] = (
                        vb_n * ny
                        + va_t * ty
                    )
                    b["vx"] = (
                        va_n * nx
                        + vb_t * tx
                    )
                    b["vy"] = (
                        va_n * ny
                        + vb_t * ty
                    )

                    a["move_time"] = max(
                        a["move_time"],
                        0.08
                    )
                    b["move_time"] = max(
                        b["move_time"],
                        0.08
                    )

                overlap = minimum_distance - distance
                correction = overlap / 2.0

                a_share = 0.0 if fixed_a else (overlap if fixed_b else correction)
                b_share = 0.0 if fixed_b else (overlap if fixed_a else correction)
                a_new_x = a["x"] - nx * a_share
                a_new_y = a["y"] - ny * a_share
                b_new_x = b["x"] + nx * b_share
                b_new_y = b["y"] + ny * b_share

                if not fixed_a and self.level3_enemy_position_allowed(
                        a,a_new_x,a_new_y,self.enemy_world_radius*a.get("radius_scale",1.0)):
                    a["x"] = a_new_x
                    a["y"] = a_new_y

                if not fixed_b and self.level3_enemy_position_allowed(
                        b,b_new_x,b_new_y,self.enemy_world_radius*b.get("radius_scale",1.0)):
                    b["x"] = b_new_x
                    b["y"] = b_new_y

    def get_enemy_relative_pixels(self, enemy):
        return (
            (enemy["x"] - self.player_x) * self.world_to_pixel,
            (enemy["y"] - self.player_y) * self.world_to_pixel
        )

    def get_enemy_desktop_center(self, enemy):
        rel_x, rel_y = self.get_enemy_relative_pixels(enemy)
        return (self.desktop_center_x + rel_x, self.desktop_center_y + rel_y)

    def enemy_touches_main_window(self, enemy):
        rel_x, rel_y = self.get_enemy_relative_pixels(enemy)
        half = self.main_size / 2
        visible_half = half + self.enemy_radius
        if self.current_level == 5:
            sx,sy = self.world_to_screen(enemy["x"],enemy["y"])
            r = 70.0*self.world_to_pixel if enemy.get("kind")=="level5_boss" else self.enemy_radius
            return (-r<=sx<=self.level3_view_width+r and -r<=sy<=self.level3_view_height+r)
        if self.current_level == 3 and getattr(self, "level3_road_active", False):
            sx, sy = self.world_to_screen(enemy["x"], enemy["y"])
            return (-self.enemy_radius <= sx <= self.level3_view_width+self.enemy_radius
                    and -self.enemy_radius <= sy <= self.level3_view_height+self.enemy_radius)
        return -visible_half <= rel_x <= visible_half and -visible_half <= rel_y <= visible_half

    def update_enemy_visuals(self):
        center = self.player_center_x
        center_y = self.player_center_y
        live_icons = {item for enemy in self.enemies for item in (enemy.get("cb_icon"), enemy.get("invul_icon")) if item is not None}
        for obsolete in self.enemy_colorblind_icon_items - live_icons:
            self.canvas.delete(obsolete)
        self.enemy_colorblind_icon_items = live_icons

        for enemy, shape_pair in zip(
            self.enemies,
            self.enemy_shapes
        ):
            outer_item, inner_item = shape_pair

            rel_x, rel_y = self.get_enemy_relative_pixels(
                enemy
            )

            main_x = center + rel_x
            main_y = center_y + rel_y

            visible = self.enemy_touches_main_window(
                enemy
            )

            if enemy.get("alive", True):
                invulnerable = self.enemy_is_invulnerable(enemy)
                if enemy.get("kind") == "level5_boss":
                    outer_color, inner_color = "#a020f0", "#731dc3"
                    if any(other is not enemy and other.get("alive",False) for other in self.enemies):
                        outer_color = "#ffffff"
                    elif enemy.get("boss_color") in ("red","blue"):
                        outer_color=self.weapon_color_value(enemy["boss_color"])
                elif enemy.get("kind") == "sentry":
                    outer_color, inner_color = ("#ffffff" if invulnerable else "#8f8900"), "#fff200"
                elif enemy.get("kind") in ("swarm","slasher","fencer"):
                    outer_color,inner_color={"swarm":("#FA8072","#F4C2C2"),"slasher":("#ff810b","#dde327"),
                                             "fencer":("#ff65fc","#a552ff")}[enemy["kind"]]
                    if invulnerable:
                        outer_color = "#ffffff"
                    elif enemy["kind"] == "fencer" and enemy.get("l2_dashing",0.0) > 0:
                        outer_color = "#CE2029"
                elif enemy.get("kind") == "ranged":
                    outer_color, inner_color = (self.brawler_ranger_body_palette(enemy)
                                                or ("#008a88", "#48cc79"))
                elif enemy.get("kind") == "tutorial":
                    if enemy.get("color_key") == "blue":
                        outer_color, inner_color = self.weapon_color_value("blue"), "#248c21"
                    elif enemy.get("color_key") == "red":
                        outer_color, inner_color = self.weapon_color_value("red"), "#248c21"
                    else:
                        outer_color, inner_color = "#35bb35", "#248c21"
                elif enemy.get("attack") == "dash_active":
                    outer_color, inner_color = "#33c12b", "#CE2029"
                else:
                    outer_color, inner_color = (self.brawler_ranger_body_palette(enemy)
                                                or ("#33c12b", "#147c09"))
                if enemy.get("kind") != "level5_boss" and enemy.get("color_key") in ("red","blue"):
                    outer_color = ("#ffffff" if invulnerable
                                   else self.weapon_color_value(enemy["color_key"]))
            else:
                corpse_colors = {
                    "sentry": ("#2b2b2b", "#383838"),
                    "level5_boss": ("#321043", "#2a0b37"),
                    "swarm": ("#713b36", "#694f4f"),
                    "slasher": ("#754015", "#656711"),
                    "fencer": ("#742b75", "#52287b"),
                }
                body_palette = self.brawler_ranger_body_palette(enemy)
                if body_palette is not None:
                    # Keep corpses visibly dead/darker, but with the same hue
                    # as this enemy's own body (Rangers no longer turn green).
                    outer_color = blend_color(body_palette[0], "#101010", 0.64)
                    inner_color = blend_color(body_palette[1], "#101010", 0.64)
                else:
                    outer_color, inner_color = corpse_colors.get(
                        enemy.get("kind"), ("#00641c", "#043516"))

            # The main body brightens briefly on a successful player-bullet
            # hit, including the first instant of a lethal hit. The colored
            # outer ring (red/blue, invulnerable, etc.) stays untouched.
            hit_flash = enemy.get("body_hit_flash_remaining", 0.0)
            if hit_flash > 0.0:
                amount = 0.72 * clamp(hit_flash / ENEMY_BODY_HIT_FLASH_TIME, 0.0, 1.0)
                inner_color = blend_color(inner_color, "#ffffff", amount)
                enemy["body_hit_flash_remaining"] = max(0.0, hit_flash - self.frame_dt)

            if visible:
                r = ((enemy.get("sentry_world_radius", 80.0) * self.world_to_pixel)
                     if enemy.get("kind") == "sentry" else
                     70.0*self.world_to_pixel if enemy.get("kind") == "level5_boss" else
                     (self.enemy_world_radius*self.world_to_pixel
                      if self.current_level==5 else self.enemy_radius) *
                     enemy.get("radius_scale",1.0) * (
                        self.level3_road_zoom if self.current_level == 3 and self.level3_road_active else 1.0))
                inner_r = max(1,
                    r - (8.0*self.world_to_pixel if enemy.get("kind") in ("sentry", "level5_boss")
                         else ((BASE_RING_THICKNESS*self.world_to_pixel)
                               if self.current_level==5 else self.ring_thickness *
                               (self.level3_road_zoom if self.current_level == 3
                                and self.level3_road_active else 1.0))))

                self.canvas.coords(
                    outer_item,
                    main_x - r,
                    main_y - r,
                    main_x + r,
                    main_y + r
                )

                self.canvas.coords(
                    inner_item,
                    main_x - inner_r,
                    main_y - inner_r,
                    main_x + inner_r,
                    main_y + inner_r
                )

                self.canvas.itemconfigure(
                    outer_item,
                    state="normal",
                    fill=outer_color
                )

                # In Levels 3/4 the red/blue outer ring identifies the
                # matching bullet. Keep it, but add the Ranger's darker
                # brown outline around the peach center so both cues show.
                ranger_weapon_ring = (
                    (self.current_level in (3, 4) or enemy.get("boss_spawn_group") is not None)
                    and enemy.get("alive", True)
                    and enemy.get("kind") == "ranged"
                    and enemy.get("color_key") in ("red", "blue")
                )
                self.canvas.itemconfigure(
                    inner_item,
                    state="normal",
                    fill=inner_color,
                    outline=LEVEL1_RANGER_OUTLINE if ranger_weapon_ring else "",
                    width=max(1.0, 3.0 * self.world_to_pixel) if ranger_weapon_ring else 1
                )

            else:
                self.canvas.itemconfigure(
                    outer_item,
                    state="hidden"
                )

                self.canvas.itemconfigure(
                    inner_item,
                    state="hidden"
                )

            cannon_item = enemy.get("sentry_cannon_item")
            if cannon_item is not None:
                if visible:
                    a = enemy.get("sentry_cannon_angle", 0.0)
                    ux,uy = math.cos(a),math.sin(a)
                    vx,vy = -uy,ux
                    # Inverted cone / funnel: narrow neck meets the body,
                    # broad muzzle opens away from the sentry's center.
                    neck_x = main_x + ux*r*.18
                    neck_y = main_y + uy*r*.18
                    mouth_x = main_x + ux*r*1.16
                    mouth_y = main_y + uy*r*1.16
                    # Keep the neck narrow while widening the mouth to a
                    # consistent 140 world units at every camera zoom.
                    mouth_half = SENTRY_CANNON_WIDTH * 0.5 * self.world_to_pixel
                    neck_half = r*.13
                    self.canvas.coords(cannon_item,
                        neck_x+vx*neck_half,neck_y+vy*neck_half,
                        mouth_x+vx*mouth_half,mouth_y+vy*mouth_half,
                        mouth_x-vx*mouth_half,mouth_y-vy*mouth_half,
                        neck_x-vx*neck_half,neck_y-vy*neck_half)
                    self.canvas.itemconfigure(cannon_item, state="normal",
                        fill="#464646" if enemy.get("alive",True) else "#161616",
                        outline="#080808" if enemy.get("alive",True) else "#040404")
                    # The attack highlight and circular turret must cover this piece.
                    self.canvas.tag_lower(cannon_item, outer_item)
                else:
                    self.canvas.itemconfigure(cannon_item, state="hidden")

            # A white X takes priority over the red/orange hexagon and
            # blue/purple star whenever the enemy is actually invulnerable.
            show_invul = (self.colorblind_mode and visible and enemy.get("alive", True)
                          and self.enemy_is_invulnerable(enemy))
            cb_icon = enemy.get("cb_icon")
            show_cb_icon = (self.colorblind_mode and visible and enemy.get("alive", True)
                            and not show_invul
                            and enemy.get("color_key") in ("red", "blue"))
            if cb_icon is None and enemy.get("color_key") in ("red","blue"):
                cb_icon = self.canvas.create_polygon(
                    0, 0, 0, 0, fill="", outline="", state="hidden")
                enemy["cb_icon"] = cb_icon
                self.enemy_colorblind_icon_items.add(cb_icon)
            if cb_icon is not None:
                if show_cb_icon:
                    # Draw a clearly readable colored symbol over each enemy's
                    # inner circle; it receives fog along with the enemy sprite.
                    icon_radius = max(10.0, inner_r * 0.67)
                    color = self.weapon_color_value(enemy["color_key"])
                    if enemy.get("color_key") == "blue":
                        points = four_point_star_points(
                            main_x, main_y, icon_radius, icon_radius * 0.38)
                    else:
                        points = regular_polygon_points(main_x, main_y, icon_radius, 6)
                    self.canvas.coords(cb_icon, *points)
                    self.canvas.itemconfigure(cb_icon, state="normal",
                        fill=color, outline="#090909",
                        width=max(1, int(2 * self.ui_scale)))
                    self.canvas.tag_raise(cb_icon, inner_item)
                else:
                    self.canvas.itemconfigure(cb_icon, state="hidden")

            invul_icon = enemy.get("invul_icon")
            if invul_icon is None and show_invul:
                invul_icon = self.canvas.create_text(0, 0, text="X", fill="#ffffff",
                    state="hidden", font=("Arial", max(12, int(round(18 * self.ui_scale))), "bold"))
                enemy["invul_icon"] = invul_icon
                self.enemy_colorblind_icon_items.add(invul_icon)
            if show_invul and invul_icon is not None:
                self.canvas.coords(invul_icon, main_x, main_y)
                self.canvas.itemconfigure(invul_icon, state="normal",
                    font=("Arial", max(12, int(round(inner_r * 1.15))), "bold"))
                self.canvas.tag_raise(invul_icon)
            elif invul_icon is not None:
                self.canvas.itemconfigure(invul_icon, state="hidden")

        self.canvas.itemconfigure(self.enemy_left_text, text="", state="hidden")

        self.canvas.tag_raise(
            self.player_outer
        )

        self.canvas.tag_raise(
            self.player_inner
        )

        self.raise_hud()


    def ensure_attack_effect_layers(self):
        """Last world relayer: no enemy warning, hazard, beam or attack part
        can be covered by a floor, building, rubble, or elevator surface.

        The draw order is scenery < all attack graphics < sentry cannon <
        sentry warnings < enemy bodies/icons < fog < player. Re-raise each
        active Canvas item explicitly, including late-created effects that
        might not be registered in a category-specific collection. This must
        run AFTER update_map_visuals(), draw_enemy_attack_visuals(), and
        draw_level2_enemy_attacks() each frame.
        """
        # A unified list also catches attack parts created by older Level 2
        # visual routines and Sentry beam/highlight items from this frame.
        effects = []
        for group in ("highlight", "area", "part"):
            effects.extend(getattr(self, "level2_effect_layers", {}).get(group, ()))
        effects.extend(getattr(self, "level2_attack_items", ()))
        effects.extend(getattr(self, "enemy_attack_items", ()))
        effects.extend(getattr(self, "sentry_beam_items", ()))
        effects.extend(getattr(self, "sentry_highlight_items", ()))
        # Raise Grid warnings first, directly over scenery, then EVERY other
        # combat effect. In particular this keeps the Grid telegraph BELOW
        # all active boss, summoned-enemy and Level 2 damage areas—even
        # when a damage area is created later in the same frame.
        grid_warning_items = set()
        if self.current_level == 5 and getattr(self, 'level5_arena_entered', False):
            grid_warning_items = set(getattr(self, 'level5_boss_warning_layers', {}).get('grid', ()))
            for item in grid_warning_items:
                self.canvas.tag_raise(item)
        raised = set(grid_warning_items)
        for item in effects:
            if item is not None and item not in raised:
                self.canvas.tag_raise(item)
                raised.add(item)

        # Swarm/Fencer attack sparks live in the shared particle system rather
        # than the effect-shape lists. Keep these above the floor too, while
        # retaining normal enemy sprites and the player above them.
        if self.current_level in (2,3,4,5):
            for particle in getattr(self, "particles", ()):
                if particle.get("enemy_attack_particle"):
                    item = particle.get("item")
                    if item is not None:
                        self.canvas.tag_raise(item)

        if self.current_level == 4:
            # Guard links go above the floor/terrain and below every cannon,
            # enemy and player, even after the late map relayer runs.
            for line in getattr(self, "sentry_guard_line_items", ()):
                self.canvas.tag_raise(line)
            # Keep turrets behind warning circles and their own bodies.
            for enemy in self.enemies:
                cannon = enemy.get("sentry_cannon_item")
                if cannon is not None:
                    self.canvas.tag_raise(cannon)
            for item in getattr(self, "sentry_highlight_items", ()):
                self.canvas.tag_raise(item)

        if self.current_level in BRAWLER_RANGER_LEVELS:
            for fx in getattr(self, "sentry_death_effects", ()):
                if fx.get("kind") == "ranger_impact":
                    self.canvas.tag_raise(fx["ring"])
                    for piece in fx["debris"]:
                        self.canvas.tag_raise(piece["item"])

        # Preserve the existing ordering AMONG warnings, but draw enemy
        # bodies and accessibility icons above ALL those warnings (including
        # summoned enemy warnings, which intentionally have top priority
        # among highlights). Do not raise highlights again afterward.
        if self.current_level == 5:
            self.raise_level5_attack_highlights()
        for enemy, (outer, inner) in zip(self.enemies, self.enemy_shapes):
            self.canvas.tag_raise(outer)
            self.canvas.tag_raise(inner)
            for key in ("cb_icon", "invul_icon"):
                item = enemy.get(key)
                if item is not None:
                    self.canvas.tag_raise(item)
        # Keep existing distance fog and the player/UI behavior unchanged.
        self.canvas.tag_raise(self.darkness_overlay)

    def raise_darkness_overlay(self):
        # World layering is centralized so streaming/rebuilds cannot scramble
        # the requested object order.
        self.enforce_map_layers()
        if self.current_level == 5:
            self.canvas.itemconfigure(self.darkness_overlay,
                state="hidden" if getattr(self,"level5_arena_entered",False) else "normal")


    def raise_hud(self):
        if self.current_level == 5:
            self.update_level5_boss_hud()
        self.canvas.tag_raise(self.dash_bar_bg)
        self.canvas.tag_raise(self.dash_bar_fill)
        self.canvas.tag_raise(self.status_bar_bg)
        self.canvas.tag_raise(self.status_bar_fill)
        self.canvas.tag_raise(self.hud_bullet_icon_hex)
        self.canvas.tag_raise(self.hud_bullet_icon_star)
        self.canvas.tag_raise(self.ammo_shadow)
        self.canvas.tag_raise(self.ammo_text)
        for item in self.enemy_bar_items:
            self.canvas.tag_raise(item)
        for item in self.health_heart_items:
            self.canvas.tag_raise(item)
        self.canvas.tag_raise(self.direction_indicator)
        self.canvas.tag_raise(self.level3_loop_text)
        self.canvas.tag_raise(self.level3_complete_text)
        if hasattr(self, "tutorial_text"):
            self.canvas.tag_raise(self.tutorial_text)
        for items in getattr(self, "tutorial_icon_items", {}).values():
            for item in items:
                self.canvas.tag_raise(item)
        for item in getattr(self,'tutorial_instruction_items',{}).values():
            self.canvas.tag_raise(item)

    def game_loop(self):
        if not self.running or not self.game_started:
            return

        now = time.perf_counter()

        self.frame_dt = clamp(
            now - self.last_frame_time,
            0.001,
            0.050
        )

        self.last_frame_time = now
        self.update_cheat_live_stats(
            now, frame_rendered=not self.paused and self.return_menu_transition is None)
        if self.paused or self.return_menu_transition is not None:
            # Freeze all gameplay while leaving/pausing. The return transition
            # uses its own timer so the black fade and window zoom still run.
            self.root.after(UPDATE_MS, self.game_loop)
            return

        if self.level_exit_phase == "fade_out":
            # No simulation or scene relayer is needed during the 0.85-second
            # fade. Freeze the outgoing world instead of deleting/recreating
            # hundreds of attack Canvas objects under an increasingly opaque
            # black overlay. On full blackout, load the next level once.
            self.update_level_exit()
            self.root.after(UPDATE_MS, self.game_loop)
            return

        if (self.death_phase is None and self.level_exit_phase is None
                and not self.level_completed and self.seconds_since_respawn is not None):
            self.seconds_since_respawn += self.frame_dt
            if self.seconds_since_respawn >= 10.0:
                self.seconds_since_respawn = None
                self.quick_respawn_death_streak = 0
        if self.death_phase is None and self.respawn_enemy_ignore_remaining > 0.0:
            self.respawn_enemy_ignore_remaining = max(
                0.0, self.respawn_enemy_ignore_remaining - self.frame_dt)

        if (not self.level_completed and self.level_exit_phase is None
                and self.death_phase is None and not getattr(self,"level2_elevator_phase",None)
                and getattr(self,"level3_exit_animation",None) is None):
            self.update_player()
        if self.current_level == 3:
            self.update_level3_road_loop()
        if self.current_level == 4:
            self.update_level4_loop()
        if self.current_level == 5:
            self.update_level5_entry()
            self.update_level5_boss()
            self.update_level5_exit()
            self.update_level5_completion()
        if getattr(self,"current_level",1)==2:
            self.update_level2_elevator()
        self.unload_tutorial_after_checkpoint()
        self.update_dash_cooldown()
        self.update_dash_trails()
        self.update_player_health()
        if self.death_phase is None and self.level_exit_phase is None:
            self.update_enemies()
            if self.current_level==3 and self.level3_road_active:
                self.enforce_level3_attack_limits()
            if self.current_level in (2, 4, 5) or (self.current_level==3 and self.level3_road_active):
                self.update_level2_enemy_ai()
            self.update_weapon_state()
        self.update_sentry_attacks(self.frame_dt)
        self.update_enemy_attacks()
        self.update_status_bar()
        self.update_map_visuals()
        self.update_tutorial_scenery()
        self.update_ending_scenery()
        self.update_ending_completion()
        self.update_checkpoints()
        self.update_gun_barrel()
        self.update_bullet_effects()
        self.update_sentry_death_effects(self.frame_dt)
        self.update_sentry_fx_particles(self.frame_dt)
        self.update_enemy_visuals()
        self.update_enemy_bar()
        self.draw_enemy_attack_visuals()
        self.draw_level5_boss_attacks()
        self.update_direction_indicator()
        self.raise_darkness_overlay()
        # enforce_map_layers() places the floor/walls above prior frame's
        # attack shapes, so rebuild and raise Level 2 effects afterwards.
        self.draw_level2_enemy_attacks()
        if self.current_level==2 and self.level2_elevator_phase in ("travel","arrival","settle"):
            for item in getattr(self,"level2_hidden_items",[]):
                self.canvas.itemconfigure(item,state="hidden")
        if self.current_level==2 and self.level2_loop_index==0 and self.level2_elevator_phase not in ("travel","arrival","settle"):
            for item,owner in zip(self.map_rect_items,self.floor_owners):
                self.canvas.itemconfigure(item,state="normal" if owner in ("level2_elevator","level2_connector","level2_start") else "hidden")
            for item in self.floor_decoration_items+self.level2_wall_band_items:
                self.canvas.itemconfigure(item,state="normal")
            for items in self.level2_wall_items:
                for item in items:self.canvas.itemconfigure(item,state="hidden")
        # World-layer order for Level 2, low -> high.
        if self.current_level==2:
            for item in self.map_rect_items+self.floor_decoration_items:
                self.canvas.tag_lower(item)
            for item in self.map_rect_items:
                self.canvas.tag_raise(item)
            for item in self.floor_decoration_items:
                self.canvas.tag_raise(item)
            for item,_,_ in getattr(self,"level2_elevator_items",[]):
                self.canvas.tag_raise(item)
            for corpse in [e for e in self.enemies if not e.get("alive",True)]:
                pass
            for group in ("highlight","area","part"):
                for item in getattr(self,"level2_effect_layers",{}).get(group,[]):
                    self.canvas.tag_raise(item)
        for effect_item in self.enemy_attack_items:
            self.canvas.tag_raise(effect_item)
        if self.current_level == 5:
            for particle in self.particles:
                if particle.get('enemy_attack_particle') and particle.get('item') is not None:
                    self.canvas.tag_raise(particle['item'])
        if self.current_level == 2:
            for group in ("highlight","area","part"):
                for item in self.level2_effect_layers.get(group,[]):
                    self.canvas.tag_raise(item)
            self.canvas.tag_raise(self.laser_line)
            for outer,inner in self.enemy_shapes:
                self.canvas.tag_raise(outer);self.canvas.tag_raise(inner)
            for enemy in self.enemies:
                for key in ("cb_icon", "invul_icon"):
                    item = enemy.get(key)
                    if item is not None:
                        self.canvas.tag_raise(item)
            for bucket in ("dark", "puddles", "tables", "rubble", "end"):
                for item in getattr(self, "level2_ending_layer_groups", {}).get(bucket, []):
                    self.canvas.tag_raise(item)
            for item in getattr(self,"level2_wall_band_items",[]):self.canvas.tag_raise(item)
            for items in getattr(self,"level2_wall_items",[]):
                for item in items:self.canvas.tag_raise(item)
            # Attack particles stay visible above enemies, but behind solid walls.
            for particle in getattr(self,"particles",[]):
                item=particle.get("item")
                if item is not None:self.canvas.tag_raise(item)
            for item in getattr(self,"level2_elevator_doors",[]):
                self.canvas.tag_raise(item)
            for item in getattr(self,"level2_wall_band_items",[]):
                self.canvas.tag_raise(item)
            for items in getattr(self,"level2_wall_items",[]):
                for item in items:self.canvas.tag_raise(item)
            # Bullets must remain above all floor, elevator, rubble and
            # attack-highlight layers, including after the late world relayer.
            for projectile in self.bullet_projectiles:
                self.canvas.tag_raise(projectile["base_item"])
                self.canvas.tag_raise(projectile["item"])
            # Level 2 relayers scenery after the generic fog pass; re-raise
            # the radial fog here so stage floors, walls and enemies fade again.
            if getattr(self, "darkness_overlay", None) is not None:
                self.canvas.tag_raise(self.darkness_overlay)
            # LAST world relayer: bullet shapes and their visible yellow/orange
            # trails must be above the map, rubble, elevator and attack marks.
            # This runs after all floor/wall/fog layering each frame, so a
            # subsequent map update cannot cover newly spawned bullets.
            for tracer in self.bullet_tracers:
                item = tracer.get("item")
                if item is not None:
                    self.canvas.tag_raise(item)
            for projectile in self.bullet_projectiles:
                for key in ("base_item", "item"):
                    item = projectile.get(key)
                    if item is not None:
                        self.canvas.tag_raise(item)
            for part in (self.gun_barrel,self.gun_breach,self.gun_breach_rear):
                self.canvas.tag_raise(part)
        if self.current_level==3 and self.level3_road_active:
            # Road and attack warnings are below the enemy sprites.  Layer
            # the attack marks first, then every body and accessibility icon.
            for group in ("highlight","area","part"):
                for item in self.level2_effect_layers.get(group,[]):
                    self.canvas.tag_raise(item)
            for item in self.enemy_attack_items:
                self.canvas.tag_raise(item)
            for enemy,(outer,inner) in zip(self.enemies,self.enemy_shapes):
                self.canvas.tag_raise(outer)
                self.canvas.tag_raise(inner)
                for key in ("cb_icon", "invul_icon"):
                    item = enemy.get(key)
                    if item is not None:
                        self.canvas.tag_raise(item)
            # Fog stays above the entire combat layer, beneath the player.
            self.canvas.tag_raise(self.darkness_overlay)
        if self.current_level == 4:
            # Full Level 4 draw order: beam, cannon, yellow warnings, turret,
            # fog, bright firing/impact sparks. Never let a beam mask the cannon.
            for item in self.enemy_attack_items:
                self.canvas.tag_raise(item)
            for enemy in self.enemies:
                cannon = enemy.get("sentry_cannon_item")
                if cannon is not None:
                    self.canvas.tag_raise(cannon)
            for item in getattr(self,"sentry_highlight_items",[]):
                self.canvas.tag_raise(item)
            for enemy,(outer,inner) in zip(self.enemies,self.enemy_shapes):
                self.canvas.tag_raise(outer)
                self.canvas.tag_raise(inner)
                for key in ("cb_icon","invul_icon"):
                    item=enemy.get(key)
                    if item is not None:
                        self.canvas.tag_raise(item)
            self.canvas.tag_raise(self.darkness_overlay)
            for fx in getattr(self, "sentry_death_effects", []):
                self.canvas.tag_raise(fx["ring"])
                for debris in fx["debris"]:
                    self.canvas.tag_raise(debris["item"])
            # Spark particles are explicitly above fog; the old general
            # particle stack sat below fog and looked like it never fired.
            for particle in self.particles:
                if particle.get("sentry"):
                    self.canvas.tag_raise(particle["item"])
            for particle in getattr(self, "sentry_fx_particles", []):
                self.canvas.tag_raise(particle["item"])
        # A final shared pass is essential: earlier map/floor updates can
        # otherwise bury highlights and damaging parts beneath the floor.
        self.ensure_attack_effect_layers()
        # Sentry impact/guard sparks intentionally remain above fog.
        if self.current_level == 4:
            for particle in getattr(self, "sentry_fx_particles", []):
                self.canvas.tag_raise(particle["item"])
        # Dash ghosts are world-anchored, but must render on top of the
        # floor, elevator flooring, world effects and the radial fog.
        for trail in self.dash_trails:
            self.canvas.tag_raise(trail["outer"])
            self.canvas.tag_raise(trail["inner"])
        # The weapon is world scenery relative to ALL enemy combat layers.
        # Do not raise it again after the final effect/enemy pass below.
        for part in (self.laser_line, self.gun_barrel, self.gun_breach, self.gun_breach_rear):
            self.canvas.tag_raise(part)
        self.canvas.tag_raise(self.player_outer)
        self.canvas.tag_raise(self.player_inner)
        self.update_tutorial_text()
        self.raise_hud()
        self.update_level3_tutorial_overlay()
        self.update_combat_hud_slide()
        self.update_loop_progress_ui()
        # The Level 3 endless counter uses update_loop_progress_ui() above:
        # centered at the top, with the same five-second entrance/exit as Level 2.
        self.canvas.itemconfigure(self.level3_loop_text, state="hidden", text="")
        self.update_level3_progress_ui()
        self.canvas.itemconfigure(self.level3_complete_text,
            state="normal" if (self.current_level == 3 and self.level3_road_finish) else "hidden",
            text=self.tr("level_complete"))
        self.canvas.tag_raise(self.level3_loop_text)
        self.canvas.tag_raise(self.level3_complete_text)
        self.update_ending_fade()
        self.update_death_effects()
        # Late screen/fade updates must not re-cover combat effects with floors.
        # Place the entire weapon UNDER attacks, highlights, enemy bodies and
        # corpses, then restore the player body and HUD above the world.
        for part in (self.laser_line, self.gun_barrel, self.gun_breach, self.gun_breach_rear):
            self.canvas.tag_raise(part)
        if getattr(self, 'death_corpse', None) is not None:
            self.canvas.tag_raise(self.death_corpse['item'])
        self.ensure_attack_effect_layers()
        if self.current_level == 4:
            for particle in getattr(self, "sentry_fx_particles", ()):
                self.canvas.tag_raise(particle["item"])
        self.canvas.tag_raise(self.player_outer)
        self.canvas.tag_raise(self.player_inner)
        self.raise_hud()
        self.update_level1_tutorial_guidance()
        # Level 3 tutorial UI must sit ABOVE fog even after the final world
        # relayer, not merely after its earlier draw call.
        if self.current_level == 3:
            for item in getattr(self, 'level3_tutorial_items', ()):
                self.canvas.tag_raise(item)
        if self.current_level == 5 and getattr(self,"level5_game_complete",False):
            # The ending cutscene must cover all level geometry and HUD.
            self.canvas.tag_raise(self.level5_cutscene_bg)
            for item in getattr(self, 'level5_cutscene_sky_bands', ()): self.canvas.tag_raise(item)
            self.canvas.tag_raise(self.level5_cutscene_moon)
            self.canvas.tag_raise(self.level5_cutscene_moon_hollow)
            for item in getattr(self, 'level5_cutscene_city_items', ()):
                self.canvas.tag_raise(item)
            for item in getattr(self, 'level5_cutscene_heli_items', ()):
                self.canvas.tag_raise(item)
            self.canvas.tag_raise(self.level5_complete_text)
            self.canvas.tag_raise(self.level5_unlock_hint_text)
        for item in getattr(self, "loop_progress_items", ()):
            self.canvas.tag_raise(item)
        self.update_pause_button()

        self.root.after(UPDATE_MS, self.game_loop)

    def quit_game(self):
        if not self.running:
            return

        self.running = False
        if self.pause_window is not None:
            try:
                self.pause_window.destroy()
            except tk.TclError:
                pass
            self.pause_window = None
        if self.cheat_window is not None:
            try:
                self.cheat_window.destroy()
            except tk.TclError:
                pass
        try:
            self.main_window.destroy()
        except tk.TclError:
            pass

        try:
            self.root.destroy()
        except tk.TclError:
            pass


if __name__ == "__main__":
    Game()
