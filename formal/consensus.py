# SPDX-License-Identifier: MIT
"""Check the classifier envelope, merge detector and sticky packet history."""

from resync import checks, prove


def envelope():
    # Opposite rounding and skew extrema cover every point in each class.
    n = 0
    for true in range(24, 91):
        for low in range(true - 3, true + 4):
            for bit, (lo, hi) in enumerate(((30, 80), (90, 180))):
                for high in range((true*lo+50)//100-1, (true*hi+50)//100+2):
                    q = min(31, high * 18 // max(27, low))
                    assert 6 <= high <= 163 and 21 <= low <= 93
                    assert (high >= 21 and q >= 13) if bit else q <= 16
                    assert high <= 2*max(27, low)+1
                    n += 1
    print(n, "timing cases checked")


if __name__ == "__main__":
    envelope()
    checks.clear()
    checks["consensus"] = {
        "reset": "-seq 2 -set-at 1 clear 1 -prove-skip 1 -prove reset_ok 1",
        "floor": "-seq 2 -set-at 1 bounds 1 -prove-skip 1 -prove bounds 1",
        "lock": "-seq 2 -set-at 1 clear 0 -set-at 1 live 1 -prove-skip 1 -prove frozen 1",
        "wake": "-seq 2 -set-at 1 wake 1 -prove-skip 1 -prove fresh 1",
        "merge": "-seq 1 -prove caught 1",
        "short": "-seq 1 -prove no_short_error 1",
        "long": "-seq 1 -prove no_long_error 1",
        "remember": "-seq 2 -set-at 1 uncertain 1 -set-at 1 wake 0 -set-at 1 clear 0 -prove-skip 1 -prove remembered 1",
        "retain": "-seq 2 -set-at 1 remembered 1 -set-at 1 wake 0 -set-at 1 clear 0 -prove-skip 1 -prove remembered 1",
        "trailer": "-seq 1 -prove no_trailer 1",
        "class": "-seq 1 -prove no_guess 1",
        "breach": "-seq 1 -prove safe_hold 1",
    }
    prove()
