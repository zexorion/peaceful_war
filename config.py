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

# --- palette: sunset valley (matches menu_bg.png) ------------------------
SKY_TOP = (112, 102, 134)       # muted twilight lavender
SKY_MID = (176, 134, 146)       # dusty sunset rose
SKY_PEACH = (234, 158, 114)     # warm apricot peach
SKY_BOTTOM = (252, 204, 142)    # glowing horizon gold
STAR = (244, 188, 138)          # sunlit cloud highlight

MOON = (255, 234, 174)          # warm sunset sun core
MOON_RING = (248, 168, 98)      # sunset sun glow

TERRAIN_EDGE = (218, 184, 106)  # golden-olive sunlit meadow rim
TERRAIN_SOIL = (128, 118, 72)   # olive meadow topsoil band
TERRAIN_NEAR = (94, 86, 56)     # warm earthy hillside
TERRAIN_DEEP = (38, 34, 32)     # deep warm shadow loam
TERRAIN_SCORCH = (46, 36, 32)   # charred crater/laser rim

P1 = (74, 128, 182)             # player one (steel/sky blue)
P2 = (224, 96, 46)              # player two (terracotta sunset orange)
TRACK = (34, 32, 34)

INK = (250, 246, 238)
DIM = (205, 196, 192)
AIM = (255, 240, 198)

# --- gameplay tuning ------------------------------------------------------
GRAVITY = 0.18                  # px per frame^2
WIND_ACC = 0.004                # px per frame^2 per wind unit
POWER_SPEED = 0.085             # launch speed per power unit

TANK_P1_X = 118
TANK_P2_X = 522
TANK_START_HP = 100
TANK_BARREL_LEN = 15
TANK_TURRET_Y_OFFSET = 13
TANK_HIT_RADIUS = 11
TANK_MOVE_SPEED = 1.6
TANK_MAX_FUEL = 48

ANGLE_MIN = 0.0
ANGLE_MAX = 360.0
ANGLE_STEP = 1.8
DEFAULT_ANGLE_P1 = 45.0
DEFAULT_ANGLE_P2 = 135.0

POWER_MIN = 10
POWER_MAX = 100
POWER_STEP = 1
DEFAULT_POWER = 55

WIND_MIN = 0
WIND_MAX = 0

EXPLOSION_RADIUS = 26
EXPLOSION_FRAMES = 26
MAX_SHELL_DAMAGE = 45

ROCKET_RADIUS = 18
MAX_ROCKET_DAMAGE = 36

LASER_DAMAGE = 26
LASER_FRAMES = 16
LASER_CUT_RADIUS = 4
LASER_MAX_PIERCE_PX = 240

AIM_PREVIEW_STEPS = 16
AIM_PREVIEW_DOT_STEP = 3

SHAKE_MAX = 5

PROJECTILE_COLOR = (255, 240, 180)
ROCKET_COLOR = (255, 162, 82)
BOOM_OUTER = (240, 118, 62)
BOOM_MID = (255, 190, 90)
BOOM_CORE = (255, 248, 220)
LASER_COLOR = (255, 86, 126)
LASER_CORE = (255, 232, 240)
