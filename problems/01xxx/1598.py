a = { "n": 0, "x": 0, "y": 0 }
b = { "n": 0, "x": 0, "y": 0 }

a["n"], b["n"] = map(int, input().split())

for k in [a, b]:
    n = k["n"]
    k["x"] = (n - 1) // 4 + 1
    k["y"] = n % 4 if n % 4 != 0 else 4

print(abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]))