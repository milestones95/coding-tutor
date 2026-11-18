class Solution:
    def medianSlidingWindow(self, nums: List[int], k: int) -> List[float]:
        window = sorted(nums[:k])
        res = []
        for i in range(k, len(nums) + 1):
            if k % 2:
                res.append(float(window[k // 2]))
            else:
                res.append(float((window[k // 2 - 1] + window[k // 2]) // 2))
            if i == len(nums):
                break
            window.pop(bisect.bisect_left(window, nums[i - k]))
            bisect.insort(window, nums[i])
        return res
