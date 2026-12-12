import py2exe
from distutils.core import setup

setup(
    name="Py2ExeSetupApp",
    version="1.0.0",
    console=[{"script": "main.py"}],
    options={"py2exe": {"bundle_files": 1}},
)
