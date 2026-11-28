x = []
now = 0
for _ in range(10):
    a, b = map(int, input().split())
    now = now - a + b
    x.append(now)

print(max(x))