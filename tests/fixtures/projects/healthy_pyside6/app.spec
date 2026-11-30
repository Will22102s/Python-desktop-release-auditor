a = Analysis(['src/acme_notes/main.py'], hiddenimports=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='AcmeNotes')
coll = COLLECT(exe, a.binaries, a.datas, name='AcmeNotes')
