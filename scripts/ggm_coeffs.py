"""PROTOTYPE: GGM03S coefficients (de-normalised, NEPTUNE convention) up to degree N into a case."""
import json, math, sys
name, src, deg = sys.argv[1], sys.argv[2], int(sys.argv[3])
F = "/root/.cache/bsk_support_data/supportData/LocalGravData/GGM03S.txt"
def fac(l, m):
    k = 1 if m == 0 else 2
    return math.sqrt(math.factorial(l - m) * k * (2 * l + 1) / math.factorial(l + m))
co = []
for line in open(F).readlines()[1:]:
    p = [x.strip() for x in line.split(",")]
    l, m = int(p[0]), int(p[1])
    if 2 <= l <= deg:
        co.append([0, l, m, float(p[2]) * fac(l, m)])
        if m > 0:
            co.append([1, l, m, float(p[3]) * fac(l, m)])
c = json.load(open(f"/tmp/neptune-build/cases/{src}.json"))
c["coeffs"] = co
c["workdir"] = f"/tmp/neptune-build/work-{name}"
json.dump(c, open(f"/tmp/neptune-build/cases/{name}.json", "w"))
