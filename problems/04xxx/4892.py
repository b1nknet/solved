i = 1
while True:
    a = int(input())
    if a == 0: break
    b = 3 * a
    if b % 2 == 0: c = b / 2
    else: c = (b + 1) / 2
    d = 3 * c
    e = d // 9

    print(f"{ i }. {'even' if b % 2 == 0 else 'odd'} { int(e) }")
    i += 1