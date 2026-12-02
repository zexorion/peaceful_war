"""Global constants.

One source of truth for every number that more than one module needs.
If you need a new shared constant, add it here — do not duplicate it elsewhere.
"""

# --- internal resolution (16:9) -------------------------------------------
# 640x360 scaled x3 = 1920x1080 exactly, so fullscreen is pixel-perfect on a
# 1080p screen. x2 = 1280x720 for windowed play.
WIDTH = 640
HEIGHT = 360
FPS = 60
WINDOW_SCALE = 2

# --- palette: night desert ------------------------------------------------
SKY_TOP = (22, 14, 44)
SKY_BOTTOM = (116, 40, 88)
STAR = (236, 222, 255)

MOON = (255, 205, 128)
MOON_RING = (226, 130, 78)

TERRAIN_EDGE = (236, 152, 80)   # rim light on the surface
TERRAIN_NEAR = (120, 56, 44)    # dirt just under the surface
TERRAIN_DEEP = (32, 16, 28)     # dirt at the bottom of the screen

P1 = (64, 224, 184)             # player one
P2 = (240, 118, 62)             # player two
TRACK = (30, 24, 32)

INK = (240, 238, 230)
DIM = (150, 132, 150)
AIM = (222, 214, 226)

# --- gameplay tuning ------------------------------------------------------
GRAVITY = 0.18                  # px per frame^2
WIND_ACC = 0.004                # px per frame^2 per wind unit
POWER_SPEED = 0.085             # launch speed per power unit

TANK_P1_X = 118
TANK_P2_X = 522
TANK_START_HP = 100
TANK_BARREL_LEN = 12
TANK_TURRET_Y_OFFSET = 12
TANK_HIT_RADIUS = 10

ANGLE_MIN = 1.0
ANGLE_MAX = 179.0
ANGLE_STEP = 1.5
DEFAULT_ANGLE_P1 = 45.0
DEFAULT_ANGLE_P2 = 135.0

POWER_MIN = 10
POWER_MAX = 100
POWER_STEP = 1
DEFAULT_POWER = 55

WIND_MIN = -10
WIND_MAX = 10

EXPLOSION_RADIUS = 26
EXPLOSION_FRAMES = 24
MAX_SHELL_DAMAGE = 45

LASER_DAMAGE = 25
LASER_FRAMES = 14

AIM_PREVIEW_STEPS = 60
AIM_PREVIEW_DOT_STEP = 4

SHAKE_MAX = 5

PROJECTILE_COLOR = (255, 240, 180)
BOOM_OUTER = (240, 118, 62)
BOOM_MID = (255, 190, 90)
BOOM_CORE = (255, 245, 210)
LASER_COLOR = (255, 96, 130)
