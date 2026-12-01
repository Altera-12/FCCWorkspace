################################
### STANDARD LIBRARY IMPORTS ###
################################

import os

from time import time
from pathlib import Path

# Start timer for performance tracking
t = time()



########################
### ARGUMENT PARSING ###
########################

from parsing import set_log
from zh_xsec.parsing import create_parser
from logger import get_logger
arg = create_parser('5-Fit', 'fit').parse_args()
set_log(arg)

LOGGER = get_logger(__name__)



##########################################################
### IMPORT FUNCTIONS AND PARAMETERS FROM CUSTOM MODULE ###
##########################################################

# Load directory path manager and utilities
from path import PathObj
from zh_xsec.userConfig import loc
loc.set_default_type(Path)
from tools.utils import timer
from run import get_extra_args, update_namespace
from fitting import (
    check_log, get_results,
    save_results, run_cmd, parse_sels
)



###############################
### DIRECTORY CONFIGURATION ###
###############################

# Set category to combined if combining channels
if (arg.cat and arg.lep) or (arg.cat and arg.combine):
    raise ValueError("Cannot use '--cat' and '--lep' or '--combine' at the same time")
if arg.lep and arg.combine:
    raise ValueError("Cannot use '--lep' and '--combine' at the same time")
if arg.lep:     arg.cat = 'leptonic'
if arg.combine: arg.cat = 'combined'

sels, sel = parse_sels(arg.sel, arg.cat, bool(arg.lep or arg.combine))  # arg.sel: shared paths and plots

# Bundle arguments for directory lookup
args = [arg.cat, arg.ecm, ','.join(sorted(set(sels.values())))]

# Map fit mode (nominal vs bias test) to corresponding directory locations
# This allows reusing code for both standard fits and bias test procedures
config = {
    False: {  # Nominal fit (standard measurement)
        'dir':  'FIT_NOMINAL',  # Main working directory
        'dc':   'FIT_CARD',     # Input datacard directory
        'ws':   'FIT_WS',       # Workspace output directory
        'log':  'FIT_LOG',      # Log file directory
        'res':  'FIT_RESULT',   # Fit results output directory
        'scan': 'FIT_SCAN',     # Check the fit stability
        'tp':   '1-nominal',    # Type label for naming
    },
    True: {   # Bias test fit (for testing fit bias)
        'dir':  'FIT_BIAS',   # Bias test working directory
        'dc':   'BIAS_CARD',  # Input biased datacard directory
        'ws':   'BIAS_WS',    # Workspace output directory
        'log':  'BIAS_LOG',   # Log file directory
        'res':  'BIAS_FIT',   # Fit results output directory
        'scan': 'BIAS_SCAN',  # Check the fit stability
        'tp':   '2-bias',     # Type label for naming
    }
}[arg.bias]

# Resolve directory paths based on configuration and arguments
dr:   PathObj = loc.get(config['dir'],  *args)   # Working directory
dc:   PathObj = loc.get(config['dc'],   *args)   # Input datacard directory
ws:   PathObj = loc.get(config['ws'],   *args)   # Workspace directory
log:  PathObj = loc.get(config['log'],  *args)   # Log output directory
res:  PathObj = loc.get(config['res'],  *args)   # Results output directory
scan: PathObj = loc.get(config['scan'], *args)   # Fast scan directory
tp            = config['tp']                          # Type identifier

# Define naming suffixes for file outputs
comb    = '_combined' if arg.combine else ''                     # Combined channel suffix
tar     = f'_{arg.target}' if arg.bias else ''                   # Bias test target suffix (e.g., _bb)

# Define full file paths for workspace, logs, and results
ws_file   = ws  / f'ws{tar}.root'                                   # Workspace file (workspace.root or workspace_bb.root)
diag_file = ws  / f'higgsCombineDiag{tar}.MultiDimFit.mH125.root'   # Diagnostic fit file
fit_file  = ws  / f'higgsCombinezh_xsec{tar}.MultiDimFit.mH125.root'   # Likekihood scan file

log_t2w   = log / f'log_text2workspace{tar}.txt'    # Text2workspace log
log_fscan = log / f'log_fastscan{tar}.txt'          # Scan results log (scan results)
log_diag  = log / f'log_diagnostic{tar}.txt'        # Diagnostic results log (for fit results)
log_fit   = log / f'log_results{tar}_fit.txt'       # Fit  results log (fit results)

# Datacard file definition
dc_nom = dc / f'datacard{tar}{comb}.txt'
dc_ee, dc_mu, dc_qq = (loc.get('FIT', c, arg.ecm, sels[c]) / tp / 'datacard' / f'datacard{tar}.txt' for c in ('ee', 'mumu', 'qq'))

# Set up environment for subprocess calls
ENV = os.environ.copy()

# Create necessary directories if they don't exist
for dir_path in [dc, ws, log, res, scan]:
    dir_path.mkdir(exist_ok=True, parents=True)



####################
### FITTING PART ###
####################

