"""索引构建的回归测试。

修复前：缓存键只由版本号决定（知识库换了不失效），
        切块按 doc_id 去重，每篇文档只剩最后一块。
"""
from __future__ import annotations

from kbqa.index import build_index, content_key

FRONT = "---\ndoc_id: KB-900\ntitle: 测试文档\n---\n"


def write_doc(kb_dir, body):
    kb_dir.mkdir(parents=True, exist_ok=True)
    (kb_dir / "KB-900_测试.md").write_text(FRONT + body, encoding="utf-8")


def test_content_key_changes_when_kb_content_changes(tmp_path):
    kb = tmp_path / "kb"
    write_doc(kb, "第一版正文。\n")
    before = content_key(kb)
    write_doc(kb, "改过的正文，内容不一样。\n")
    after = content_key(kb)
    assert before != after


def test_chunks_are_not_deduped_per_document(tmp_path):
    kb = tmp_path / "kb"
    paragraphs = ["第 %d 段内容。" % i + "填充" * 150 for i in range(3)]
    write_doc(kb, "\n\n".join(paragraphs) + "\n")
    index = build_index(kb)
    assert len(index.docs_meta) == 1
    assert len(index.chunks) >= 2