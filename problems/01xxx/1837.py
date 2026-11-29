p, k = map(int, input().split())
x = 0

for i in range(2, k):
    if p % i == 0:
        x = i
        break

print("GOOD" if x == 0 else f"BAD {x}")