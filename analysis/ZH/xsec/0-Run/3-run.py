'''Wrapper to run the measurement pipeline with automated parameters.

Provides:
- Argument parsing for channel (ee/mumu), energy (240/365 GeV), and pipeline stages.
- Temporary config JSON per job to pass cat/ecm/lumi to downstream scripts.
- Batch execution across energies and channels while streaming child output.

Conventions:
- Scripts are executed in nested loops: ecm -> cat -> stage-specific script, then plots/cutflow.

Usage:
    python 3-run.py                                  # Default: all channels, all ecms, stages 2-3
    python 3-run.py --cat ee --ecm 365 --run 1-2-3-4 # All stages including cutflow
    python 3-run.py --cat ee-mumu --ecm 240-365      # Multiple channels and energies
'''

################################
### STANDARD LIBRARY IMPORTS ###
################################

import os, sys, time, subprocess

# Start execution timer
t = time.time()



########################
### ARGUMENT PARSING ###
########################

from parsing import set_log
from zh_xsec.parsing import create_parser
from logger import get_logger
arg = create_parser('3-Measurement').parse_args()
set_log(arg)

LOGGER = get_logger(__name__)



##########################################################
### IMPORT FUNCTIONS AND PARAMETERS FROM CUSTOM MODULE ###
##########################################################

from zh_xsec.userConfig import loc
from tools.utils import timer
from run import log_msg, update_namespace, get_extra_args



################################
### SCRIPT MAP CONFIGURATION ###
################################

# Map pipeline stage number to analysis script names.
script_map = {
    '1': 'pre-selection',    # Stage 1: Apply pre-selection cuts, compute kinematic variables
    '2': 'final-selection',  # Stage 2: Fill measurement histograms with BDT scores
    '3': 'plots',            # Stage 3: Generate distribution plots
    '4': 'cutflow'           # Stage 4: Analyze event yield per cut stage
}

# Map to associate script to command (must match script_map values)
cmds = {'pre-selection':   'fccanalysis run',
        'final-selection': 'fccanalysis final',
        'plots': 'python', 'cutflow': 'python'}



#############################
### SETUP CONFIG SETTINGS ###
#############################

# Expand dash-separated channel and energy values into lists.
cats = arg.cat.split('-')                      # Decay categories: ['ee'] or ['ee', 'mumu']
ecms = [int(e) for e in arg.ecm.split('-')]  # Energies: [240] or [240, 365]

scripts = [script_map[s] for s in arg.run.split('-')]
if 'pre-selection' in scripts and not arg.run_batch:
    LOGGER.warning("You will run 'pre-selection' without --run-batch which is not recommended\n"
                   'Are you sure you want to run the pre-selection on local? [y/n]: ')
    answer = input('Write your answer there: ')
    while answer.lower() not in ['y', 'n', 'yes', 'no']:
        LOGGER.error(f'{answer = } is not an expected answer, choose between [y, n, yes, no]')
        answer = input('Write your answer there: ')
    if answer in ['n', 'no']:
        LOGGER.info('Aborting execution...')
        exit(0)


# Base path for Measurement analysis scripts
path = f'{loc.ROOT}/3-Measurement'

ENV = os.environ.copy()



##########################
### EXECUTION FUNCTION ###
##########################

def main(cat: str, ecm: int, script: str) -> None:
    '''Execute one Measurement pipeline and stream its output.

    Builds the downstream command from the selected parser configuration,
    overrides the current channel and energy, and forwards the resulting
    arguments to the fccanalysis subprocess while piping stdout and stderr
    to the terminal.

    Args:
        cat (str): Lepton channel identifier ('ee', 'mumu' or 'qq').
        ecm (int): Center-of-mass energy in GeV (240 or 365).
        script (str): Stage script name ('pre-selection', 'final-selection', 'plots' or 'cutflow').

    Returns:
        int: Return code from the subprocess.
    '''

    # Log the stage context before launching the subprocess.
    log_msg('▶ STARTING', script, cat=cat, ecm=ecm)

    # Forward only arguments supported by the selected downstream parser.
    stage_args = update_namespace(arg, cat=cat, ecm=ecm)
    parser = {'directory': '3-Measurement', 'script': script}
    extra_args = get_extra_args(stage_args, parser, create_parser)
    result = subprocess.run(cmds[script].split() + [f'{path}/{script}.py'] + extra_args,
                            env=ENV, stdout=sys.stdout, stderr=sys.stderr)

    # Log completion status without changing the subprocess return code.
    status = '✓ COMPLETED' if result.returncode == 0 else '✗ FAILED'
    log_msg(status, script, cat=cat, ecm=ecm)

    return result.returncode


######################
### CODE EXECUTION ###
######################

if __name__ == '__main__':
    try:
        is_there_plots = 'plots' in scripts

        # Nested loops: iterate over energies, channels, and pipeline stages
        for ecm in ecms:
            for cat in cats:
                for script in scripts:
                    if 'plots' in script: continue
                    result = main(cat, ecm, script)
                    if result != 0: sys.exit(result)

            if 'plots' in scripts:
                result = main(arg.cat, ecm, 'plots')
                if result != 0: sys.exit(result)
    except KeyboardInterrupt:
        pass  # Do not show Traceback when doing keyboard interrupt
    except Exception:
        LOGGER.error('Error occured during execution:', exc_info=True)
    finally:
        # Print execution time
        timer(t)
