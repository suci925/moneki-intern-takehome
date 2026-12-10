# 经营看板 + 问答服务（实习作业提交）

给连锁餐饮运营用的问答服务：一条线查销售数据库，一条线查公司知识库。
本仓库是在作业包 `starter/` 基础上修复后的版本，第一轮的问题清单与根因见
[`DEBUG_LOG.md`](DEBUG_LOG.md)。

- 系统"今天"固定为 **2026-09-01**（契约要求）
- 数字口径以知识库 `KB-001 指标口径手册 v3` 为准
- 全程不需要大模型，不需要任何 Key

## 环境要求

- Python **3.12**
- 依赖见 `starter/requirements.txt`：fastapi / uvicorn / httpx / pytest

## 快速开始

```bash
cd starter

# 1) 建虚拟环境并安装依赖（二选一）
make setup                                   # 需要 uv
# 或者
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 2) 从 ../data 与 ../knowledge_base 重建清洗表和检索索引（第一次必须执行）
make rebuild
# 或者
.venv/bin/python -m kbqa.rebuild

# 3) 启动服务
make run
# 或者
.venv/bin/python -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8000
```

服务地址：`http://127.0.0.1:8000`

Windows（没有 make）等价命令：

```powershell
cd starter
.\.venv\Scripts\python.exe -m kbqa.rebuild
.\.venv\Scripts\python.exe -m uvicorn kbqa.server:app --host 127.0.0.1 --port 8000
```

## 跑评测

服务启动后，在仓库根目录执行：

```bash
python3 eval/run_eval.py --base-url http://localhost:8000 \
  --questions eval/public_questions.jsonl --out ../reports
```

公开题库结果：**22 / 22（100%）**，修复前为 **7 / 22（31.8%）**。

## 换一套数据或知识库（重建命令）

评审会用同结构的另一份 `data/` 与 `knowledge_base/` 替换这两个目录，然后执行重建：

```bash
cd starter
make rebuild DATA_DIR=/path/to/data KB_DIR=/path/to/knowledge_base
# 等价：
DATA_DIR=/path/to/data KB_DIR=/path/to/knowledge_base .venv/bin/python -m kbqa.rebuild
```

重建后重启服务即可。代码中没有任何写死的数字、文档编号或日期，清洗与检索规则都从
`KB-001` 的条款实现而来。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | `kb_docs` = 实际进入索引的文档数；`valid_sales_rows` = 按 KB-001 清洗后保留的明细行数 |
| GET | `/api/metrics/summary` | 区间汇总：净营业额／退款金额／有效订单数／客单价／销量 |
| GET | `/api/metrics/daily` | 按天指标，区间内每一天都返回一条 |
| POST | `/api/retrieve` | 纯检索，按相关性返回恰好 `top_k` 条 |
| POST | `/api/chat` 等 | 范围外的原有功能，保持原样未改动 |

接口契约见 `docs/API_CONTRACT.md`。

## 目录结构

```
data/                POS 导出数据（只读）
knowledge_base/      公司文档（只读）
docs/API_CONTRACT.md 接口契约
eval/                评测脚本与公开题库（只读）
starter/             服务代码
  kbqa/              实现
  tests/             单元测试与回归测试
```

## 本轮修复摘要（详见 DEBUG_LOG.md）

按出问题的层次归类，共 9 个根因：

- **清洗层**：判重条件过宽，把 329 行合法多行订单误判为重复行删除
- **计算层**：退款金额被写死为 0、净营业额排除退款行、订单数数的是明细行数、销量未扣减退款数量
- **索引层**：缓存键不含知识库内容（换库不失效）、切块按 `doc_id` 去重（每篇只剩一块）、只加载 `.md` 文档
- **检索层**：中文按空白分词，整句变成一个 token，BM25 全部 0 分
- **接口层**：`kb_docs` 统计的是目录文件数而非入索引文档数

## 设计取舍（自己拍板的地方）

1. **中文分词用"相邻两字"（二元组）**，不引入第三方分词库：零额外依赖，换知识库照常工作，
   代价是对长句的语义匹配弱于专用分词器。
2. **索引缓存 `.cache/index.json` 不再提交**：它是构建产物，`rebuild` 会重新生成。
   缓存键包含知识库全部文件内容的哈希，换库自动失效。代价是首次启动多花几百毫秒建索引。
3. **缓存失效有两条路**：知识库内容变了走内容哈希；索引/切块/分词逻辑变了，
   递增对应版本号（`INDEX_VERSION` / `CHUNKER_VERSION` / `TOKENIZER_VERSION`）。
4. **清洗规则集中在 `cleaning.py`**，逐条对应 `KB-001` 的条款，没有针对当前数据写特判。
5. **检索结果不足 `top_k` 时按分数补位**，以满足契约"恰好 `top_k` 条"的要求；
   补位结果在问答链路中不会被当作证据使用。

## 测试

```bash
cd starter
.venv/bin/python -m pytest tests -q      # 30 passed
```

- `tests/test_api.py`：原有冒烟测试（只验证接口不报错）
- `tests/test_cleaning_rules.py`、`test_metrics_rules.py`、`test_tokenizer_rules.py`、
  `test_index_rules.py`：本轮新增的回归测试，断言具体数值与行为

"修复前是红的"复现方式：

```bash
git checkout 20de461 -- starter/kbqa
cd starter && .venv/bin/python -m pytest tests -q    # 7 failed, 23 passed
cd .. && git checkout HEAD -- starter/kbqa
```

## 已知限制

- `/api/chat` 及其依赖的对话链路属于范围外功能，保持原样
- 检索为纯 BM25，没有向量检索，语义相近但用词不同的问法可能排不进前列
- 作业包原始说明保存在基线提交中：`git show 20de461:README.md`
