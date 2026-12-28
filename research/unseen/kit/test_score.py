"""Adversarial tests that do not use any flight outcomes."""
import unittest
from score import propose, gates, summarize, slices, report, SITES, C

def data(t,bits):
    return [(x,i,.8,.3,y) for i,(x,y) in enumerate(zip(t,bits,strict=True))]
class Replay(unittest.TestCase):
    def test_equality_is_late(self):
        x=propose(data([0,61,62,62,122],[1,0,1,0,1]),60,20)
        self.assertEqual([v['n'] for v in x.values()],[0,0,1,1,1])
        self.assertEqual(x[2],dict(n=1,s=1,u=2.6/3,h=2/3,g=1.6/3,v=(2*C+1)/3))

    def test_common_window(self):
        d=data(range(0,66,3),[1]+[0]*21)
        last=propose(d,0,20)[21]
        full=propose(d,0,None)[21]
        self.assertEqual((last['n'],last['s']),(20,0))
        self.assertEqual((full['n'],full['s']),(21,1))
        for p in [last,full]:
            self.assertAlmostEqual(p['u']-p['h'],.6/(p['n']+2))
            self.assertAlmostEqual(p['u']-p['v'],2*(.8-C)/(p['n']+2))

    def test_future_and_present_have_no_effect(self):
        a=propose(data([0,70,100,200],[0,1,1,0]),60,20)
        b=propose(data([0,70,100,200],[0,0,0,1]),60,20)
        for i in range(3): self.assertEqual(a[i],b[i])
        self.assertNotEqual(a[3],b[3])
        self.assertEqual(b[0]['n'],0)

    def test_gain_and_ambiguity(self):
        r=dict(n=0,rank=1,accepted=1,y=1,ambiguous=True,p=.8,u=.8,v=.4,h=.5,g=.3)
        sc=summarize([r])
        self.assertAlmostEqual(sc['gain_h'],.21)
        self.assertAlmostEqual(sc['min_h'],-.39)
        self.assertAlmostEqual(sc['max_h'],.21)
        self.assertIsNone(summarize([]))

    def test_tie_and_absence(self):
        d={s:{k+c:.1 for c in 'hvg' for k in ['gain_','min_']} for s in SITES}
        self.assertTrue(gates(d)['gain']['all_controls'])
        d['waterbury']['gain_h']=0
        self.assertFalse(gates(d)['gain']['h'])
        self.assertIsNone(gates(d,False))

    def test_first_five_is_not_first_five_accepts(self):
        rows=[dict(n=max(i-7,0),rank=i,accepted=0,y=0,ambiguous=False,p=.2,u=.2,v=.4,h=.5,g=.3) for i in range(1,12)]
        self.assertEqual([r['rank'] for r in slices(rows)['first5']],[1,2,3,4,5])
        a=report({s:rows for s in SITES})
        self.assertIsNone(a['first5_returned']['gates'])
        self.assertFalse(a['first5']['helps_most'])

if __name__=='__main__':unittest.main()
