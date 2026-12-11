"""Print JSON for the current offline acceptance run, with each test's result."""
import json
import platform
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode=True
start=datetime.now(timezone.utc)


class Record(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows=[]

    def startTest(self,test):
        super().startTest(test)
        self.started=time.monotonic()
        self.row={"name":test.id(),"status":"PASS"}

    def addFailure(self,test,err):
        super().addFailure(test,err)
        self.row.update(status="FAIL",detail=self._exc_info_to_string(err,test))

    def addError(self,test,err):
        super().addError(test,err)
        self.row.update(status="ERROR",detail=self._exc_info_to_string(err,test))

    def addSkip(self,test,reason):
        super().addSkip(test,reason)
        self.row.update(status="SKIP",detail=reason)

    def addSubTest(self,test,subtest,err):
        super().addSubTest(test,subtest,err)
        if err:
            self.row.update(status="FAIL",detail=str(subtest)+": "+self._exc_info_to_string(err,test))

    def stopTest(self,test):
        self.row["elapsed_seconds"]=round(time.monotonic()-self.started,4)
        self.rows.append(self.row)
        super().stopTest(test)


if __name__=="__main__":
    record=Record()
    unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent),pattern="test_*.py").run(record)
    print(json.dumps(dict(started=start.isoformat(),finished=datetime.now(timezone.utc).isoformat(),
                          python=platform.python_version(),passed=record.wasSuccessful(),tests=record.rows),indent=2))
    sys.exit(0 if record.wasSuccessful() else 1)
