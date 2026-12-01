"""Minimize a supplied standard protein in implicit solvent with OpenMM.

Supply protein.pdb in the staged inputs. Scientific assumptions: standard protein
residues, retained protein chain, removed crystallographic waters, Amber14/GBn2,
CPU execution. This short minimization is not an equilibrium MD simulation.
"""
import json
import os
from pathlib import Path
import openmm
from openmm import app, unit

source = Path(os.environ['COMPBIO_INPUT_DIR']) / 'protein.pdb'
pdb = app.PDBFile(str(source))
modeller = app.Modeller(pdb.topology, pdb.positions)
modeller.deleteWater()
forcefield = app.ForceField('amber14-all.xml', 'implicit/gbn2.xml')
modeller.addHydrogens(forcefield)
system = forcefield.createSystem(modeller.topology, nonbondedMethod=app.NoCutoff,
                                constraints=app.HBonds)
integrator = openmm.VerletIntegrator(0.001 * unit.picoseconds)
platform = openmm.Platform.getPlatformByName('CPU')
simulation = app.Simulation(modeller.topology, system, integrator, platform,
                            {'Threads': os.environ.get('OMP_NUM_THREADS', '1')})
simulation.context.setPositions(modeller.positions)
simulation.context.applyConstraints(1e-6)
initial = simulation.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole)
simulation.minimizeEnergy(maxIterations=100)
state = simulation.context.getState(getEnergy=True, getPositions=True)
final = state.getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole)
with Path('minimized.pdb').open('w') as out:
    app.PDBFile.writeFile(modeller.topology, state.getPositions(), out)
Path('state.xml').write_text(openmm.XmlSerializer.serialize(state))
Path('system.xml').write_text(openmm.XmlSerializer.serialize(system))
report = {'engine': 'OpenMM', 'version': openmm.__version__, 'platform': platform.getName(),
          'atoms': system.getNumParticles(), 'initial_kj_mol': initial, 'final_kj_mol': final,
          'energy_decrease_kj_mol': initial-final, 'max_iterations': 100,
          'scope': 'Short implicit-solvent protein minimization; not sampling or biological validation'}
Path('result.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
print(json.dumps(report, allow_nan=False))
