import uuid
import json
import os
import re
import sys
from datetime import datetime, timedelta
import threading

# Values under keys like these are written to the context log as "***": the log is a plain file on disk
SECRET_KEY = re.compile(r"token|passw|secret|api[_-]?key|authori[sz]ation|cookie|session|credential|otp", re.I)
MASK = "***"

class ContextManager:
   def __init__(self):
       self.root_id = None
       self.context_dict = {}
       self.log_file_path = None
       self.lock = threading.Lock()  # Safe for concurrent writes in same process
       self._log = []  # the entries of the log file, so a write needs no read

   def start_root(self, testCaseId):
       self.root_id = f"{testCaseId}_{uuid.uuid4().hex[:6]}"
       # a run started by the web app keeps it in its own folder (runDir), not in a ./logs every run shares
       folder = os.path.join(os.getenv("runDir") or ".", "logs")
       os.makedirs(folder, exist_ok=True)
       self.log_file_path = os.path.join(folder, f"context_log_{self.root_id}.json")
       self._log = []
       with open(self.log_file_path, "w", encoding="utf-8") as f:
           json.dump({"root_id": self.root_id, "log": []}, f, indent=2)

   def get_root(self):
       return self.root_id

   def set(self, key, value):
       self.context_dict[(self.root_id, key)] = value
       self._log_operation("set", key, value)

   def get(self, key):
       value = self.context_dict.get((self.root_id, key))
       self._log_operation("get", key, value)
       return value

   def dump(self):
       return {k: v for k, v in self.context_dict.items() if k[0] == self.root_id}

   def _log_operation(self, action, key, value):
       log_entry = {
           "timestamp": datetime.now().isoformat(),
           "action": action,
           "key": key,
           "value": MASK if value is not None and SECRET_KEY.search(str(key)) else value,
           "root_id": self.root_id,
           "caller": self._get_caller()
       }
       if self.log_file_path:
           with self.lock:
               try:
                   self._log.append(log_entry)
                   # the whole text first: a value JSON can't hold is written as its str(), and a failure can't
                   # leave a half-written file behind
                   text = json.dumps({"root_id": self.root_id, "log": self._log}, indent=2, default=str)
                   with open(self.log_file_path, "w", encoding="utf-8") as f:
                       f.write(text)
               except Exception as e:
                   print(f"[ContextManager] Logging error: {e}")

   def _get_caller(self):
       # who called set() or get(): _get_caller <- _log_operation <- set/get <- the caller. (inspect.stack() started
       # one frame short, so every entry named set/get itself, and it read the source of every frame on the stack.)
       try:
           frame = sys._getframe(3)
       except ValueError:
           return {"function": "unknown", "file": "unknown", "line": 0}
       return {
           "function": frame.f_code.co_name,
           "file": os.path.basename(frame.f_code.co_filename),
           "line": frame.f_lineno
       }


   def populateDictionary(self):
       print("\npopulateDictionary")
       self.set('date1', (datetime.now()-timedelta(50)).strftime("%Y-%m-%d"))
       self.set('date2', (datetime.now()-timedelta(70)).strftime("%Y-%m-%d"))
       self.set('date3', (datetime.now()-timedelta(95)).strftime("%Y-%m-%d"))


       print(f"self.dump:\n {self.dump()}")
   

