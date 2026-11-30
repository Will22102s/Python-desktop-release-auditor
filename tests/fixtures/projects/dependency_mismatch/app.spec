a = Analysis(['main.py'], hiddenimports=['pytest'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, name='MismatchApp')
