"""Read the 3D subset of the .cube format for the sRGB photo pipeline."""

from io import BytesIO

import numpy as np

MAX_CUBE_BYTES = 16 * 1024**2


def read_cube(data: bytes):
    size = None
    domain = {}
    rows = None
    count = 0
    for raw_line in BytesIO(data.removeprefix(b"\xef\xbb\xbf")):
        if len(raw_line) > 4096:
            raise ValueError("LUT lines must be 4096 bytes or shorter")
        line = raw_line.decode("utf-8").partition("#")[0].strip()
        if not line:
            continue
        key, *values = line.split()
        if key == "TITLE" and count == 0:
            continue
        if key == "LUT_3D_SIZE" and size is None and len(values) == 1:
            size = int(values[0])
            if not 2 <= size <= 65:
                raise ValueError("3D LUT size must be between 2 and 65")
            rows = np.empty((size**3, 3), np.float32)
        elif key in ("DOMAIN_MIN", "DOMAIN_MAX") and count == 0 and key not in domain:
            if len(values) != 3:
                raise ValueError("Expected three RGB values in the LUT domain")
            domain[key] = np.array([float(v) for v in values], dtype=np.float32)
        elif key in ("LUT_1D_SIZE", "LUT_1D_INPUT_RANGE"):
            raise ValueError("Choose a 3D .cube LUT without a 1D shaper")
        elif (
            key == "LUT_3D_INPUT_RANGE"
            and count == 0
            and not domain
            and len(values) == 2
        ):
            domain["DOMAIN_MIN"], domain["DOMAIN_MAX"] = (
                np.full(3, float(v), np.float32) for v in values
            )
        else:
            if rows is None or count >= len(rows) or len(values) != 2:
                raise ValueError("Unexpected .cube header or number of RGB rows")
            rgb = [float(v) for v in (key, *values)]
            if not all(0 <= v <= 1 for v in rgb):
                raise ValueError(
                    "Use a display-ready LUT with RGB output values between 0 and 1"
                )
            rows[count] = rgb
            count += 1
    if rows is None or count != len(rows):
        raise ValueError("The number of RGB rows does not match the 3D LUT size")
    low = domain.get("DOMAIN_MIN", np.zeros(3, np.float32))
    high = domain.get("DOMAIN_MAX", np.ones(3, np.float32))
    if not (np.all(low >= -16) and np.all(high <= 16) and np.all(high - low >= 1e-6)):
        raise ValueError("Invalid LUT input domain")
    # .cube increments red fastest. The interpolator indexes R, G, B.
    table = rows.reshape(size, size, size, 3).transpose(2, 1, 0, 3)
    return table, low, high
