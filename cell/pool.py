"""Where the items wait: on the floor behind the back wall, out of every camera's view."""
COLUMNS, PITCH, X0, Y0 = 8, .40, 3.6, -1.6


def park(i, thickness):
    """Resting place of item number i: middle of the item, label up."""
    return round(X0 + (i // COLUMNS) * PITCH, 3), round(Y0 + (i % COLUMNS) * PITCH, 3), round(thickness / 2 + .0005, 4)
