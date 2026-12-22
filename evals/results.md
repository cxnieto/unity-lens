# Eval results

## Static rules

Fixture: 5 scripts, 20 labeled issues. Analysis time: 4.4 ms.

| Rule | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| UL001 legacy-input | 3 | 0 | 0 | 1.00 | 1.00 |
| UL002 getcomponent-per-frame | 4 | 0 | 0 | 1.00 | 1.00 |
| UL003 find-per-frame | 1 | 0 | 0 | 1.00 | 1.00 |
| UL004 alloc-per-frame | 4 | 0 | 2 | 1.00 | 0.67 |
| UL005 tag-compare | 2 | 0 | 0 | 1.00 | 1.00 |
| UL006 send-message | 2 | 0 | 0 | 1.00 | 1.00 |
| UL007 empty-unity-message | 1 | 0 | 0 | 1.00 | 1.00 |
| UL008 log-per-frame | 1 | 0 | 0 | 1.00 | 1.00 |
| **Total** | **18** | **0** | **2** | **1.00** | **0.90** |

Missed (false negatives):
- Assets/Scripts/HardCases.cs:31 UL004
- Assets/Scripts/HardCases.cs:43 UL004

Unexpected (false positives):
- none

## Doc retrieval (BM25)

15 natural-language questions, each with one correct rule doc.

| Metric | Value |
|---|---|
| Hit@1 | 15/15 (1.00) |
| Hit@3 | 15/15 (1.00) |

Top-1 misses:
- none
