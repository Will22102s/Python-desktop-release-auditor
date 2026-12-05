a = Analysis(['main.py'], datas=[], hiddenimports=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='UnlistedData')
coll = COLLECT(exe, a.binaries, a.datas, name='UnlistedData')
