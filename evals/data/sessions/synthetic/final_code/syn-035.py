class Solution:
    def mincostTickets(self, days: List[int], costs: List[int]) -> int:
        covered = [False] * 365
        lengths = [1, 7, 30]
        total = 0
        for i, d in enumerate(days):
            if covered[d]:
                continue
            best = None
            for cost, length in zip(costs, lengths):
                count = 0
                j = i
                while j < len(days) and days[j] < d + length:
                    count += 1
                    j += 1
                rate = cost / count
                if best is None or rate < best[0]:
                    best = (rate, cost, length)
            total += best[1]
            for x in range(d, d + best[2]):
                covered[x] = True
        return total
