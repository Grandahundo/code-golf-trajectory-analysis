# Mini-Golf: 20 Most Discriminating Tasks

Selected on 2026-07-24 from the 96-task benchmark based on discrimination analysis.

## Selection Criteria

Discrimination score = weighted combination of:
- **CV (35%)**: Coefficient of variation across AI trials — higher variance = better discriminator
- **AI/Human ratio fit (30%)**: How close the AI/human ratio is to ~1.8 (moderate difficulty, not too easy or impossible)
- **Human variance (20%)**: q50_best_ratio — tasks where humans vary more = more room for model differentiation
- **Trial count (15%)**: More existing data = more reliable estimate

## Selected Tasks

| # | Task | Difficulty | AI Best | Human Best | AI/Human | CV | Score |
|---|------|-----------|---------|------------|----------|-----|-------|
| 1 | task147 | 困难 | 133 | 72 | 1.85 | 0.448 | 0.748 |
| 2 | task283 | 困难 | 131 | 72 | 1.82 | 0.268 | 0.701 |
| 3 | task306 | 困难 | 126 | 63 | 2.00 | 0.376 | 0.667 |
| 4 | task168 | 中等 | 210 | 110 | 1.91 | 0.204 | 0.642 |
| 5 | task250 | 中等 | 162 | 95 | 1.71 | 0.108 | 0.610 |
| 6 | task259 | 中等 | 147 | 83 | 1.77 | 0.054 | 0.601 |
| 7 | task104 | 中等 | 147 | 84 | 1.75 | 0.106 | 0.599 |
| 8 | task381 | 中等 | 119 | 79 | 1.51 | 0.297 | 0.597 |
| 9 | task110 | 困难 | 212 | 83 | 2.55 | 0.299 | 0.595 |
| 10 | task145 | 中等 | 302 | 156 | 1.94 | 0.083 | 0.594 |
| 11 | task220 | 中等 | 137 | 82 | 1.67 | 0.071 | 0.592 |
| 12 | task120 | 中等 | 135 | 74 | 1.82 | 0.046 | 0.590 |
| 13 | task184 | 困难 | 175 | 91 | 1.92 | 0.030 | 0.583 |
| 14 | task112 | 中等 | 157 | 91 | 1.73 | 0.033 | 0.583 |
| 15 | task354 | 中等 | 129 | 91 | 1.42 | 0.282 | 0.579 |
| 16 | task384 | 中等 | 86 | 61 | 1.41 | 0.250 | 0.575 |
| 17 | task222 | 困难 | 221 | 93 | 2.38 | 0.157 | 0.573 |
| 18 | task272 | 困难 | 149 | 71 | 2.10 | 0.091 | 0.572 |
| 19 | task212 | 中等 | 176 | 88 | 2.00 | 0.043 | 0.571 |
| 20 | task132 | 困难 | 190 | 86 | 2.21 | 0.067 | 0.568 |

## Difficulty Distribution

- **困难 (Hard)**: 8 tasks
- **中等 (Medium)**: 12 tasks
- **简单 (Easy)**: 0 tasks *(easy tasks have near-zero discrimination — AI and humans both solve them easily)*

## Experiment Setup

- **Model**: deepseek-v4-pro
- **Seeds**: 3 per task
- **Rounds**: 30 per job
- **Total jobs**: 60
- **Workers**: 4 parallel
- **Output**: `agent/results/mini-golf/`
