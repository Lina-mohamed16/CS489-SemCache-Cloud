import unittest
from engine import guard, match, serve
class FakeModels:
    def embed(self,q): return [1.,0.] if 'python' in q.lower() else [0.,1.]
    def generate(self,q): return 'generated '+q,4,3
class Test(unittest.TestCase):
    def test_guard(self):
        self.assertFalse(guard('How much is 10?','How much is 20?'));self.assertFalse(guard('Can I use it?','Can I not use it?'));self.assertTrue(guard('How to learn Python?','How can I learn Python?'))
    def test_modes(self):
        m=FakeModels()
        for mode in ['no_cache','exact','semantic_080','verified']:
            c=[];self.assertFalse(serve('Learn Python',mode,c,m,c.append)['hit']);self.assertEqual(serve('Learn Python',mode,c,m,c.append)['hit'],mode!='no_cache');self.assertEqual(serve('How to learn Python?',mode,c,m,c.append)['hit'],mode in ['semantic_080','verified'])
    def test_verify(self):
        m=FakeModels();c=[];serve('Python 2', 'verified',c,m,c.append);self.assertFalse(serve('Python 3','verified',c,m,c.append)['hit'])
if __name__=='__main__': unittest.main()
