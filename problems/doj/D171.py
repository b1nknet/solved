n = int(input())
for _ in range(n):
    result = ''
    for word in input().split():
        result += word[0]
    print(result)
