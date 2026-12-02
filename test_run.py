import unittest
from run import BASE,analyse,aggregate,read_csv
class EvTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.data=list(read_csv((BASE/'source.csv').read_bytes()))
    def test_join(self):
        r,miss=analyse(self.data)
        self.assertEqual(len(r),722);self.assertEqual(miss,{2024:[],2025:[]})
        self.assertEqual({x['code'] for x in r if x['year']==2024},{x['code'] for x in r if x['year']==2025})
    def test_denominators(self):
        r,_=analyse(self.data);self.assertAlmostEqual(aggregate([x for x in r if x['year']==2025]),35.47,places=2)
        self.assertTrue(all(x['devices']>=x['fast_devices'] for x in r))
    def test_duplicates(self):
        with self.assertRaises(ValueError):analyse(self.data+[self.data[0]])
    def test_bad_subset(self):
        d=[dict(r) for r in self.data];d[0]['devices']='0';d[0]['fast_devices']='1'
        with self.assertRaises(ValueError):analyse(d)
