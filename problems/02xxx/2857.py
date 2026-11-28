x = []
for i in range(5):
    if "FBI" in input():
        x.append(str(i + 1))

if len(x) == 0:
    print("HE GOT AWAY!")
else:
    print(" ".join(x))