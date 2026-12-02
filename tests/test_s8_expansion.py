import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline.s8_expansion import CATALOG, EXPERIMENTAL, detect_candidates_from_pivots


def pivot(i, side, price, lag=2):return {'idx':i,'available':i+lag,'side':side,'price':price}

class TestS8Expansion(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(CATALOG),68)
        self.assertEqual(len({x['code'] for x in CATALOG}),68)
        self.assertEqual(len(EXPERIMENTAL),24)
        self.assertEqual(sum(x['stage']=='S8 hiện có' for x in CATALOG),19)
    def test_no_future_pivots(self):
        q=[pivot(30,'HIGH',115,2),pivot(40,'LOW',100,2),pivot(50,'HIGH',122,2),pivot(60,'LOW',93,10)]
        closes=[100+i*.35 for i in range(100)]
        early = detect_candidates_from_pivots(q,65,closes=closes)
        self.assertTrue(early)
        self.assertTrue(all(r["available_idx"] <= 65 for r in early))
        self.assertTrue(all(
            all(a["index"] != 60 for a in r.get("anchors", []))
            for r in early
        ))
        a=detect_candidates_from_pivots(q,70,closes=closes)
        self.assertTrue(any(r['code']=='BROADENING_TOP' for r in a))
        self.assertTrue(all(r['available_idx']<=70 for r in a))
    def test_channels(self):
        q=[pivot(10,'HIGH',110),pivot(15,'LOW',100),pivot(30,'HIGH',120),pivot(35,'LOW',110)]
        self.assertTrue(any(r['code']=='ASC_PRICE_CHANNEL' for r in detect_candidates_from_pivots(q,50)))
    def test_no_same_side(self):
        q=[pivot(10,'HIGH',115),pivot(20,'HIGH',117),pivot(30,'LOW',94),pivot(40,'LOW',90)]
        self.assertEqual(detect_candidates_from_pivots(q,50),[])
    def test_preview_has_no_trade_language(self):
        q=[pivot(10,'HIGH',110),pivot(15,'LOW',100),pivot(30,'HIGH',120),pivot(35,'LOW',110)]
        res=detect_candidates_from_pivots(q,50)
        self.assertTrue(res)
        self.assertTrue(all(x['status']=='CANDIDATE_RESEARCH' for x in res))
if __name__=='__main__':unittest.main()
