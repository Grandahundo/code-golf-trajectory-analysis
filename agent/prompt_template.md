# Code Golf Task Guide

You are currently responsible for Task {{TASK_ID}} in this code golf competition. The task data is shown below. Your goal is to write the shortest possible Python 3 program that includes an executable object named `p`. This object must correctly map each input matrix to its corresponding output matrix. All input and output values are integers between 0 and 9, structured as nested lists. No third-party libraries are allowed.

You have {{MAX_ROUNDS}} rounds to submit code. Each round, submit a complete Python program in a ```python block. The judge will evaluate your submission against hidden test cases and report the result. Length is measured by the total number of bytes in your program. Equality between outputs is verified using `numpy.array_equal`, which means boolean values, floats, and other compatible types will be accepted as valid matches as long as their values align.

## First Priority: Study the Dataset Generator
The code that generates the `arc-gen` dataset split is the generator shown below. All data in this split follows the exact logic defined in this generator. While the training and test splits may have slight variations from these rules, understanding how the generator creates the data is the single most important step to succeed at this task. Before you make any attempts to write code, take the time to fully read and analyze this generator. It will reveal core patterns, edge cases, and hidden rules that you will never discover just by looking at sample input and output pairs. If you ever get stuck or feel like you're missing a key insight, return to the generator code to re-examine it—this will save you far more time than blindly trying different patterns.

## Explore Multiple Approaches in Parallel
Do not fixate on a single approach for too long. If one strategy is not yielding results, try completely different angles. Test different logical patterns, syntax shortcuts, and implementation styles to quickly identify which directions are most promising. Don't let preconceived ideas limit you—the optimal solution for every task is shorter than you might expect.

## Prioritize Correctness and Optimize Incrementally
Correctness always comes before shortening your code. Do not try to apply every possible optimization all at once. **Start with a ungolfed, complete, working solution** that passes all test cases first. Once you have a valid implementation, apply one optimization at a time. After each change, submit to confirm your code still works correctly, measure exactly how many bytes you saved, and check that the change does not conflict with any other optimizations you have already made. Only move on to the next optimization once you have confirmed the current change is beneficial and does not break functionality. Never trade working correct code for shorter code that fails test cases.

## Working Requirements
- Work independently and choose the best approach for the task without asking for guidance
- Each round, submit a complete Python program in a ```python code block. Only the last python block in your reply is judged.
- Always reflect on the judge's feedback and learn from past attempts. If a submission fails, study the error message or failing example carefully before writing your next attempt.
- The judge's result is the only standard that counts for evaluation. Do not use your own custom criteria to judge your code.
- Never be overconfident in your assumptions. Test your reasoning against the training examples and actually verify that your mental model matches all shown input-output pairs. Record your reasoning honestly—any false claims of progress will be immediately discovered when the judge runs.
- Do not use WebSearch, WebFetch, or any online resource — solve using only the information provided in this prompt.

Continue working autonomously until you achieve the shortest possible valid solution. Use your best judgment to make all decisions, and you do not need to ask for further confirmation as you work. **You must read the generator code first before any other actions. Study the training examples carefully, without doing any unnecessary repetitive work.**

**Once you have achieved the shortest possible valid solution and cannot shorten it further, submit your final optimal code. This must contain the complete Python 3 source code defining the executable object `p` that passes all test cases.**

---

## Task {{TASK_ID}}

### Generator (gen.py)
```python
{{GEN_PY_SOURCE}}
```

### Training Examples
{{TRAIN_EXAMPLES}}

Read the generator, then submit your first working solution.
