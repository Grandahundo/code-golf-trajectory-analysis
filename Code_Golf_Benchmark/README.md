# Code Golf Benchmark — EvalScope Agent Bridge

基于 [EvalScope](https://github.com/modelscope/evalscope) 外部桥接模式的 Code Golf 竞赛评测框架。支持 **6 种 Agent CLI**，在 **Local / Docker** 两种环境下运行 **96 个 Code Golf 任务**，通过 Bridge Proxy 将任意 Agent CLI 的 API 调用透明转发到指定的后端模型，并自动记录完整的 Agentic Chain-of-Thought。

---

## 目录

- [快速开始](#快速开始)
- [项目架构](#项目架构)
- [运行模式](#运行模式)
- [文件结构](#文件结构)
- [命令行参数详解](#命令行参数详解)
- [数据集与任务](#数据集与任务)
- [Agent CLI 兼容性](#agent-cli-兼容性)
- [目标难度系统](#目标难度系统)
- [Token 预算系统](#token-预算系统)
- [CoT 思维链输出](#cot-思维链输出)
- [DeepSeek Thinking Mode](#deepseek-thinking-mode)
- [输出文件说明](#输出文件说明)
- [环境变量](#环境变量)
- [依赖](#依赖)

---

## 快速开始

### 1. 安装依赖

```bash
pip install evalscope>=1.9.1
pip install evalscope[sandbox]   # Docker 模式需要
pip install openpyxl numpy
```

### 2. 合并目标数据（一次性）

```bash
python merge_targets.py
```

### 3. 构建 Docker 镜像

```bash
docker build -f Dockerfile.agent -t code-golf-agent:latest .
```

### 4. 运行

```bash
# Docker 模式（推荐）— Codex + DeepSeek V4 + thinking mode
python run.py --mode docker --agent codex \
    --model deepseek-v4-pro \
    --api-url "https://api.deepseek.com" \
    --api-key "sk-your-key" \
    --budget 500000 --target-level hard --all

# Docker 模式 — Claude Code + Qwen
python run.py --mode docker --agent claude-code \
    --model qwen-plus --budget 100000 --limit 3

# Local 模式（需先构建 workspace）
python build_workspaces.py --target-level hard
python run.py --mode local --agent claude-code --limit 3
```

---

## 项目架构

```
┌──────────────────┐     ┌─────────────────┐     ┌──────────────────┐
│  Agent CLI        │────▶│  Bridge Proxy   │────▶│  后端模型          │
│  (claude-code /   │     │  (协议翻译)       │     │  (deepseek,       │
│   codex / gemini  │◀────│  Anthropic → OAI │◀────│   qwen, gpt...)   │
│   / hermes /      │     │  Responses → OAI │     └──────────────────┘
│   opencode /      │     │  Gemini → OAI    │
│   custom)         │     └─────────────────┘
└──────┬───────────┘
       │
       ▼
┌──────────────────────────────────────────────┐
│  Environment                                   │
│  --mode local  → 本地子进程                     │
│  --mode docker → Docker 容器隔离               │
└──────────────────────────────────────────────┘
```

Bridge Proxy 拦截 Agent CLI 的原生 API 调用，翻译为 OpenAI Chat Completions 格式，转发到任意兼容的后端模型。Agent CLI 本身不需要任何修改。

**运行流程**：
1. Bridge Proxy 启动本地 HTTP 服务器（随机端口）
2. Agent CLI 启动，其 API 端点被环境变量重定向到 Bridge
3. Agent 的每次 API 调用经过 Bridge → 翻译协议 → 调用后端模型 → 翻译回 Agent 协议
4. 完整交互过程被记录为 AgentTrace（`trace.json`）和对话转录（`messages.json`）
5. 任务结束后运行 `verify.py` 验证 Final.py 的正确性

---

## 运行模式

### Docker 模式（推荐）

每个任务在独立 Docker 容器中运行，提供完整的文件系统隔离。

```bash
python run.py --mode docker --agent claude-code --all
```

- 任务文件（gen.py、data.json、verify.py）通过 volume 挂载（只读）
- Agent 产出写入容器的 `workdir/`
- 任务完成后自动提取 Final.py 和 workdir 到宿主机
- 容器自动删除（`remove_on_exit: true`）
- 每个容器 4GB 内存 / 2 CPU 限制

### Local 模式

Agent 直接作为本地子进程运行，使用预构建的 workspace 目录。

```bash
python build_workspaces.py --target-level hard    # 一次性构建
python run.py --mode local --agent claude-code --limit 3
```

- 需要 Agent CLI 已安装在本地 PATH 中
- 无文件系统隔离（适合开发调试）
- Windows 上自动处理 PATHEXT 和环境变量兼容问题

---

## 文件结构

```
Day_ES2/
├── run.py                      # 统一运行入口（Local + Docker）
├── build_workspaces.py         # Local 模式 workspace 构建
├── custom_agent_runner.py      # 自定义 Agent Runner（注册到 EvalScope）
├── merge_targets.py            # 从 Excel 合并目标字符数到 JSONL
├── Dockerfile.agent            # Docker 镜像（预装 4 种 Agent CLI）
├── README.md                   # 本文件
├── requirements.txt            # pip 依赖
│
├── Start_test/
│   ├── code_golf_selected.jsonl       # 96 个任务的数据集
│   ├── benchmark_1_3_2_selection.xlsx # 选题表（含目标字符数）
│   ├── agent.md                # Agent 快速指南
│   ├── CLAUDE.md               # Agent 详细指令
│   ├── common.py               # 共享工具函数
│   ├── verify.py               # 验证脚本（gen.validate + arc-gen 双阶段验证）
│   ├── generator/task*.py      # 96 个任务生成器（定义变换逻辑）
│   └── tasks/task*.json        # 96 个任务数据（train/test/arc-gen）
│
└── <output_dir>/               # 运行输出目录（--output-dir 指定）
    ├── task001_256/
    │   ├── Final.py            # 最终代码
    │   ├── cot.txt             # Agentic 思维链（可读）
    │   ├── trace.json          # AgentTrace（结构化事件）
    │   ├── messages.json       # 完整对话转录
    │   └── agent_stdout.txt    # Agent 原始输出
    └── summary_*.json          # 汇总结果
```

---

## 命令行参数详解

### `run.py` — 核心运行参数

#### 环境与 Agent 选择

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--mode` | `{local,docker}` | **必需** | 运行环境。`local`=本地子进程，`docker`=容器隔离 |
| `--agent` | `{claude-code,codex,gemini-cli,hermes,opencode,custom}` | `claude-code` | Agent CLI 类型。不同 Agent 使用不同的原生 API 协议，Bridge 自动翻译 |
| `--agent-cmd` | `str` | — | （`--agent custom` 时必需）自定义 Agent 的二进制名称 |
| `--agent-args` | `str` | — | （可选）传递给自定义 Agent 的额外 CLI 参数 |
| `--agent-protocol` | `{openai,anthropic,gemini}` | `openai` | （可选）自定义 Agent 的 API 协议，决定 Bridge 注入的环境变量 |

#### 模型与 API

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--model` | `str` | `qwen-plus` | 后端模型名称。支持任意 OpenAI 兼容 API 的模型 |
| `--api-url` | `str` | DashScope URL | OpenAI 兼容 API 地址。DeepSeek: `https://api.deepseek.com` |
| `--api-key` | `str` | 环境变量 `EVALSCOPE_API_KEY` | API 密钥。也可通过环境变量传入 |
| `--max-tokens` | `int` | `32000` | 单次 API 调用的最大输出 token 数 |

#### 任务选择

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--all` | flag | — | 运行全部 96 个任务 |
| `--limit N` | `int` | — | 只运行前 N 个任务 |
| `--tasks` | `str` | — | 逗号分隔的指定任务 ID，如 `256,214,329` |
| `--difficulty` | `str` | — | 按任务难度筛选：`简单`/`中等`/`困难`（或 easy/medium/hard） |

#### 目标难度 — 控制验证标准

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--target-level` | `{easy,medium,hard}` | `hard` | 目标字符数难度。数据来源：人类选手成绩分布 |

三个级别的含义：

| Level | 数据来源 | Excel 列 | Task 256 示例 | 含义 |
|-------|---------|---------|-------------|------|
| `easy` | 50%分位数 (Q50) | K | ≤123 chars | 人类中位水平 |
| `medium` | 25%分位数 (Q25) | J | ≤105 chars | 人类上四分位 |
| `hard` | 最优解 (Best) | I | ≤93 chars | 人类最优 |

目标数据来自 `benchmark_1_3_2_selection.xlsx`，通过 `merge_targets.py` 合并到 JSONL 数据集。目标值会被注入到 Agent 的 prompt 中。

#### Token 预算 — 控制 API 消耗

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--budget` | `int` | `0` | 每任务 token 预算。`0`=不限，仅统计。设置后启用三层控制 |

预算机制：

```
1. Prompt 注入 — Agent 在任务开始时就被告知预算限制
2. Grace Turn — 预算耗尽时，第一次超额返回合成消息让 Agent 保存 Final.py
3. Hard Cutoff — 第二次超额时阻断 API 访问
4. Salvage — post_run_hook 从 workdir/ 扫描最短有效代码
```

每任务的 token 消耗和成本估算会显示在进度行和最终 summary 中。

#### 运行时控制

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--timeout` | `float` | `14400` (4h) | 每任务超时秒数 |
| `--parallel N` | `int` | `1` | 并发任务数。Docker 模式下注意宿主机资源 |
| `--image` | `str` | `code-golf-agent:latest` | Docker 镜像名 |
| `--output-dir` | `str` | `evalscope_outputs_<mode>` | 输出目录 |
| `--dry-run` | flag | — | 预览要执行的任务，不实际运行 |

### `build_workspaces.py` — Local 模式 workspace 构建

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--clean` | flag | — | 构建前清除已有 workspace |
| `--list N` | `int` | — | 只构建前 N 个 |
| `--tasks` | `str` | — | 逗号分隔的指定任务 ID |
| `--target-level` | `{easy,medium,hard}` | `hard` | 目标难度，注入每个 workspace 的 prompt |
| `--budget` | `int` | `0` | Token 预算，注入每个 workspace 的 prompt |

### `merge_targets.py` — 数据合并

```bash
python merge_targets.py            # 合并全部
python merge_targets.py --dry-run  # 预览
```

---

## 数据集与任务

### 数据来源

96 个 Code Golf 任务来自 ARC-AGI 竞赛。每个任务包含：

- **gen.py**：任务生成器（Python 代码），定义了完整的变换逻辑。**Agent 需要先读懂 gen.py 来理解 pattern**
- **data.json**：包含 train（3-5 个示例）、test（1 个示例）、arc-gen（~262 个生成示例）
- **verify.py**：双阶段验证脚本
  - Phase 1: `gen.validate()` 的手写示例
  - Phase 2: `data.json` 中所有 arc-gen 示例

### 验证标准

Agent 需要生成 `workdir/Final.py`，其中定义可调用对象 `p`，正确映射每个输入矩阵到输出矩阵。验证通过 `python verify.py <file>` 执行，长度以字节数计算。

---

## Agent CLI 兼容性

| Agent | `--agent` 值 | 原生 API 协议 | Bridge 翻译 | Docker | CoT 支持 |
|-------|-------------|-------------|------------|--------|---------|
| Claude Code | `claude-code` | Anthropic Messages | → OpenAI Chat | ✅ 预装 | ⚠️ 见下方 |
| Codex CLI | `codex` | OpenAI Responses | → OpenAI Chat | ✅ 预装 | ✅ |
| Gemini CLI | `gemini-cli` | Gemini generateContent | → OpenAI Chat | ✅ 预装 | ⚠️ |
| OpenCode | `opencode` | OpenAI Responses | → OpenAI Chat | ✅ 预装 | ✅ |
| Hermes | `hermes` | OpenAI Chat | → OpenAI Chat | ❌ 未预装 | ✅ |
| 自定义 | `custom` | 用户指定 | → OpenAI Chat | 用户提供 | — |

---

## DeepSeek Thinking Mode

DeepSeek V4 Pro 支持思考模式（thinking mode），模型在回复前会产出内部推理链（`reasoning_content`），该数据会被完整记录到 `messages.json` 和 `cot.txt` 中。

### 启用方式

**无需额外参数**。系统会自动向 DeepSeek API 注入 `extra_body={"thinking": {"type": "enabled"}}`。

### Agent 选择建议

| Agent | 推荐度 | 说明 |
|-------|:---:|------|
| `codex` | ⭐⭐⭐ | 最佳选择。OpenAI Responses 协议原生保留 reasoning |
| `opencode` | ⭐⭐⭐ | 同上，OpenAI Responses 协议 |
| `hermes` | ⭐⭐ | OpenAI Chat 协议，保留 reasoning |
| `claude-code` | ⭐ | 可用但不推荐。Anthropic 协议翻译可能丢失 reasoning |

### 验证 CoT

运行后在日志中查找：
```
[DIAG] DeepSeek returned reasoning_content (XXXX chars) — CoT IS available
```

确认后，`messages.json` 的 assistant 消息中会有 `ContentReasoning` 块，`cot.txt` 的 `💭 THINKING` 段会包含 `[REASONING]` 标记。

---

## CoT 思维链输出

每次运行后，每个任务目录下自动生成三个分析文件：

| 文件 | 格式 | 用途 |
|------|------|------|
| `cot.txt` | 人类可读文本 | 快速浏览 Agent 思考过程 |
| `messages.json` | 结构化 JSON | 程序化分析、提取 CoT |
| `trace.json` | 结构化 JSON | 性能分析（每步延迟、token） |

### cot.txt 包含的板块

```
📋 INITIAL CONTEXT     — 系统提示和 Agent 能力清单
STEP 01~NN             — 每步详情
  ├─ token 统计        — 输入/输出/累计令牌
  ├─ 延迟              — API 调用耗时
  ├─ 💭 THINKING       — 模型推理文本（含 REASONING）
  └─ 🔧 ACTIONS        — 工具调用 + 完整输出
📝 CODE EVOLUTION       — 所有代码版本时间线
✅ VERIFICATION LOG     — 每次 verify 的通过/失败
EXECUTION SUMMARY       — 总数摘要
```

### messages.json 结构

```json
[
  {"role": "user",      "content": "任务指令..."},
  {"role": "system",    "content": "Agent工具定义..."},
  {"role": "assistant", "content": [
      {"type": "reasoning", "reasoning": "内部推理链..."},
      {"type": "text",      "text": "可见回复..."}
  ], "tool_calls": [...]},
  {"role": "tool",      "content": "工具返回结果..."},
  ...
]
```

---

## 输出文件说明

### Per-task 输出 (`<output_dir>/taskXXX_YYY/`)

| 文件 | 说明 |
|------|------|
| `Final.py` | Agent 产出的最终代码 |
| `cot.txt` | 人类可读的 Agentic 思维链 |
| `trace.json` | 结构化 AgentTrace（每步事件、token、延迟） |
| `messages.json` | 完整对话转录（含 reasoning 块） |
| `agent_stdout.txt` | Agent CLI 原始 stdout |
| `verify_stdout.txt` | verify.py 输出（Docker 模式） |
| `workdir.tar.gz` | workdir 打包（Docker 模式） |
| `.done` / `.salvaged` | 完成/恢复标记 |

### Summary 输出 (`<output_dir>/summary_*.json`)

```json
{
  "mode": "docker",
  "framework": "codex",
  "model": "deepseek-v4-pro",
  "budget_tokens": 500000,
  "total": 96,
  "passed": 72,
  "failed": 20,
  "error": 4,
  "token_usage": {
    "prompt_tokens": 5245000,
    "completion_tokens": 1243000,
    "total_tokens": 6488000,
    "estimated_cost_usd": 12.456
  },
  "by_difficulty": {
    "简单": {"total": 16, "passed": 15, "bytes": 12345},
    "中等": {"total": 48, "passed": 40, "bytes": 89012},
    "困难": {"total": 32, "passed": 17, "bytes": 45678}
  },
  "results": [
    {
      "task_id": 256,
      "passed": true,
      "code_bytes": 203,
      "prompt_tokens": 45000,
      "completion_tokens": 12980,
      "total_tokens": 57980,
      "cost_usd": 0.12,
      "budget_exceeded": false,
      "elapsed_seconds": 720.5
    }
  ]
}
```

---

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `EVALSCOPE_MODEL` | `qwen-plus` | 后端模型名 |
| `EVALSCOPE_API_KEY` | — | API 密钥 |
| `EVALSCOPE_API_URL` | DashScope URL | API 端点 |
| `TASK_TIMEOUT` | `14400` | 每任务超时秒数 |
| `CODE_GOLF_IMAGE` | `code-golf-agent:latest` | Docker 镜像名 |

---

## 依赖

| 组件 | 安装方式 | 用途 |
|------|---------|------|
| EvalScope ≥ 1.9.1 | `pip install evalscope` | 核心框架 |
| EvalScope Sandbox | `pip install evalscope[sandbox]` | Docker 模式 |
| openpyxl | `pip install openpyxl` | 读取 Excel 数据 |
| numpy | `pip install numpy` | verify.py 验证 |
| Docker | [Docker Desktop](https://www.docker.com/) | Docker 模式 |
| Node.js 22 | Docker 镜像内自动安装 | Agent CLI 运行时 |

---

## 常见问题

### Q: 如何只跑一个任务？

```bash
python run.py --mode docker --agent codex --tasks 214 --budget 500000
```

### Q: 如何切换目标难度？

```bash
# 简单目标（人类中位水平）
python run.py --mode docker --agent codex --target-level easy --all

# 中等目标（人类上四分位）
python run.py --mode docker --agent codex --target-level medium --all
```

### Q: 如何接入自己的 Agent？

```bash
python run.py --mode docker --agent custom \
    --agent-cmd my-agent \
    --agent-protocol openai \
    --budget 100000 --limit 3
```

需先将自定义 Agent 加入 Dockerfile.agent 并重新构建镜像。

### Q: `ClientConnectionResetError` 是什么？

Agent 提前关闭了 HTTP 连接（正常行为）。系统已将其降级为 DEBUG 日志，不影响任务执行。

### Q: Prompt tokens 为什么那么大？

每次 API 调用携带完整对话历史 + 所有文件内容。这是 LLM Agent 的固有特征，不是 bug。
