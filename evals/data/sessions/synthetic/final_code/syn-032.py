class Solution:
    def reorderLogFiles(self, logs: list[str]) -> list[str]:
        letters, digits = [], []
        for log in logs:
            ident, rest = log.split(" ", 1)
            if rest[0].isdigit():
                digits.append(log)
            else:
                letters.append((rest, {"id": ident, "log": log}))
        letters.sort()
        return [entry["log"] for _, entry in letters] + digits
