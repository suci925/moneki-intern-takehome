# 排错日志

初始得分：7.00 / 22.00（31.8%），2026-12-09
最终得分：22.00 / 22.00（100%），公开题库

## 问题 1：退款金额恒为 0，净营业额也偏少
- 现象：M01 的 refund_amount 实际 0.0，期望 711.0；net_revenue 少 1635
- 假设：问题可能在清洗层和计算层
- 验证：clean.db 里有 37 条 is_refund=1 的记录，金额合计 -1452 元；
        数据在、金额也对，所以问题出在"算"而不是"洗"
- 根因：tools.py 第 94 行把 SQL 第 2 列写死成常量 0；
        第 97 行 WHERE 里的 is_refund = 0 又把退款行整个排除在统计外
- 修复：e9159b5，第 2 列改为 COALESCE(SUM(CASE WHEN is_refund = 1
        THEN amount_cents END), 0)；去掉 is_refund = 0 过滤
- 回归测试：tests/test_metrics_rules.py::test_summary_follows_kb001
        （修复前 assert 110.0 == 50.0 失败，修复后通过）

## 问题 2：清洗阶段误删合法多行订单 329 行
- 现象：health 的 valid_sales_rows = 17839，应为 18168，差 329 行
- 假设：判断条件的范围太大，
- 验证：cleaning_report 显示 6_duplicate_row 删了 429 行；
        按 KB-001 §3.6 口径真重复只有 100 行；
        429 - 100 = 329，与差额完全吻合 → 假设成立
- 根因：cleaning.py 第 143 行，key 已经把七个字段拼好了，
        判重却用 order_id in seen，导致同一订单的第二行必被删
- 修复：ad0c3f4，判重改为 key in seen / seen.add(key)
- 回归测试：tests/test_cleaning_rules.py::test_multi_line_order_is_kept
        （修复前 assert 1 == 2 失败，修复后通过）

## 问题 3：订单数用 COUNT(*) 数了明细行
- 现象：M01 的 orders = 4360，期望 4286
- 假设：数的是行数，应该数订单数
- 验证：库中 6 月明细行 4360 条、不同销售订单号 4286 个，
        两个数字与"实际输出/标准答案"一一对应 → 假设成立
- 根因：tools.py 第 95 行 COUNT(*)，违反 KB-001 §4
        "有效订单数 = 销售行中不同 order_id 的个数"
- 修复：e216a61，改为 COUNT(DISTINCT CASE WHEN is_refund = 0
        THEN order_id END)
- 回归测试：tests/test_metrics_rules.py::test_summary_follows_kb001
        （断言 orders == 2，多行订单只算 1 单）

## 问题 4：销量没有扣减退款数量
- 现象：M01 的 qty = 6630，期望 6572
- 假设：公式里没有减去退款数量
- 验证：6 月销售行 qty 合计 6601、退款行 qty 合计 29；
        6601 + 29 = 6630（实际），6601 - 29 = 6572（期望）
        → 确认方向应为"减"
- 根因：tools.py 第 96 行 SUM(qty)，没有区分退款行
- 修复：e216a61，改为 SUM(CASE WHEN is_refund = 0 THEN qty ELSE -qty END)
- 回归测试：tests/test_metrics_rules.py::test_summary_follows_kb001
        （断言 qty == 2）

## 问题 5：kb_docs 数的是目录文件数
- 现象：N01 的 kb_docs = 36，期望 35
- 假设：README.md 当成了知识库文档
- 验证：目录里 36 个文件 = 35 篇 KB 文档 + 1 个目录说明
- 根因：service.py 第 70 行用 rglob("*") 数所有文件；
        契约 §1 要求的是"实际进入索引的文档数"
- 修复：1fea51d，改为 len(self.index.docs_meta)
- 回归测试：由 N01 题本身覆盖（kb_docs 精确等于 35）
- 备注：改完这个字段后数字变成 32（不是 35），因为索引还坏着，
        只有修完问题 6-7 才会到 35 —— 这就是作业说的"互相遮挡"

## 问题 6：只加载 .md，txt/html 文档全部被跳过
- 现象：修完问题 5 后 kb_docs = 32，期望 35
- 假设：跳过了某些文件
- 验证：knowledge_base/ 里有 3 个非 md 文档：KB-022(.txt)、
        KB-061(.html)、KB-062(.txt)，正好差 3 篇
