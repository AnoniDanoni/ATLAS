import subprocess
import sys

subprocess.run([sys.executable, '-m', 'PyInstaller', 'ATLAS.spec'], check=True)
