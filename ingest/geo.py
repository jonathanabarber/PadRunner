"""Datum conversion: NAD27 (what the RRC publishes) -> WGS84 (what phones/GPS/Google use).

Uses the standard Molodensky transform with the NAD27 CONUS mean shift
(dX=-8, dY=+160, dZ=+176 m). Typical accuracy is a few metres, which is far
better than leaving the coordinates in NAD27 (off by roughly 30-60 m in West Texas).
"""
import math

# Clarke 1866 (NAD27)
_A1 = 6378206.4
_F1 = 1 / 294.9786982
# WGS84
_A2 = 6378137.0
_F2 = 1 / 298.257223563
_DX, _DY, _DZ = -8.0, 160.0, 176.0


def nad27_to_wgs84(lat, lon, h=0.0):
    phi, lam = math.radians(lat), math.radians(lon)
    da, df = _A2 - _A1, _F2 - _F1
    a, f = _A1, _F1
    e2 = 2 * f - f * f
    sphi, cphi = math.sin(phi), math.cos(phi)
    slam, clam = math.sin(lam), math.cos(lam)
    rn = a / math.sqrt(1 - e2 * sphi ** 2)                 # prime vertical radius
    rm = a * (1 - e2) / (1 - e2 * sphi ** 2) ** 1.5         # meridian radius
    b_a = 1 - f
    dphi = (-_DX * sphi * clam - _DY * sphi * slam + _DZ * cphi
            + da * (rn * e2 * sphi * cphi) / a
            + df * (rm / b_a + rn * b_a) * sphi * cphi) / (rm + h)
    dlam = (-_DX * slam + _DY * clam) / ((rn + h) * cphi)
    return lat + math.degrees(dphi), lon + math.degrees(dlam)