- 根因：loader.py 第 13 行 SUPPORTED_SUFFIXES 只有 {".md", ".markdown"}；
        而 load_document() 里其实早就写好了 txt 与 html 的解析分支
- 修复：db24677，加入 .txt/.html/.htm
- 回归测试：由 N01 覆盖（kb_docs == 35）

## 问题 7：索引缓存键不含知识库内容
- 现象：换/改知识库后 rebuild，"文档数"永远停在旧缓存里；
        health 的 index_key 始终是 8651fac326e2
- 假设：缓存键只由版本号决定，与知识库文件内容无关
- 验证：index.py 的 content_key(kb_dir) 完全没读 kb_dir 里任何文件；
        所以换了知识库键也不变，load_index 永远命中旧缓存
- 根因：index.py 第 23-27 行，content_key 只哈希了三个版本号字符串
- 修复：f705e50，遍历 kb_dir 把所有文件名 + 内容喂进 sha256
- 回归测试：tests/test_index_rules.py::test_content_key_changes_when_kb_content_changes

## 问题 8：切块按 doc_id 去重，每篇只剩最后一块
- 现象：kb_chunks = 35，和文档数相同——平均每篇只有 1 块
- 假设：切块结果被一个以 doc_id 为键的字典覆盖掉了
- 验证：把 dedup 去掉后 chunk 数从 35 → 186，与文档长度吻合
- 根因：index.py 第 161 行
        chunks = list({chunk.doc_id: chunk for chunk in ...}.values())
        同一个 doc_id 的多个块互相覆盖，只留最后一个
- 修复：f705e50，改为 chunks = chunk_documents(documents)
- 回归测试：tests/test_index_rules.py::test_chunks_are_not_deduped_per_document

## 问题 9：中文按空白分词，检索全 0 分
- 现象：15 道检索题里 10 道红；7 道题返回完全相同的 5 个文档；
        /api/retrieve 的 score 全是 0.0
- 假设：中文没有空格，split() 会把整句变成一个 token，BM25 无法匹配
- 验证：tokenize("外卖订单多久内可以申请退款") 只返回 1 个元素；
        改成二元组后返回 12 个，且 KB-013 以 18.29 分进入前 2
- 根因：tokenizer.py 第 20 行 return normalise(text).split()
- 修复：f0217d5，中文按相邻两字切（二元组），英文数字按整词切
- 回归测试：tests/test_tokenizer_rules.py 4 条用例

## 已排除的嫌疑（查过、确认不是问题）
- store_id / product_id 的"去空格 + 转大写"：clean.db 里未规范化行数为 0，
  且因外键不匹配被剔除的行数（门店 10、商品 40）与真脏外键（S99、P99、P00）
  完全一致 → 这条规则本来就是对的，不是病因
- 缓存是否生效：通过 health 的 index_key 与 rebuild 输出交叉核对

## 为什么原始测试全绿却全错
- tests/conftest.py 把 Retriever.search 整个 monkeypatch 成固定返回，
  检索坏成什么样都测不出来
- tests/test_api.py 只断言 status_code == 200 和"字段存在"，
  从不校验数值，所以"净营业额少 1635 块"照样绿
- 本轮新增 4 个测试文件、13 条用例，断言具体数值与行为

## AI 用法
用了 AI 编程助手（DeepSeek）做代码走读和方案讨论。它给过几次错误指导，
都是靠实际运行数据推翻的：
1. 它建议"改完代码直接 rebuild"。实际执行时报 PermissionError，
   因为服务进程占着 clean.db。正确顺序是先停服务再 rebuild。
2. 它说"重启服务就会生效"。实际重启后检索仍是 0 分，真正原因是缓存键
   不含知识库内容、以及 INDEX_VERSION 没有递增，改动根本没进索引。
3. 它让把 kb_docs 改成"索引文档数"。改完 kb_docs 变成 32，比原来的 36
   更糟，因为当时索引只有 25 篇。这个数字反而成了"索引是坏的"的证据。
4. 它给的验证命令用中文查询串发给接口，返回全是 0 分，一度被误判成
   "检索还是坏的"。实际上是在本地直接调用同一段代码后才确认程序没问题，
   问题在 PowerShell 默认按 ASCII 发送请求体。
判断依据始终是：同一段代码在本地（不经网络）跑出的结果才是可信的。