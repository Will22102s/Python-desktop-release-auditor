a = Analysis(['main.py'], datas=[('assets', 'assets')], hiddenimports=[])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name='HealthyResources')
coll = COLLECT(exe, a.binaries, a.datas, name='HealthyResources')