def do_fit(
        dr: PathObj,
        ws: PathObj,
         ) -> int:
    '''Execute the fitting workflow: combine datacards, create workspace, and run fit.

    Two-stage fitting process:
    Stage 1: Quick fit (--algo none) to find best fit point and save RooFitResult
    Stage 2: Grid scan (--algo grid) using result from stage 1 for faster convergence
    '''

    ##########################
    ### COMMANDS DEFINTION ###
    ##########################

    cmd_comb  = ['combineCards.py', f'ee={dc_ee}', f'mumu={dc_mu}']
    cmd_comb += [f'qq={dc_qq}'] if arg.combine else []

    cmd_t2w = ['text2workspace.py', dc_nom, '-v', '10',
               '--X-allow-no-signal', '--X-allow-no-background',
               '--for-fits', '--no-wrappers', '-m', '125', '-o', ws_file]

    cmd_diag = ['combine', ws_file, '-M', 'MultiDimFit', '-m', '125', '-v', '2',
                '--algo', 'singles', '--cl=0.68', '--robustFit=1', '--expectSignal=1',
                '--cminDefaultMinimizerStrategy=0', '--saveWorkspace',
                '--rMin', '0.9', '--rMax', '1.1', '-n', f'Diag{tar}']
    cmd_diag += ['-t', '0'] if arg.bias else ['-t', '-1']

    cmd_fastscan = ['combineTools.py', '-M', 'FastScan', '-w', str(ws_file)+':w']

    cmd_fit = ['combine', diag_file, '-M', 'MultiDimFit', '-m', '125', '-v', '2',
               '--expectSignal=1', '-n', f'zh_xsec{tar}', '-w', 'w', '--snapshotName', 'MultiDimFit',
               '--rMin', '0.9', '--rMax', '1.1', '--alignEdges', '1', '--squareDistPoiStep',
               '--algo', 'grid', '--points', str(arg.npoints), '--skipInitialFit']
    cmd_fit += ['--fastScan'] if arg.fast_scan else []
    cmd_fit += ['-t', '0'] if arg.bias else ['-t', '-1']



    ##########################
    ### COMMANDS EXECUTION ###
    ##########################

    if (arg.lep or arg.combine) and not (arg.skip_setup and dc_nom.exists()):
        channels = 'ee and mumu' if arg.lep else ('ee, mumu and qq' if arg.combine else '')
        LOGGER.info(f'Combining datacards for {channels} channels')
        run_cmd(cmd_comb, dc_nom, None, ENV)
    else:
        LOGGER.info('Skipping the datacards combination')

    if not (arg.skip_setup and ws_file.exists()):
        LOGGER.info('Converting the datacard to RooFit workspace')
        ws_file.unlink(True)
        run_cmd(cmd_t2w, log_t2w, dr, ENV)
    else:
        LOGGER.info('Skipping the RooFit workspace setup')

    if arg.fastscan:
        LOGGER.info('Doing a fast likelyhood scan to check the fit')
        log_fscan.unlink(True)
        run_cmd(cmd_fastscan, log_fscan, scan, ENV)

    LOGGER.info('Doing the diagnostic fit')
    diag_file.unlink(True); log_diag.unlink(True)
    run_cmd(cmd_diag, log_diag, ws, ENV)
    check_log(log_diag)
    res_diag = get_results(diag_file, 'r', 'singles')
    save_results(res_diag, res, arg.print, f'_diag{tar}')

    if arg.only_diag:
        LOGGER.info('Skipping the likelihood scan')
    else:
        LOGGER.info('Doing the likelihood scan')
        fit_file.unlink(True); log_fit.unlink(True)
        run_cmd(cmd_fit, log_fit, ws, ENV)
        res_fit = get_results(fit_file, 'r', 'grid')
        save_results(res_fit, res, arg.print, f'_fit{tar}')

    return 0


######################
### CODE EXECUTION ###
######################

if __name__=='__main__':
    try:
        if not sel:
            raise ValueError('No selection was defined, choose a selection to fit')
        # Execute the fitting pipeline
        ret = do_fit(dr, ws)
        if ret != 0: exit(ret)

        if arg.only_diag: exit(0)

        plot_args = update_namespace(arg, cat=None if (arg.lep or arg.combine) else arg.cat, ecm=str(arg.ecm),
                                     sels=','.join(sorted(set(sels.values()))),
                                     y_cut=100, y_max=7, sig2=True, only1=arg.bias, timer=False)
        cmd = ['python', 'plots.py'] + get_extra_args(
            plot_args, {'directory': '5-Fit', 'script': 'plots'}, create_parser)

        LOGGER.info('Making likelihood scan plots')
        run_cmd(cmd, None, Path(__file__).parent, ENV)

    except KeyboardInterrupt:
        pass  # Do not show Traceback when doing keyboard interrupt
    except Exception:
        LOGGER.error('Error occured during execution', exc_info=True)
    finally:
        # Print execution time if requested
        if arg.timer: timer(t)
