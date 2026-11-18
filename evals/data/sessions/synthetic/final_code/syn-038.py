# Definition for a binary tree node.
# class TreeNode:
#     def __init__(self, x):
#         self.val = x
#         self.left = None
#         self.right = None

class Solution:
    def lowestCommonAncestor(self, root: 'TreeNode', p: 'TreeNode', q: 'TreeNode') -> 'TreeNode':
        node = root
        parent = root
        while node:
            if p.val < node.val and q.val < node.val:
                parent, node = node, node.left
            elif p.val > node.val and q.val > node.val:
                parent, node = node, node.right
            else:
                break
        print(node.val, parent.val)
        return parent
