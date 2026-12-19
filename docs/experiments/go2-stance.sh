set -e
source docs/experiments/classic-env.sh
cd "$(cat log/go2-prefix)"
python3 - <<'PY'
from pathlib import Path
import subprocess
p=Path('src/go2/robots/descriptions/go2_description/xacro/leg.xacro')
original=subprocess.check_output(['git','-C','src/go2','show','HEAD:'+str(p.relative_to('src/go2'))]).decode()
marker='<state_interface name="position"/>'
parts=original.split(marker)
assert len(parts)==4
p.write_text(parts[0]+''.join(f'<state_interface name="position"><param name="initial_value">{angle}</param></state_interface>'+tail for angle,tail in zip([0,1.02,-2.03],parts[1:])))
PY
colcon build --packages-select go2_description
