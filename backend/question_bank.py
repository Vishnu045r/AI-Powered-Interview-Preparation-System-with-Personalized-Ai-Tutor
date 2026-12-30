"""
InterviewIQ Comprehensive Question Bank:
1. LeetCode / DSA Style Coding Challenges (with problem statement, examples, constraints, starter templates, test cases).
2. HR & Behavioral Question Bank (tailored to resume skills, projects, and role-fit).
3. Generic Technical & Domain Question Bank.
"""

from typing import Dict, List, Any, Optional

# ---------------------------------------------------------------------------
# Structured LeetCode / DSA Problem Bank
# ---------------------------------------------------------------------------
CODING_PROBLEM_BANK: List[Dict[str, Any]] = [
    {
        "id": "two-sum",
        "exec_spec": {'function_name': 'twoSum', 'kind': 'simple', 'tests': [{'args': [[2, 7, 11, 15], 9], 'expected': [0, 1]}, {'args': [[3, 2, 4], 6], 'expected': [1, 2]}]},
        "title": "Two Sum",
        "topic": "Arrays & Hash Table",
        "difficulty": "easy",
        "description": "Given an array of integers `nums` and an integer `target`, return indices of the two numbers such that they add up to `target`.\n\nYou may assume that each input would have exactly one solution, and you may not use the same element twice. You can return the answer in any order.",
        "examples": [
            {
                "input": "nums = [2, 7, 11, 15], target = 9",
                "output": "[0, 1]",
                "explanation": "Because nums[0] + nums[1] == 9, we return [0, 1]."
            },
            {
                "input": "nums = [3, 2, 4], target = 6",
                "output": "[1, 2]",
                "explanation": "Because nums[1] + nums[2] == 6, we return [1, 2]."
            }
        ],
        "constraints": [
            "2 <= nums.length <= 10^4",
            "-10^9 <= nums[i] <= 10^9",
            "-10^9 <= target <= 10^9",
            "Only one valid answer exists."
        ],
        "hints": [
            "A brute force approach checks all pairs in O(N^2) time.",
            "Can you use a Hash Map to check if the complement (target - num) exists in O(1) time?"
        ],
        "starter_templates": {
            "python": "def twoSum(nums: list[int], target: int) -> list[int]:\n    # Write your solution here\n    pass\n",
            "javascript": "function twoSum(nums, target) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int[] twoSum(int[] nums, int target) {\n        // Write your solution here\n        return new int[]{};\n    }\n}\n",
            "cpp": "#include <vector>\n#include <unordered_map>\n\nclass Solution {\npublic:\n    std::vector<int> twoSum(std::vector<int>& nums, int target) {\n        // Write your solution here\n        return {};\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[2, 7, 11, 15], 9", "expected": "[0, 1]"},
            {"input": "[3, 2, 4], 6", "expected": "[1, 2]"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(N)"}
    },
    {
        "id": "valid-palindrome",
        "exec_spec": {'function_name': 'isPalindrome', 'kind': 'simple', 'tests': [{'args': ['A man, a plan, a canal: Panama'], 'expected': True}, {'args': ['race a car'], 'expected': False}]},
        "title": "Valid Palindrome",
        "topic": "Two Pointers & Strings",
        "difficulty": "easy",
        "description": "A phrase is a palindrome if, after converting all uppercase letters into lowercase letters and removing all non-alphanumeric characters, it reads the same forward and backward. Alphanumeric characters include letters and numbers.\n\nGiven a string `s`, return `true` if it is a palindrome, or `false` otherwise.",
        "examples": [
            {
                "input": 's = "A man, a plan, a canal: Panama"',
                "output": "true",
                "explanation": '"amanaplanacanalpanama" is a palindrome.'
            },
            {
                "input": 's = "race a car"',
                "output": "false",
                "explanation": '"raceacar" is not a palindrome.'
            }
        ],
        "constraints": [
            "1 <= s.length <= 2 * 10^5",
            "`s` consists only of printable ASCII characters."
        ],
        "hints": [
            "Use two pointers: one starting at the beginning and one at the end.",
            "Skip non-alphanumeric characters and compare lowercase versions of characters."
        ],
        "starter_templates": {
            "python": "def isPalindrome(s: str) -> bool:\n    # Write your solution here\n    pass\n",
            "javascript": "function isPalindrome(s) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public boolean isPalindrome(String s) {\n        // Write your solution here\n        return false;\n    }\n}\n",
            "cpp": "#include <string>\n#include <cctype>\n\nclass Solution {\npublic:\n    bool isPalindrome(std::string s) {\n        // Write your solution here\n        return false;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": '"A man, a plan, a canal: Panama"', "expected": "true"},
            {"input": '"race a car"', "expected": "false"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(1)"}
    },
    {
        "id": "best-time-to-buy-sell-stock",
        "exec_spec": {'function_name': 'maxProfit', 'kind': 'simple', 'tests': [{'args': [[7, 1, 5, 3, 6, 4]], 'expected': 5}, {'args': [[7, 6, 4, 3, 1]], 'expected': 0}]},
        "title": "Best Time to Buy and Sell Stock",
        "topic": "Sliding Window / Dynamic Programming",
        "difficulty": "easy",
        "description": "You are given an array `prices` where `prices[i]` is the price of a given stock on the `i`-th day.\n\nYou want to maximize your profit by choosing a single day to buy one stock and choosing a different day in the future to sell that stock.\n\nReturn the maximum profit you can achieve from this transaction. If you cannot achieve any profit, return `0`.",
        "examples": [
            {
                "input": "prices = [7, 1, 5, 3, 6, 4]",
                "output": "5",
                "explanation": "Buy on day 2 (price = 1) and sell on day 5 (price = 6), profit = 6-1 = 5."
            },
            {
                "input": "prices = [7, 6, 4, 3, 1]",
                "output": "0",
                "explanation": "In this case, no transactions are done and the max profit = 0."
            }
        ],
        "constraints": [
            "1 <= prices.length <= 10^5",
            "0 <= prices[i] <= 10^4"
        ],
        "hints": [
            "Keep track of the minimum buying price seen so far as you iterate through the list.",
            "At each day, calculate the profit if you sold today (price - min_price) and update max_profit."
        ],
        "starter_templates": {
            "python": "def maxProfit(prices: list[int]) -> int:\n    # Write your solution here\n    pass\n",
            "javascript": "function maxProfit(prices) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int maxProfit(int[] prices) {\n        // Write your solution here\n        return 0;\n    }\n}\n",
            "cpp": "#include <vector>\n#include <algorithm>\n\nclass Solution {\npublic:\n    int maxProfit(std::vector<int>& prices) {\n        // Write your solution here\n        return 0;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[7, 1, 5, 3, 6, 4]", "expected": "5"},
            {"input": "[7, 6, 4, 3, 1]", "expected": "0"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(1)"}
    },
    {
        "id": "valid-parentheses",
        "exec_spec": {'function_name': 'isValid', 'kind': 'simple', 'tests': [{'args': ['()[]{}'], 'expected': True}, {'args': ['(]'], 'expected': False}]},
        "title": "Valid Parentheses",
        "topic": "Stack",
        "difficulty": "easy",
        "description": "Given a string `s` containing just the characters `'('`, `')'`, `'{'`, `'}'`, `'['` and `']'`, determine if the input string is valid.\n\nAn input string is valid if:\n1. Open brackets must be closed by the same type of brackets.\n2. Open brackets must be closed in the correct order.\n3. Every close bracket has a corresponding open bracket of the same type.",
        "examples": [
            {
                "input": 's = "()[]{}"',
                "output": "true",
                "explanation": "All opened brackets are closed with matching types in valid order."
            },
            {
                "input": 's = "(]"',
                "output": "false",
                "explanation": "Closing bracket does not match opening bracket type."
            }
        ],
        "constraints": [
            "1 <= s.length <= 10^4",
            "`s` consists of parentheses only '()[]{}'."
        ],
        "hints": [
            "Use a LIFO Stack to push opening brackets.",
            "When encountering a closing bracket, pop from the stack and verify that it matches."
        ],
        "starter_templates": {
            "python": "def isValid(s: str) -> bool:\n    # Write your solution here\n    pass\n",
            "javascript": "function isValid(s) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public boolean isValid(String s) {\n        // Write your solution here\n        return false;\n    }\n}\n",
            "cpp": "#include <string>\n#include <stack>\n\nclass Solution {\npublic:\n    bool isValid(std::string s) {\n        // Write your solution here\n        return false;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": '"()[]{}"', "expected": "true"},
            {"input": '"(]"', "expected": "false"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(N)"}
    },
    {
        "id": "reverse-linked-list",
        "exec_spec": {'function_name': 'reverseList', 'kind': 'linked_list', 'linked_list_arg_indices': [0], 'tests': [{'args': [[1, 2, 3, 4, 5]], 'expected': [5, 4, 3, 2, 1]}, {'args': [[1, 2]], 'expected': [2, 1]}]},
        "title": "Reverse Linked List",
        "topic": "Linked List",
        "difficulty": "easy",
        "description": "Given the `head` of a singly linked list, reverse the list, and return the reversed list.\n\nInput definition:\n`ListNode` with fields `val` and `next`.",
        "examples": [
            {
                "input": "head = [1, 2, 3, 4, 5]",
                "output": "[5, 4, 3, 2, 1]",
                "explanation": "The list links are reversed in place."
            },
            {
                "input": "head = [1, 2]",
                "output": "[2, 1]",
                "explanation": "Reversed two-element list."
            }
        ],
        "constraints": [
            "The number of nodes in the list is the range [0, 5000].",
            "-5000 <= Node.val <= 5000"
        ],
        "hints": [
            "Iterative approach: Maintain `prev = None` and `curr = head`. Change `curr.next` to `prev`.",
            "Advance `prev = curr` and `curr = next_temp`."
        ],
        "starter_templates": {
            "python": "# Definition for singly-linked list.\n# class ListNode:\n#     def __init__(self, val=0, next=None):\n#         self.val = val\n#         self.next = next\n\ndef reverseList(head):\n    # Write your solution here\n    pass\n",
            "javascript": "/**\n * Definition for singly-linked list.\n * function ListNode(val, next) { this.val = val; this.next = next; }\n */\nfunction reverseList(head) {\n    // Write your solution here\n    \n    return null;\n}\n",
            "java": "class Solution {\n    public ListNode reverseList(ListNode head) {\n        // Write your solution here\n        return null;\n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    ListNode* reverseList(ListNode* head) {\n        // Write your solution here\n        return nullptr;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[1, 2, 3, 4, 5]", "expected": "[5, 4, 3, 2, 1]"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(1)"}
    },
    {
        "id": "longest-substring-without-repeating-characters",
        "exec_spec": {'function_name': 'lengthOfLongestSubstring', 'kind': 'simple', 'tests': [{'args': ['abcabcbb'], 'expected': 3}, {'args': ['bbbbb'], 'expected': 1}, {'args': ['pwwkew'], 'expected': 3}]},
        "title": "Longest Substring Without Repeating Characters",
        "topic": "Sliding Window & Hash Set",
        "difficulty": "medium",
        "description": "Given a string `s`, find the length of the longest substring without repeating characters.",
        "examples": [
            {
                "input": 's = "abcabcbb"',
                "output": "3",
                "explanation": 'The answer is "abc", with the length of 3.'
            },
            {
                "input": 's = "bbbbb"',
                "output": "1",
                "explanation": 'The answer is "b", with the length of 1.'
            },
            {
                "input": 's = "pwwkew"',
                "output": "3",
                "explanation": 'The answer is "wke", with the length of 3.'
            }
        ],
        "constraints": [
            "0 <= s.length <= 5 * 10^4",
            "`s` consists of English letters, digits, symbols and spaces."
        ],
        "hints": [
            "Use a sliding window `[left, right]` with a Hash Set or Hash Map storing the most recent index of each character.",
            "When a duplicate is encountered at `right`, slide `left` past the previous occurrence."
        ],
        "starter_templates": {
            "python": "def lengthOfLongestSubstring(s: str) -> int:\n    # Write your solution here\n    pass\n",
            "javascript": "function lengthOfLongestSubstring(s) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int lengthOfLongestSubstring(String s) {\n        // Write your solution here\n        return 0;\n    }\n}\n",
            "cpp": "#include <string>\n#include <unordered_map>\n#include <algorithm>\n\nclass Solution {\npublic:\n    int lengthOfLongestSubstring(std::string s) {\n        // Write your solution here\n        return 0;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": '"abcabcbb"', "expected": "3"},
            {"input": '"pwwkew"', "expected": "3"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(min(N, M))"}
    },
    {
        "id": "container-with-most-water",
        "exec_spec": {'function_name': 'maxArea', 'kind': 'simple', 'tests': [{'args': [[1, 8, 6, 2, 5, 4, 8, 3, 7]], 'expected': 49}]},
        "title": "Container With Most Water",
        "topic": "Two Pointers",
        "difficulty": "medium",
        "description": "You are given an integer array `height` of length `n`. There are `n` vertical lines drawn such that the two endpoints of the `i`-th line are `(i, 0)` and `(i, height[i])`.\n\nFind two lines that together with the x-axis form a container, such that the container contains the most water.\n\nReturn the maximum amount of water a container can store.",
        "examples": [
            {
                "input": "height = [1, 8, 6, 2, 5, 4, 8, 3, 7]",
                "output": "49",
                "explanation": "The vertical lines are at indices 1 and 8 (heights 8 and 7). Area = min(8, 7) * (8 - 1) = 7 * 7 = 49."
            }
        ],
        "constraints": [
            "n == height.length",
            "2 <= n <= 10^5",
            "0 <= height[i] <= 10^4"
        ],
        "hints": [
            "Initialize two pointers: `left = 0` and `right = n - 1`.",
            "Area is determined by `min(height[left], height[right]) * (right - left)`.",
            "Always move the pointer pointing to the shorter line inward."
        ],
        "starter_templates": {
            "python": "def maxArea(height: list[int]) -> int:\n    # Write your solution here\n    pass\n",
            "javascript": "function maxArea(height) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int maxArea(int[] height) {\n        // Write your solution here\n        return 0;\n    }\n}\n",
            "cpp": "#include <vector>\n#include <algorithm>\n\nclass Solution {\npublic:\n    int maxArea(std::vector<int>& height) {\n        // Write your solution here\n        return 0;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[1, 8, 6, 2, 5, 4, 8, 3, 7]", "expected": "49"}
        ],
        "optimal_complexity": {"time": "O(N)", "space": "O(1)"}
    },
    {
        "id": "3sum",
        "exec_spec": {'function_name': 'threeSum', 'kind': 'simple', 'unordered_inner': True, 'tests': [{'args': [[-1, 0, 1, 2, -1, -4]], 'expected': [[-1, -1, 2], [-1, 0, 1]]}]},
        "title": "3Sum",
        "topic": "Two Pointers & Sorting",
        "difficulty": "medium",
        "description": "Given an integer array `nums`, return all the triplets `[nums[i], nums[j], nums[k]]` such that `i != j`, `i != k`, and `j != k`, and `nums[i] + nums[j] + nums[k] == 0`.\n\nNotice that the solution set must not contain duplicate triplets.",
        "examples": [
            {
                "input": "nums = [-1, 0, 1, 2, -1, -4]",
                "output": "[[-1, -1, 2], [-1, 0, 1]]",
                "explanation": "Distinct triplets adding up to 0."
            }
        ],
        "constraints": [
            "3 <= nums.length <= 3000",
            "-10^5 <= nums[i] <= 10^5"
        ],
        "hints": [
            "Sort the array first in O(N log N).",
            "Iterate `i` from 0 to N-1 and use two pointers (`left` and `right`) for the remaining two elements.",
            "Skip duplicates for `i`, `left`, and `right`."
        ],
        "starter_templates": {
            "python": "def threeSum(nums: list[int]) -> list[list[int]]:\n    # Write your solution here\n    pass\n",
            "javascript": "function threeSum(nums) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public List<List<Integer>> threeSum(int[] nums) {\n        // Write your solution here\n        return new ArrayList<>();\n    }\n}\n",
            "cpp": "#include <vector>\n#include <algorithm>\n\nclass Solution {\npublic:\n    std::vector<std::vector<int>> threeSum(std::vector<int>& nums) {\n        // Write your solution here\n        return {};\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[-1, 0, 1, 2, -1, -4]", "expected": "[[-1, -1, 2], [-1, 0, 1]]"}
        ],
        "optimal_complexity": {"time": "O(N^2)", "space": "O(1) extra"}
    },
    {
        "id": "coin-change",
        "exec_spec": {'function_name': 'coinChange', 'kind': 'simple', 'tests': [{'args': [[1, 2, 5], 11], 'expected': 3}, {'args': [[2], 3], 'expected': -1}]},
        "title": "Coin Change",
        "topic": "Dynamic Programming",
        "difficulty": "medium",
        "description": "You are given an integer array `coins` representing coins of different denominations and an integer `amount` representing a total amount of money.\n\nReturn the fewest number of coins that you need to make up that amount. If that amount of money cannot be made up by any combination of the coins, return `-1`.\n\nYou may assume that you have an infinite number of each kind of coin.",
        "examples": [
            {
                "input": "coins = [1, 2, 5], amount = 11",
                "output": "3",
                "explanation": "11 = 5 + 5 + 1"
            },
            {
                "input": "coins = [2], amount = 3",
                "output": "-1",
                "explanation": "Amount 3 cannot be made with denomination 2."
            }
        ],
        "constraints": [
            "1 <= coins.length <= 12",
            "1 <= coins[i] <= 2^31 - 1",
            "0 <= amount <= 10^4"
        ],
        "hints": [
            "Use bottom-up Dynamic Programming: `dp[i]` represents min coins for amount `i`.",
            "Transition: `dp[i] = min(dp[i], dp[i - coin] + 1)` for all `coin <= i`."
        ],
        "starter_templates": {
            "python": "def coinChange(coins: list[int], amount: int) -> int:\n    # Write your solution here\n    pass\n",
            "javascript": "function coinChange(coins, amount) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int coinChange(int[] coins, int amount) {\n        // Write your solution here\n        return -1;\n    }\n}\n",
            "cpp": "#include <vector>\n#include <algorithm>\n\nclass Solution {\npublic:\n    int coinChange(std::vector<int>& coins, int amount) {\n        // Write your solution here\n        return -1;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[1, 2, 5], 11", "expected": "3"},
            {"input": "[2], 3", "expected": "-1"}
        ],
        "optimal_complexity": {"time": "O(amount * coins.length)", "space": "O(amount)"}
    },
    {
        "id": "number-of-islands",
        "exec_spec": {'function_name': 'numIslands', 'kind': 'simple', 'tests': [{'args': [[list('11110'),list('11010'),list('11000'),list('00000')]], 'expected': 1}, {'args': [[['1', '1', '0'], ['1', '1', '0'], ['0', '0', '1']]], 'expected': 2}]},
        "title": "Number of Islands",
        "topic": "Graph & BFS/DFS",
        "difficulty": "medium",
        "description": "Given an `m x n` 2D binary grid `grid` which represents a map of `'1'`s (land) and `'0'`s (water), return the number of islands.\n\nAn island is surrounded by water and is formed by connecting adjacent lands horizontally or vertically. You may assume all four edges of the grid are all surrounded by water.",
        "examples": [
            {
                "input": 'grid = [\n  ["1","1","1","1","0"],\n  ["1","1","0","1","0"],\n  ["1","1","0","0","0"],\n  ["0","0","0","0","0"]\n]',
                "output": "1",
                "explanation": "All connected 1s form a single island."
            }
        ],
        "constraints": [
            "m == grid.length",
            "n == grid[i].length",
            "1 <= m, n <= 300",
            "grid[i][j] is '0' or '1'."
        ],
        "hints": [
            "Iterate over every cell. When you encounter '1', increment your island counter and trigger BFS or DFS to sink all connected '1's to '0'."
        ],
        "starter_templates": {
            "python": "def numIslands(grid: list[list[str]]) -> int:\n    # Write your solution here\n    pass\n",
            "javascript": "function numIslands(grid) {\n    // Write your solution here\n    \n}\n",
            "java": "class Solution {\n    public int numIslands(char[][] grid) {\n        // Write your solution here\n        return 0;\n    }\n}\n",
            "cpp": "#include <vector>\n\nclass Solution {\npublic:\n    int numIslands(std::vector<std::vector<char>>& grid) {\n        // Write your solution here\n        return 0;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": '[["1","1","0"],["1","1","0"],["0","0","1"]]', "expected": "2"}
        ],
        "optimal_complexity": {"time": "O(M * N)", "space": "O(M * N)"}
    },
    {
        "id": "lru-cache",
        "exec_spec": {'class_name': 'LRUCache', 'kind': 'class_ops', 'op_tests': [{'ops': ['LRUCache', 'put', 'put', 'get', 'put', 'get', 'put', 'get', 'get', 'get'], 'args': [[2], [1, 1], [2, 2], [1], [3, 3], [2], [4, 4], [1], [3], [4]], 'expected': [None, None, None, 1, None, -1, None, -1, 3, 4]}]},
        "title": "LRU Cache",
        "topic": "Design & Doubly Linked List + Hash Map",
        "difficulty": "hard",
        "description": "Design a data structure that follows the constraints of a Least Recently Used (LRU) cache.\n\nImplement the `LRUCache` class:\n- `LRUCache(int capacity)`: Initialize the LRU cache with positive size `capacity`.\n- `int get(int key)`: Return the value of the `key` if the key exists, otherwise return `-1`.\n- `void put(int key, int value)`: Update the value of the `key` if the `key` exists. Otherwise, add the `key-value` pair to the cache. If the number of keys exceeds the `capacity` from this operation, evict the least recently used key.\n\nThe functions `get` and `put` must each run in `O(1)` average time complexity.",
        "examples": [
            {
                "input": '["LRUCache", "put", "put", "get", "put", "get", "put", "get", "get", "get"]\n[[2], [1, 1], [2, 2], [1], [3, 3], [2], [4, 4], [1], [3], [4]]',
                "output": "[null, null, null, 1, null, -1, null, -1, 3, 4]",
                "explanation": "Operations sequence testing eviction of least recently used key."
            }
        ],
        "constraints": [
            "1 <= capacity <= 3000",
            "0 <= key <= 10^4",
            "0 <= value <= 10^5",
            "At most 2 * 10^5 calls will be made to get and put."
        ],
        "hints": [
            "Combine a Doubly Linked List (for O(1) removals and insertions at head/tail) with a Hash Map (for O(1) key-to-node lookups)."
        ],
        "starter_templates": {
            "python": "class LRUCache:\n    def __init__(self, capacity: int):\n        # Initialize cache\n        pass\n\n    def get(self, key: int) -> int:\n        # Return value or -1\n        pass\n\n    def put(self, key: int, value: int) -> None:\n        # Insert / update key and evict LRU if needed\n        pass\n",
            "javascript": "class LRUCache {\n    constructor(capacity) {\n        \n    }\n    get(key) {\n        \n    }\n    put(key, value) {\n        \n    }\n}\n",
            "java": "class LRUCache {\n    public LRUCache(int capacity) {\n        \n    }\n    public int get(int key) {\n        return -1;\n    }\n    public void put(int key, int value) {\n        \n    }\n}\n",
            "cpp": "class LRUCache {\npublic:\n    LRUCache(int capacity) {\n        \n    }\n    int get(int key) {\n        return -1;\n    }\n    void put(int key, int value) {\n        \n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "capacity=2, put(1,1), put(2,2), get(1)", "expected": "1"}
        ],
        "optimal_complexity": {"time": "O(1) per operation", "space": "O(capacity)"}
    },
    {
        "id": "merge-k-sorted-lists",
        "exec_spec": {'function_name': 'mergeKLists', 'kind': 'merge_k_linked_lists', 'tests': [{'args': [[[1, 4, 5], [1, 3, 4], [2, 6]]], 'expected': [1, 1, 2, 3, 4, 4, 5, 6]}]},
        "title": "Merge k Sorted Lists",
        "topic": "Heap / Priority Queue & Divide and Conquer",
        "difficulty": "hard",
        "description": "You are given an array of `k` linked-lists `lists`, each linked-list is sorted in ascending order.\n\nMerge all the linked-lists into one sorted linked-list and return it.",
        "examples": [
            {
                "input": "lists = [[1,4,5],[1,3,4],[2,6]]",
                "output": "[1,1,2,3,4,4,5,6]",
                "explanation": "The linked-lists are merged into one sorted list."
            }
        ],
        "constraints": [
            "k == lists.length",
            "0 <= k <= 10^4",
            "0 <= lists[i].length <= 500",
            "-10^4 <= lists[i][j] <= 10^4"
        ],
        "hints": [
            "Use a Min-Heap / Priority Queue to keep track of the smallest current head across all k lists.",
            "Alternatively, use Divide and Conquer to merge lists pairwise like Merge Sort."
        ],
        "starter_templates": {
            "python": "def mergeKLists(lists: list):\n    # Write your solution here\n    pass\n",
            "javascript": "function mergeKLists(lists) {\n    // Write your solution here\n    \n    return null;\n}\n",
            "java": "class Solution {\n    public ListNode mergeKLists(ListNode[] lists) {\n        // Write your solution here\n        return null;\n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    ListNode* mergeKLists(std::vector<ListNode*>& lists) {\n        // Write your solution here\n        return nullptr;\n    }\n};\n"
        },
        "sample_test_cases": [
            {"input": "[[1,4,5],[1,3,4],[2,6]]", "expected": "[1,1,2,3,4,4,5,6]"}
        ],
        "optimal_complexity": {"time": "O(N log k)", "space": "O(k)"}
    }
]


# ---------------------------------------------------------------------------
# HR & Behavioral Question Bank
# ---------------------------------------------------------------------------
HR_QUESTION_BANK: Dict[str, List[Dict[str, Any]]] = {
    "project_experience": [
        {
            "text": "Can you walk me through the most technically challenging project listed on your resume? What architecture choices did you make, and why?",
            "topic": "Project Architecture & Decision Making",
            "evaluation_focus": "Technical depth, architecture rationale, and problem articulation."
        },
        {
            "text": "In your recent projects, how did you handle unexpected technical roadblocks, production bugs, or performance bottlenecks?",
            "topic": "Debugging & Resilience",
            "evaluation_focus": "Root cause analysis, debugging methodology, and persistence."
        },
        {
            "text": "Describe a scenario in one of your projects where you had to compromise on technical debt or features to meet a tight delivery deadline.",
            "topic": "Engineering Trade-offs",
            "evaluation_focus": "Prioritization, trade-off awareness, and pragmatic decision making."
        },
        {
            "text": "How did you ensure the scalability, testing, and security of the applications you developed in your portfolio?",
            "topic": "Quality & Scalability",
            "evaluation_focus": "Testing standards, security best practices, and scalability considerations."
        }
    ],
    "behavioral_star": [
        {
            "text": "Tell me about a time you had a disagreement with a team member or stakeholder on a technical approach. How did you handle it and what was the outcome?",
            "topic": "Conflict Resolution & Collaboration",
            "evaluation_focus": "Empathy, active listening, and constructive persuasion using data."
        },
        {
            "text": "Describe a project or task where you faced significant ambiguity with unclear requirements. How did you break it down and deliver results?",
            "topic": "Navigating Ambiguity",
            "evaluation_focus": "Initiative, requirement scoping, and stakeholder communication."
        },
        {
            "text": "Can you share an experience where a project or feature you worked on failed or did not meet expectations? What did you learn?",
            "topic": "Accountability & Growth Mindset",
            "evaluation_focus": "Ownership, self-reflection, and continuous learning."
        },
        {
            "text": "Tell me about a situation where you had to quickly learn a completely new technology, tool, or domain to complete a deliverable.",
            "topic": "Agility & Rapid Learning",
            "evaluation_focus": "Learning speed, resourcefulness, and adaptability."
        }
    ],
    "role_and_culture": [
        {
            "text": "Why are you interested in this specific job role, and what makes your background a strong fit for our engineering team?",
            "topic": "Role Motivation & Alignment",
            "evaluation_focus": "Genuine motivation, research, and clear value proposition."
        },
        {
            "text": "Where do you see your technical career progressing over the next 2-3 years, and what skills are you actively working to develop?",
            "topic": "Career Vision & Growth",
            "evaluation_focus": "Ambition, structured self-development goals, and career clarity."
        },
        {
            "text": "How do you stay up-to-date with emerging technologies, industry standards, and engineering best practices?",
            "topic": "Continuous Improvement",
            "evaluation_focus": "Curiosity, active reading, and experimentation."
        }
    ]
}


# ---------------------------------------------------------------------------
# Learning Resources Mapping
# ---------------------------------------------------------------------------
LEARNING_RESOURCES: Dict[str, List[str]] = {
    "programming": ["LeetCode 75 Curated Study Plan", "NeetCode Problem Roadmap", "Clean Code by Robert C. Martin"],
    "dsa": ["NeetCode 150 Algorithms Roadmap", "Cracking the Coding Interview", "GeeksforGeeks Advanced DSA"],
    "frontend": ["React.dev Official Guides & Patterns", "Next.js App Router Masterclass", "Tailwind CSS & Web Vitals"],
    "backend": ["Designing Data-Intensive Applications", "FastAPI / Spring Boot Official Guides", "PostgreSQL Query Optimization"],
    "database": ["Use The Index, Luke (Indexing Guide)", "Database Internals by Alex Petrov", "SQLZoo Interactive Drills"],
    "system_design": ["System Design Primer on GitHub", "Grokking Modern System Design", "ByteByteGo Architecture Case Studies"],
    "ai_ml": ["Deep Learning Specialization (Coursera)", "Hands-On ML with Scikit-Learn & PyTorch", "HuggingFace NLP Courses"],
    "data": ["StatQuest by Josh Starmer", "Mode Analytics SQL Tutorial", "Python for Data Analysis (O'Reilly)"],
    "cloud": ["AWS Certified Solutions Architect Labs", "Docker & Kubernetes Handbook", "Terraform Up & Running"],
    "devops": ["KodeKloud Hands-On Labs", "GitHub Actions CI/CD Mastery", "Prometheus & Grafana Monitoring Guide"],
    "security": ["OWASP Top 10 Security Checklist", "Web Application Hacker's Handbook"],
    "hr": ["STAR Method Behavioral Framework Guide", "Cracking the Tech Career & Behavioral Rounds", "InterviewIQ Behavioral Tips"],
    "general": ["InterviewBit Topic-Wise Practice", "Pramp Live Peer Interviews"]
}


# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def get_coding_problems(difficulty: str = "medium", count: int = 3, topic: Optional[str] = None) -> List[Dict[str, Any]]:
    """Selects coding problems matching difficulty and topic filter."""
    pool = CODING_PROBLEM_BANK
    if topic:
        pool = [p for p in pool if topic.lower() in p["topic"].lower()] or pool

    # Keep the selected difficulty even when the pool is short.
    matched = [p for p in pool if p["difficulty"] == difficulty]
    return matched[:count]


def get_hr_questions(count: int = 5, projects: Optional[List[Dict[str, Any]]] = None, skills: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Generates structured HR questions blending project deep-dive, STAR behavioral, and role fit."""
    selected = []

    # 1. Project-based question (tailored if project detected)
    if projects and len(projects) > 0:
        p_title = projects[0]["title"]
        selected.append({
            "text": f"In your project '{p_title}', what were the most significant engineering challenges you encountered, and what key architecture decisions did you make?",
            "topic": "Project Deep-Dive & Architecture",
            "stage": "hr"
        })
    else:
        selected.append({
            "text": HR_QUESTION_BANK["project_experience"][0]["text"],
            "topic": HR_QUESTION_BANK["project_experience"][0]["topic"],
            "stage": "hr"
        })

    # 2. Skill-specific HR question
    if skills and len(skills) > 0:
        top_skill = skills[0]
        selected.append({
            "text": f"Your resume highlights proficiency in {top_skill}. How have you leveraged {top_skill} in real-world scenarios to build scalable solutions or solve difficult technical bottlenecks?",
            "topic": f"Technical Application ({top_skill})",
            "stage": "hr"
        })
    else:
        selected.append({
            "text": HR_QUESTION_BANK["project_experience"][1]["text"],
            "topic": HR_QUESTION_BANK["project_experience"][1]["topic"],
            "stage": "hr"
        })

    # 3. Behavioral STAR question
    for q in HR_QUESTION_BANK["behavioral_star"]:
        if len(selected) >= count:
            break
        selected.append({
            "text": q["text"],
            "topic": q["topic"],
            "stage": "hr"
        })

    # 4. Role & Culture question
    for q in HR_QUESTION_BANK["role_and_culture"]:
        if len(selected) >= count:
            break
        selected.append({
            "text": q["text"],
            "topic": q["topic"],
            "stage": "hr"
        })

    return selected[:count]
