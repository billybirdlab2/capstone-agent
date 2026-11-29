import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from protocol import canon, exact, exclusive, inside, loads, wilson


class TestProtocol(unittest.TestCase):
    def test_duplicate_nonfinite_and_unknown(self):
        for raw in ('{"x":1,"x":2}','[Infinity]','[NaN]','[1e500]'):
            with self.assertRaises(ValueError):
                loads(raw)
        with self.assertRaises(ValueError):
            exact({"x":0,"answer":"secret"},"x")
        self.assertEqual(canon({"b":0,"a":None}),b'{"a":null,"b":0}')

    def test_atomic_and_contained(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"data"
            root.mkdir()
            (root/"escape").symlink_to(Path(temp))
            path=inside(root,"safe")
            exclusive(path,b"recorded")
            with self.assertRaises(FileExistsError):
                exclusive(path,b"replacement")
            self.assertEqual(path.read_bytes(),b"recorded")
            for name in ("../private","/etc/passwd","escape/secret",""):
                with self.assertRaises(ValueError):
                    inside(root,name)

    def test_wilson_edges(self):
        self.assertEqual(wilson(0,0),(None,None))
        self.assertEqual(wilson(0,5)[0],0.0)
        self.assertEqual(wilson(5,5)[1],1.0)
        with self.assertRaises(ValueError):
            wilson(6,5)
