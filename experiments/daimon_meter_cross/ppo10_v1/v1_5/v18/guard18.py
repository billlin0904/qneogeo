"""Visible guard contact. Host-order signed -1 is idle, never a new impact."""
def contact(previous,now):
    return 0<now<128 and (previous>=128 or now>previous)
