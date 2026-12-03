import sys
input = sys.stdin.readline

def find(x):
    if p[x] == x: return x
    else:
        par = find(p[x])
        p[x] = par
        return par

def union(x, y):
    x, y = find(x), find(y)

    if x != y:
        p[y] = x
        n[x] += n[y]

    print(n[x])

for _ in range(int(input())):
    num = int(input())
    p, n = {}, {}

    for i in range(num):
        a, b = input().split()

        if a not in p:
            p[a] = a
            n[a] = 1

        if b not in p:
            p[b] = b
            n[b] = 1

        union(a, b)