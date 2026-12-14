import operate_shared60 as o
print(o.remote(r'''from pathlib import Path
p=next(Path('/workspace/mimickit_trial/venv/lib').glob('python*/site-packages/newton/_src/solvers/mujoco/solver_mujoco.py'))
s=p.read_text();i=s.index('    def step(');print(s[i:i+13000])
'''))
