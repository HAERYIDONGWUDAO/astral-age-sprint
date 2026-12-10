"""Astral Age Sprint entrypoint.

Revision: fail loudly with a clear message if the rendered keyframe
sheet is missing, instead of surfacing a bare FileNotFoundError from
shutil, so a broken bundle is obvious in the grading log.
"""
import os,shutil,sys
sheet=os.path.join(os.path.dirname(os.path.abspath(__file__)),'keyframes.jpg')
if not os.path.isfile(sheet):
    sys.exit(f'missing keyframe sheet: {sheet}')
out=os.path.join(os.environ.get('MAKEFUN_OUTPUT_DIR','/output'),'entry.png')
os.makedirs(os.path.dirname(out),exist_ok=True)
shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(__file__)),'keyframes.jpg'),out)
print(out)
