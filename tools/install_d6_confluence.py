"""Run from SmartSignal project root to integrate confluence with existing D6 pipeline."""
from pathlib import Path
from datetime import datetime
import shutil
import sys
import sqlite3
from contextlib import closing

root=Path(__file__).resolve().parent
# Can be run from project root or scripts folder; installation checks target.
if not (root/'scripts'/'scores_day6.py').is_file():
    print('ERROR: Đặt install_d6_confluence.py ở thư mục gốc SmartSignal (chứa scripts/scores_day6.py).')
    raise SystemExit(1)
scores=root/'scripts'/'scores_day6.py'
addon=root/'scripts'/'d6_confluence.py'
if not addon.is_file():
    print('ERROR: Thiếu scripts/d6_confluence.py')
    raise SystemExit(1)
src=scores.read_text(encoding='utf-8-sig')
marker='# SMARTSIGNAL_D6_CONFLUENCE_INTEGRATION_2026'
if marker in src:
    print('D6 đã tích hợp, không thay đổi thêm.')
    raise SystemExit(0)
db=root/'data'/'smartsignal.db'
if not db.is_file():
    print('ERROR: Không tìm thấy data/smartsignal.db')
    raise SystemExit(1)
stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
db_backup=db.with_name('smartsignal_before_d6_confluence_'+stamp+'.db')
with closing(sqlite3.connect(db)) as orig, closing(sqlite3.connect(db_backup)) as dest:
    orig.backup(dest)
backup=scores.with_name('scores_day6_backup_'+stamp+'.py')
shutil.copy2(scores,backup)
# Original D6 script has run as normal. On success, append confluence pass.
# This does not change D6 core logic, tables, or add a separate database.
block='''\n\n# SMARTSIGNAL_D6_CONFLUENCE_INTEGRATION_2026\nif __name__ == '__main__':\n    from scripts.d6_confluence import apply as _ss_apply_confluence\n    _ss_result = _ss_apply_confluence()\n    print('D6 CONFLUENCE:', _ss_result, flush=True)\n'''
scores.write_text(src.rstrip()+block,encoding='utf-8')
print('Đã tích hợp tầng đồng thuận vào scripts/scores_day6.py')
print('BACKUP CODE:',backup)
print('BACKUP DATABASE:',db_backup)
print('Chạy: python -m scripts.scores_day6')
