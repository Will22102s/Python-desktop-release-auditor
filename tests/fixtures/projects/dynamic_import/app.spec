a = Analysis(['main.py'], hiddenimports=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, name='DynamicApp')
