"""Current-user Windows DPAPI. No key export or clipboard operations."""
import os,ctypes as c,json,re,tempfile
from pathlib import Path
from ctypes import wintypes as w
LOCATION=Path(os.environ['LOCALAPPDATA'])/'JongnoMini'/'settings.dpapi'
class Blob(c.Structure):
 _fields_=[('size',w.DWORD),('ptr',c.c_void_p)]
def transform(raw,encrypt):
 buf=c.create_string_buffer(raw)
 inp=Blob(len(raw),c.addressof(buf));out=Blob()
 fn=c.windll.crypt32.CryptProtectData if encrypt else c.windll.crypt32.CryptUnprotectData
 fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,w.DWORD,c.POINTER(Blob)]
 fn.restype=w.BOOL
 try:
  if not fn(c.byref(inp),None,None,None,None,1,c.byref(out)):raise OSError('DPAPI failed')
  return c.string_at(out.ptr,out.size)
 finally:
  c.memset(c.addressof(buf),0,len(buf))
  if out.ptr:
   c.memset(out.ptr,0,out.size)
   c.windll.kernel32.LocalFree(c.c_void_p(out.ptr))
def load():
 if not LOCATION.exists():return {}
 return json.loads(transform(LOCATION.read_bytes(),False))
def save(values):
 enc=transform(json.dumps(values).encode(),True)
 LOCATION.parent.mkdir(exist_ok=True,parents=True)
 with tempfile.NamedTemporaryFile(dir=LOCATION.parent,delete=False) as f:
  f.write(enc)
 os.replace(f.name,LOCATION)
def edit():
 import tkinter as tk
 from tkinter import ttk,messagebox
 root=tk.Tk();root.title('종로5가  |  교통 인증키 금고');root.resizable(False,False)
 box=ttk.Frame(root,padding=22);box.pack()
 def text(s,r):ttk.Label(box,text=s).grid(row=r,column=0,columnspan=3,sticky='w',pady=6)
 text('서울시 두 API는 HTTP로 키를 전송합니다. 키를 비워 두면 기존 값을 유지합니다.',0)
 try:old=load()
 except Exception:
  messagebox.showerror('금고 오류','저장된 설정을 열 수 없습니다. 저장한 Windows 계정을 확인하세요.');root.destroy();return
 fields={}
 for row,(key,title) in enumerate([('rail','지하철 인증키'),('precision','공공데이터포털 키')],1):
  secret=row<=2
  ttk.Label(box,text=title).grid(row=row,column=0,sticky='w')
  e=ttk.Entry(box,width=34,show='●' if secret else '',exportselection=False)
  e.grid(row=row,column=1,pady=6,padx=10)
  if secret:
   for event in ['<<Copy>>','<<Cut>>']:e.bind(event,lambda evt:'break')
  else:e.insert(0,old.get(key,'1100000000'))
  fields[key]=e
  ttk.Label(box,text=('등록됨' if old.get(key) else '미등록') if secret else '서울 기본값').grid(row=row,column=2)
 text('키는 저장 후 표시되지 않습니다. 저장하면 실행 중인 뷰어가 다음 조회 때 적용합니다.',5)
 def submit():
  d={k:e.get().strip() for k,e in fields.items()}
  for k in ('rail','precision'):
   if not d[k]:d[k]=old.get(k,'')
  d={**old,**d}
  try:save(d)
  except Exception:messagebox.showerror('저장 실패','Windows 금고를 저장할 수 없습니다.');return
  root.destroy()
 def clear():
  if messagebox.askyesno('등록 해제','저장된 인증키와 노선 정보를 모두 지울까요?'):
   LOCATION.unlink(missing_ok=True);root.destroy()
 ttk.Button(box,text='등록 해제',command=clear).grid(row=6,column=0)
 ttk.Button(box,text='암호화 저장',command=submit).grid(row=6,column=2)
 root.mainloop()
if __name__=='__main__':edit()
