# Ghi chú refactor SmartSignal (01/12/2026)

## 1. Di chuyển file từ `src/scripts/`
| Thư mục (mới hoặc có sẵn) | File |
|---|---|
| `tools/audit/` | audit_academy_day4, audit_day2, audit_day5, audit_day6, audit_day7, audit_day8, audit_pattern_review_v2, audit_patterns_day3, audit_patterns_full32, audit_saved_pattern_v2, audit_ssi_daily_sync, inspect_smartsignal |
| `src/pipeline/` | daily_pipeline, ssi_daily_sync, market_expansion, s8_expansion, d6_confluence, normalize_ohlcv_day1, finalize_day1 |
| `src/engine/` | simulator_engine, indicators_day2, scores_day6 |
| `src/patterns/` | pattern_education, pattern_plot, pattern_review_v2, save_pattern_v2, chart_pattern_preview, patterns_day3 |
| `src/apps/` | smart_radar_app, pattern_academy_app, academy_day4_fixed, trade_lab_day7, radar_day5, s8_expansion_page, learning_sim_pages, ui_consistency |
| `research/` | strategy_exit_research_v21, strategy_research_v2, strategy_research_v30, strategy_retest_research_v25, strategy_signal_research_v22, v56_stable_pattern_research |

Đã tạo `__init__.py` trong `src/pipeline`, `src/engine`, `src/patterns`, `src/apps`.

## 2. Sửa import sau khi di chuyển
- `src/engine/scores_day6.py`: `from scripts.radar_day5 import ...` đổi thành `from apps.radar_day5 import ...`.
- `src/apps/smart_radar_app.py` dòng 164: `from s8_expansion_page import render_s8_expansion` đổi thành `from apps.s8_expansion_page import render_s8_expansion`.
- `src/apps/s8_expansion_page.py` dòng 10: import tương đối tự trỏ vào chính nó đổi thành `from pipeline.s8_expansion import CATALOG, preview_symbol` (cần kiểm tra `CATALOG`, `preview_symbol` có thật trong `s8_expansion.py`).
- `src/apps/smart_radar_app.py` dòng 2782: `from scripts.daily_pipeline import ACTIVE_UNIVERSE` đổi thành `from pipeline.daily_pipeline import ACTIVE_UNIVERSE`.
- Thay hàng loạt `scripts.<tên>` thành `<package>.<tên>` bằng script PowerShell.