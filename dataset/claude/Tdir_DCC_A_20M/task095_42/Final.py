def p(g):
    n = len(g)
    o = [r[:] for r in g]

    # Find all green (3) positions
    G = [(r, c) for r in range(n) for c in range(n) if g[r][c]]
    if not G:
        return o

    # Determine magnify m
    m = 1
    for r, c in G:
        k = 1
        while c + k < n and g[r][c + k]:
            k += 1
        m = max(m, k)

    # Find top-left corners of m×m blocks
    seen = set()
    blocks = []
    for r in range(n):
        for c in range(n):
            if g[r][c] and (r, c) not in seen:
                blocks.append((r, c))
                for dr in range(m):
                    for dc in range(m):
                        seen.add((r + dr, c + dc))

    blocks.sort()
    used = set()

    for i, (r1, c1) in enumerate(blocks):
        if i in used:
            continue
        for j, (r2, c2) in enumerate(blocks):
            if j <= i or j in used:
                continue
            if r2 - r1 == m and abs(c2 - c1) == m:
                used.add(i)
                used.add(j)
                d = 1 if c1 < c2 else -1
                # Cyan above: (r1-m, c1+2*m*d)
                for dr in range(m):
                    for dc in range(m):
                        rr, cc = r1 - m + dr, c1 + 2 * m * d + dc
                        if 0 <= rr < n and 0 <= cc < n:
                            o[rr][cc] = 8
                        rr, cc = r2 + m + dr, c2 - 2 * m * d + dc
                        if 0 <= rr < n and 0 <= cc < n:
                            o[rr][cc] = 8
                break

    return o
