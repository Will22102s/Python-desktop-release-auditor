from cx_Freeze import Executable, setup

executables = [Executable("main.py")]
setup(
    name="CxFreezeSetupApp",
    version="1.0.0",
    executables=executables,
    options={"build_exe": {"packages": ["json"]}},
)
