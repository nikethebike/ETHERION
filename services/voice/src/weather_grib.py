"""Decode GFS in a short-lived process, isolating the native ecCodes runtime."""
import sys


def wind_bytes(messages):
    import eccodes as ec
    import numpy as np

    components = []
    for msg, name in zip(messages, ("10u", "10v")):
        handle = ec.codes_new_from_message(msg)
        try:
            if (ec.codes_get(handle, "shortName") != name or ec.codes_get(handle, "Ni") != 360
                    or ec.codes_get(handle, "Nj") != 181 or ec.codes_get(handle, "jScansPositively")):
                raise ValueError("Unexpected GFS grid")
            components.append(ec.codes_get_values(handle))
        finally:
            ec.codes_release(handle)
    # Row-major from 90 N, longitude 0 eastwards. Interleaved m/s.
    return np.column_stack(components).astype("<f4").tobytes()


def scalar_bytes(data, kind):
    import eccodes as ec
    import numpy as np
    handle = ec.codes_new_from_message(data)
    try:
        if (ec.codes_get(handle, "Ni") != 360 or ec.codes_get(handle, "Nj") != 181
                or ec.codes_get(handle, "jScansPositively") or ec.codes_get(handle, "stepType") != "instant"):
            raise ValueError("Unexpected GFS field")
        values = ec.codes_get_values(handle)
        if kind == "temperature":
            values -= 273.15
        elif kind == "pressure":
            values /= 100
        elif kind == "rain":
            values *= 3600
        return np.asarray(values, dtype="<f4").tobytes()
    finally:
        ec.codes_release(handle)


if __name__ == "__main__":
    data = sys.stdin.buffer.read()
    field = sys.argv[1]
    if field == "wind":
        split = int(sys.argv[2])
        result = wind_bytes((data[:split], data[split:]))
    else:
        result = scalar_bytes(data, field)
    sys.stdout.buffer.write(result)
