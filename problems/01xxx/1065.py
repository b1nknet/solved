n = int(input())

ans = 0
for i in range(1, n+1):
    nl = list(map(int, str(i)))
    if i < 100:
        ans += 1
    elif nl[0]-nl[1] == nl[1]-nl[2]:
        ans += 1
print(ans)