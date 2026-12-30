"""Dimensions of the station, in metres. Origin: on the floor at the open side of the table. x runs into the station, y along the belt, z up."""
import math

TABLE_Z = .760                        # top of the table
BELT_Z = .758                         # top of the belts: 2 mm lower, so that an item slid off the table does not catch
TABLE_X, TABLE_Y = (.24, .65), (-.64, -.19)  # the belt starts where the table ends; deep enough that a pile does not hang over the belt and get dragged off
BELT_X = TABLE_X                      # as wide as the table, so that an item slid along either side meets no edge
BELT_V = .75                          # m/s, along +y
LOOP = 1 / 15                         # s, one simulation loop: the rendering step in the machine config
READER_Y, GAP = .81, .020             # the reader looks up through the gap between the two belts
BELT1_Y = (TABLE_Y[1] + .003, READER_Y - GAP / 2)
BELT2_Y = (READER_Y + GAP / 2, 3.30)
THICK = .060                          # least thickness of everything that items land on

SLOPE = math.radians(30.)             # the chute comes down in +y and ends at the table
CHUTE_X, CHUTE_LEN = TABLE_X, 1.30
CHUTE_WALL, CHUTE_MOUTH = .25, .10    # height of the side walls; they end this far before the chute's foot
FOOT = (sum(CHUTE_X) / 2, TABLE_Y[0], TABLE_Z + .002)

BIN = dict(x=(.16, .75), y=(3.34, 3.94), floor=.30, top=.66)  # inside of the bin under the end of the second belt

CHUTE_EYE_S, READER_EYE_H, CHUTE_EYE_H = .42, .004, .004  # photo-eyes: distance up the slope; heights of the beams above belt and chute


def on_chute(s, h=0., x=None):
    """The point s up the slope from the chute's foot and h above its surface."""
    c, k = math.cos(SLOPE), math.sin(SLOPE); return (FOOT[0] if x is None else x, FOOT[1] - s * c + h * k, FOOT[2] + s * k + h * c)


def up_slope(p):
    """The opposite: (distance up the slope, height above the chute's surface) of a point."""
    c, k = math.cos(SLOPE), math.sin(SLOPE); y, z = p[1] - FOOT[1], p[2] - FOOT[2]; return -y * c + z * k, y * k + z * c
