import tkinter as tk, vault,tempfile
from unittest.mock import patch
from pathlib import Path
def inspect(root):
 root.withdraw()
 elements=root.winfo_children()[0].winfo_children()
 entries=[e for e in elements if e.winfo_class()=='TEntry']
 assert len(entries)==2 and all(e.cget('show') and not e.get() for e in entries[:2])
 if not vault.LOCATION.exists():
  entries[0].insert(0,'dummy-rail-secret')
  entries[1].insert(0,'dummy-bus-secret')
  assert len(entries)==2
  next(e for e in elements if e.winfo_class()=='TButton' and e.cget('text')=='암호화 저장').invoke()
 else:
  assert len(entries)==2
  root.destroy()
with tempfile.TemporaryDirectory(dir='.') as t,patch.object(vault,'LOCATION',Path(t)/'test.bin'),patch.object(tk.Tk,'mainloop',inspect):
 vault.edit()
 assert vault.load()['rail']=='dummy-rail-secret'
 vault.edit()
print('Masked entry and reopen PASS')

