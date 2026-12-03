for _ in range(int(input())):
    a, b = 0, 0
    for _ in range(int(input())):
        x, y = input().split()
        if x == "R":
            if y == "P": b += 1
            elif y == "S": a += 1
        elif x == "P":
            if y == "R": a += 1
            elif y == "S": b += 1
        else:
            if y == "R": b += 1
            elif y == "P": a += 1
    if a > b: print("Player 1")
    elif b > a: print("Player 2")
    else: print("TIE")