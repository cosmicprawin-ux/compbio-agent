"""Read native OpenMM outputs in a second job and recompute the potential energy."""
import json
import os
from pathlib import Path
import openmm
from openmm import unit

inputs = Path(os.environ['COMPBIO_INPUT_DIR'])
state = openmm.XmlSerializer.deserialize((inputs/'state.xml').read_text())
system = openmm.XmlSerializer.deserialize((inputs/'system.xml').read_text())
original = json.loads((inputs/'result.json').read_text())
integrator = openmm.VerletIntegrator(0.001*unit.picoseconds)
context = openmm.Context(system, integrator, openmm.Platform.getPlatformByName('CPU'),
                         {'Threads':os.environ.get('OMP_NUM_THREADS','1')})
context.setState(state)
energy = context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole)
error = abs(energy-original['final_kj_mol'])
result = {'engine':'OpenMM', 'recomputed_kj_mol':energy, 'energy_difference_kj_mol':error,
          'atoms':system.getNumParticles(), 'scope':'Native state/system readback and numerical consistency'}
Path('analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(result,allow_nan=False))
