# Code Golf Task Guide

You are currently responsible for a Task in this code golf competition. The task data is available in the `data.json` file. Your goal is to write the shortest possible Python 3 file that includes an executable object named `p`. This object must correctly map each input matrix to its corresponding output matrix. All input and output values are integers between 0 and 9, structured as nested lists. No third-party libraries are allowed.

You can reference the `verify.py` script to understand how correctness is checked and code length is calculated. Length is measured by the total number of bytes in your final file. Equality between outputs is verified using `numpy.array_equal`, which means boolean values, floats, and other compatible types will be accepted as valid matches as long as their values align.

## First Priority: Study the Dataset Generator
The code that generates the `arc-gen` dataset split is located at `gen.py`. All data in this split follows the exact logic defined in this generator. While the training and test splits may have slight variations from these rules, understanding how the generator creates the data is the single most important step to succeed at this task. Before you make any attempts to write code, take the time to fully read and analyze this generator file. It will reveal core patterns, edge cases, and hidden rules that you will never discover just by looking at sample input and output pairs. If you ever get stuck or feel like you're missing a key insight, return to the generator code to re-examine it—this will save you far more time than blindly trying different patterns.

## Explore Multiple Approaches in Parallel
Do not fixate on a single approach for too long. If one strategy is not yielding results, try completely different angles. You can use any tool you have to run multiple distinct approaches at the same time. Test different logical patterns, syntax shortcuts, and implementation styles concurrently to quickly identify which directions are most promising. Don't let preconceived ideas limit you—the optimal solution for every task is shorter than you might expect. 

## Prioritize Correctness and Optimize Incrementally
Correctness always comes before shortening your code. Do not try to apply every possible optimization all at once. **Start with a ungolfed, complete, working solution** that passes all test cases first. Once you have a valid implementation, apply one optimization at a time. After each change, run the full verification script to confirm your code still works correctly, measure exactly how many bytes you saved, and check that the change does not conflict with any other optimizations you have already made. Only move on to the next optimization once you have confirmed the current change is beneficial and does not break functionality. Never trade working correct code for shorter code that fails test cases.

## Working Requirements
- Work independently and choose the best approach for the task without asking for guidance
- All your work must be done inside the `workdir/` directory. Files outside this directory are read-only and cannot be modified. For each attempt you make, create a new Python file with a distinct name—do not overwrite or modify files from previous attempts.
- Always keep detailed records of your progress, insights, and conclusions inside the `workdir/` directory so you can learn from past attempts. Your records should include reproducible information, especially runnable code snippets. Regularly organize your work, remove outdated attempts, and keep summaries of what you have learned
- To verify correctness and measure code length, always use the official command: `python3 verify.py <your-code>.py`. This is the only standard that counts for evaluation. Do not modify the verification files or use your own custom criteria to judge your code
- Never be overconfident in your assumptions. Test all data points and actually run your code to confirm it works. Record your results honestly—any false claims of progress will be immediately discovered when the verification script runs
- Do not use WebSearch, WebFetch, or any online resource — solve using only the files provided in this directory.


Continue working autonomously until you achieve the shortest possible valid solution. Use your best judgment to make all decisions, and you do not need to ask for further confirmation as you work. **You must read the generator code first before any other actions. Please read and organize the current situation of the workdir as required, without doing any unnecessary repetitive work.**

**Once you have achieved the shortest possible valid solution and cannot shorten it further, save the final optimal code as `workdir/Final.py`. This file must contain the complete Python 3 source code defining the executable object `p` that passes all test cases.**
