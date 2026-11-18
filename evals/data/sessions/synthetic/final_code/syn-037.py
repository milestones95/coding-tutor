class Solution:
    def lengthLongestPath(self, input: str) -> int:
        stack = [0]
        deepest = -1
        best = 0
        for line in input.split("\n"):
            depth = line.count("\t")
            name = line.lstrip("\t")
            while len(stack) > depth + 1:
                stack.pop()
            length = stack[-1] + len(name) + 1
            if "." in name:
                if depth > deepest:
                    deepest = depth
                    best = length - 1
                elif depth == deepest:
                    best = max(best, length - 1)
            else:
                stack.append(length)
        return best
