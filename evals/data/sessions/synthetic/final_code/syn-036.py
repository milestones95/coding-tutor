class Solution:
    def largestTriangleArea(self, points: List[List[int]]) -> float:
        def dist2(a, b):
            return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2

        def area(a, b, c):
            return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2

        n = len(points)
        a, b = points[0], points[1]
        for i in range(n):
            for j in range(i + 1, n):
                if dist2(points[i], points[j]) > dist2(a, b):
                    a, b = points[i], points[j]
        return max(area(a, b, c) for c in points)
