a = Analysis(['main.py'], hiddenimports=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='BrokenNotes')
coll = COLLECT(exe, a.binaries, a.datas, name='BrokenNotes')
