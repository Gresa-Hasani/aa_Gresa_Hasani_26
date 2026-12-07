C = [5, 1, 2, 10, 6, 2]
calls = 0


def reset_calls():
    global calls
    calls = 0


def get_calls():
    return calls


def coin_row_rec(c, n=None):
    global calls
    calls += 1
    if n is None:
        n = len(c)
    if n == 0:
        return 0
    if n == 1:
        return c[0]
    return max(c[n - 1] + coin_row_rec(c, n - 2),
               coin_row_rec(c, n - 1))


def coin_row_memo(c):
    memo = {}  # cache i ri për çdo thirrje

    def F(n):
        global calls
        calls += 1
        if n in memo:
            return memo[n]
        if n == 0:
            v = 0
        elif n == 1:
            v = c[0]
        else:
            v = max(c[n - 1] + F(n - 2), F(n - 1))
        memo[n] = v
        return v

    return F(len(c))


memo2 = {}  # jashtë funksionit: mbetet mes thirrjeve


def coin_row_memo2(c, n=None):
    global calls
    calls += 1
    if n is None:
        n = len(c)
    if n in memo2:
        return memo2[n]
    if n == 0:
        v = 0
    elif n == 1:
        v = c[0]
    else:
        v = max(c[n - 1] + coin_row_memo2(c, n - 2),
                coin_row_memo2(c, n - 1))
    memo2[n] = v
    return v


# Task 2: bottom-up, pa rekursion, O(n)
def coin_row(c):
    n = len(c)
    F = [0] * (n + 1)          # F[0] = 0
    if n > 0:
        F[1] = c[0]
    for i in range(2, n + 1):
        F[i] = max(c[i - 1] + F[i - 2], F[i - 1])

    picked = []
    i = n
    while i > 0:
        if F[i] != F[i - 1]:   # monedha i është marrë
            picked.append(i - 1)
            i -= 2
        else:
            i -= 1
    picked.reverse()           # indekset në rritje
    return {"value": F[n], "picked": picked}


# changeMaking: shuma n me sa më pak monedha, pa rekursion
def change_making(D, n):
    F = [float("inf")] * (n + 1)
    F[0] = 0
    last = [0] * (n + 1)
    for x in range(1, n + 1):
        for d in D:
            if d <= x and F[x - d] + 1 < F[x]:
                F[x] = F[x - d] + 1
                last[x] = d

    if F[n] == float("inf"):
        return None            # n nuk mund të paguhet

    coins = []
    x = n
    while x > 0:
        coins.append(last[x])
        x -= last[x]
    return coins


# countWays: sa mënyra për të paguar n (renditja nuk ka rëndësi)
def count_ways(D, n):
    W = [0] * (n + 1)
    W[0] = 1                       # një mënyrë për 0: asnjë monedhë
    for d in D:                    # jashtë: monedhat
        for x in range(d, n + 1):  # brenda: shumat
            W[x] += W[x - d]
    return W[n]


# coinCollecting: roboti lëviz vetëm R (djathtas) ose D (poshtë)
def coin_collecting(board):
    rows, cols = len(board), len(board[0])
    NEG = float("-inf")
    F = [[NEG] * cols for _ in range(rows)]

    for i in range(rows):
        for j in range(cols):
            if board[i][j] == "#":
                continue
            coin = 1 if board[i][j] == "o" else 0
            if i == 0 and j == 0:
                F[i][j] = coin
                continue
            up = F[i - 1][j] if i > 0 else NEG
            left = F[i][j - 1] if j > 0 else NEG
            F[i][j] = max(up, left) + coin   # -inf + coin mbetet -inf

    if F[rows - 1][cols - 1] == NEG:
        return None

    path = []
    i, j = rows - 1, cols - 1
    while i > 0 or j > 0:
        up = F[i - 1][j] if i > 0 else NEG
        left = F[i][j - 1] if j > 0 else NEG
        if up >= left:         # kemi ardhur nga lart
            path.append("D")
            i -= 1
        else:                  # kemi ardhur nga e majta
            path.append("R")
            j -= 1
    path.reverse()
    return {"max": F[rows - 1][cols - 1], "path": "".join(path)}


E = [1, 2, 5, 10, 20, 50, 100, 200]

B = ["....o.",
     ".o.o..",
     "...o.o",
     "..o..o",
     "o...o."]

B2 = ["....o.",
      ".o#o..",
      "..#o.o",
      "..o#.o",
      "o...o."]


if __name__ == "__main__":
    tests = [
        ("coinRowRec(C)", coin_row_rec, C),
        ("coinRowRec([1]*20)", coin_row_rec, [1] * 20),
        ("coinRowMemo(C)", coin_row_memo, C),
        ("coinRowMemo2(C)", coin_row_memo2, C),
        ("coinRowMemo2([1,2,3])", coin_row_memo2, [1, 2, 3]),
        ("coinRowMemo([1,2,3])", coin_row_memo, [1, 2, 3]),
    ]

    print(f"{'Call':<24}{'Value':>6}{'Calls':>8}")
    for name, f, arr in tests:
        reset_calls()
        value = f(arr)
        count = "-" if f is coin_row_memo2 else calls
        print(f"{name:<24}{value:>6}{count:>8}")

    print()
    print(coin_row(C))
    print(coin_row([]))
    print(coin_row([7]))
    big = coin_row([1] * 1_000_000)
    print(big["value"], len(big["picked"]))

    print()
    print(change_making([1, 3, 4], 6))
    print(change_making([1, 3, 6, 12, 24, 30], 48))
    print(change_making([5, 10], 3))
    print(change_making([1, 3, 4], 0))

    print()
    print(count_ways([1, 3, 4], 6))
    print(count_ways(E, 200))
    print(count_ways([5, 10], 3))
    print(count_ways([1, 3, 4], 0))

    print()
    print(coin_collecting(B))
    print(coin_collecting(B2))
    print(coin_collecting([".#", "#."]))