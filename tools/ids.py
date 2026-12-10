import sqlite3, sys

db = sys.argv[1] if len(sys.argv) > 1 else r"data\pos.db"
con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)   # mode=ro：只读，改不了

print("[1]同一编号存在多种写法的（这就是'批量'要处理的清单）")
for col, table in (("store_id", "stores"), ("product_id", "products")):
    for row in con.execute(f"""
        SELECT UPPER(TRIM({col})) AS norm,
               COUNT(DISTINCT {col}) AS 写法数,
               COUNT(*)             AS 行数
        FROM sales  GROUP BY norm  HAVING COUNT(DISTINCT {col}) > 1
        ORDER BY 行数 DESC"""):
        print(f"   {col:12} {row[0]:6} 有 {row[1]} 种写法，共 {row[2]} 行")

print("\n【2】规范化之后仍然对不上维表的（真脏外键，该删的）")
for col, table in (("store_id", "stores"), ("product_id", "products")):
    for row in con.execute(f"""
        SELECT UPPER(TRIM({col})) AS id, COUNT(*) AS n
        FROM sales
        WHERE UPPER(TRIM({col})) NOT IN (SELECT UPPER(TRIM({col})) FROM {table})
        GROUP BY id ORDER BY n DESC"""):
        print(f"   {col:12} {row[0]:6} 共 {row[1]} 行 ← 应当剔除")

print("\n【3】清洗结果验证（跑完 rebuild 后对 clean.db 用，必须是 0）")
con2 = sqlite3.connect(r"file:starter\var\clean.db?mode=ro", uri=True)
for col in ("store_id", "product_id"):
    n = con2.execute(f"SELECT COUNT(*) FROM sales_clean WHERE {col} <> UPPER(TRIM({col}))").fetchone()[0]
    print(f"   {col:12} 未规范化行数 = {n}   {'✅' if n == 0 else '❌'}")