SMARTSIGNAL - TICH HOP D6 DONG THUAN MAU HINH

CHU Y: can kiem tra tren may Windows cua ban. Bo nay khong thay logic D1-D5, D7, D8 va khong tao database moi.

1. Tat Streamlit, khong chay task Windows trong luc nang cap.
2. Giai nen: scripts/d6_confluence.py vao thu muc scripts; install_d6_confluence.py vao thu muc goc du an.
3. O thu muc goc:
   python -m scripts.d6_confluence --check
4. Neu khong bao loi va du lieu khop, chay:
   python install_d6_confluence.py
   python -m scripts.scores_day6
   python -m scripts.audit_day8 --full
5. Neu D8 bao loi: dung quy trinh, giu backup scores_day6_backup_*.py.
6. Trong ngay co nen moi, Task Scheduler van chay daily_pipeline.py nhu cu. Khi den D6, module scores_day6 se goi confluence sau khi tinh diem goc.
7. Neu D6 thay doi ket qua danh gia so voi truoc, nen chay lai Trade Lab D7 roi D8, hoac python -m scripts.daily_pipeline --rebuild.

CONFLUENCE:
- Chi dung cac su kien D6 hien tai cua cung ma; khong dua ket qua tuong lai D4 vao cham diem.
- Chi ket hop S7 va S8 khac nhom, cung huong, end_date cach nhau <= 5 phien.
- Khong nhan doi diem tu nhieu mau hinh trung lap va cung nhom; thuong toi da +5 (ung vien), +8 (da xac nhan).
- Neu trai huong: khong cong diem va chuyen MUA/BAN goc sang CHO de tranh mau thuan.
- KHONG tu nang CHO thanh MUA/BAN; phai giu dieu kien D6 goc (volume, xu huong, trang thai...).
- Co cot base_bull_score/base_bear_score, confluence_bonus_*, confluence_status, confluence_peers_json de minh bach.
- Diem D6 trong Streamlit va explanation_json cap nhat truc tiep.
- Backup file D6 goc truoc khi them hook; khong tao app V2 hay database moi.
