################################
### STANDARD LIBRARY IMPORTS ###
################################

from zh_xsec.func.self_coupling import get_params, to_kappa
from run import get_extra_args, update_namespace
from fitting import (
    save_results, run_cmd, parse_sels,
    get_results, get_grid_number, check_log
)
from tools.utils import timer
from zh_xsec.userConfig import loc
from path import PathObj
from logger import get_logger
from zh_xsec.parsing import create_parser
from parsing import set_log
import os

from time import time
from pathlib import Path

# Start timer for performance tracking
t = time()


########################
### ARGUMENT PARSING ###
########################

arg = create_parser('6-Self-coupling', 'fit').parse_args()
set_log(arg)

LOGGER = get_logger(__name__)


##########################################################
### IMPORT FUNCTIONS AND PARAMETERS FROM CUSTOM MODULE ###
##########################################################

# Load directory path manager and utilities
loc.set_default_type(Path)


###############################
### VARIABLES CONFIGURATION ###
###############################

# Get the fitted parameters
params: list[str] = get_params(arg.model)
expected = ','.join(f'{p}=0' for p in params)

ranges = {'tight': {'Cphi': '-3,3', 'CphiD': '-0.8,0.8', 'Cbox': '-3,3'},
          'loose': {'Cphi': '-5,5', 'CphiD': '-2,2',     'Cbox': '-5,5'}}
param_ranges = ':'.join(
    f'{p}={ranges["tight" if arg.combine else "loose"][p]}' for p in params)


###############################
### DIRECTORY CONFIGURATION ###
###############################

# Set category to combined if combining channels
if (arg.cat and arg.lep) or (arg.cat and arg.combine):
    raise ValueError(
        "Cannot use '--cat' and '--lep' or '--combine' at the same time")
if arg.lep and arg.combine:
    raise ValueError("Cannot use '--lep' and '--combine' at the same time")
if arg.lep:
    arg.cat = 'leptonic'
if arg.combine:
    arg.cat = 'combined'

sels, sel = parse_sels(arg.sel, arg.cat, bool(arg.lep or arg.combine))

# Bundle arguments for directory lookup
args = [arg.cat, 0, ','.join(sorted(set(sels.values())))]

# Map fit mode (nominal vs bias test) to corresponding directory locations
# This allows reusing code for both standard fits and bias test procedures
config = {
    False: {  # Nominal fit (standard measurement)
        'dir':  'SELF',          # Main working directory
        'dc':   'SELF_CARD',     # Input datacard directory
        'ws':   'SELF_WS',       # Workspace output directory
        'log':  'SELF_LOG',      # Log file directory
        'res':  'SELF_RESULT',   # Fit results output directory
        'scan': 'SELF_SCAN',     # Check the fit stability
        'tp':   '1-nominal',     # Type label for naming
    },
    True: {   # Bias test fit (for testing fit bias)
        'dir':  'COEFF',        # Bias test working directory
        'dc':   'COEFF_CARD',   # Input biased datacard directory
        'ws':   'COEFF_WS',     # Workspace output directory
        'log':  'COEFF_LOG',    # Log file directory
        'res':  'COEFF_RESULT',  # Fit results output directory
        'scan': 'COEFF_SCAN',   # Check the fit stability
        'tp':   '2-bias',       # Type label for naming
    }
}[arg.bias]

# Resolve directory paths based on configuration and arguments
dr:   PathObj = loc.get(config['dir'],  *args)   # Working directory
dc:   PathObj = loc.get(config['dc'],   *args)   # Input datacard directory
ws:   PathObj = loc.get(config['ws'],   *args)   # Workspace directory
log:  PathObj = loc.get(config['log'],  *args)   # Log output directory
res:  PathObj = loc.get(config['res'],  *args)   # Results output directory
scan: PathObj = loc.get(config['scan'], *args)   # Fast scan directory
tp = config['tp']                          # Type identifier

# Define full file paths for workspace, logs, and results
tar = f'_{arg.target}' if arg.bias else ''
ws_file = ws / f'ws{tar}.root'  # Workspace file
# Diagnostic fit file
diag_file = ws / \
    f'higgsCombineDiag_{"_".join(params)}{tar}.MultiDimFit.mH125.root'
# Likelihood scan file
fit_file = ws / \
    f'higgsCombineXsec_{"_".join(params)}{tar}.MultiDimFit.mH125.root'

# Text2workspace log
log_t2w = log / f'text2workspace_{"_".join(params)}.log'
# Scan results log (scan results)
log_fscan = log / f'fastscan_{"_".join(params)}.log'
# Diagnostic results log (for fit results)
log_diag = log / f'diagnostic_{"_".join(params)}.log'
# Fit results log (fit results)
log_fit = log / f'results_fit_{"_".join(params)}.log'

# Datacard file definition
dc_nom = dc / ('datacard' + tar +
               ('_combined' if arg.combine else '') + '.txt')
cats = ('ee', 'mumu', 'qq') if arg.combine else (
    ('ee', 'mumu') if arg.lep else (arg.cat,))
cards = {f'{e}_{cat}': (dc / f'datacard_{ecm}_{cat}{tar}.txt' if arg.bias
                        else loc.get('FIT_CARD', cat, ecm, sels[cat]) / 'datacard.txt')
         for e, ecm in (('low', 240), ('high', 365)) for cat in cats}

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
    '''Execute the fitting workflow: combine datacards, create workspace, and run fit.'''

    ##########################
    ### COMMAND DEFINITION ###
    ##########################

    cmd_dc = ['combineCards.py'] + \
        [f'{label}={card}' for label, card in cards.items()]

    cmd_t2w = ['text2workspace.py', dc_nom, '-v', '2', '-P', f'zh_xsec.func.self_coupling:{arg.model}',
               '--X-allow-no-signal', '--X-allow-no-background', '--for-fits', '--no-wrappers',
               '-m', '125', '-o', ws_file]

    cmd_fastscan = ['combineTool.py', '-M',
                    'FastScan', '-w', str(ws_file)+':w']

    cmd_diag = ['combine', ws_file, '-M', 'MultiDimFit', '-m', '125', '-t', '0' if arg.bias else '-1', '-v', '2', '-n', f'Diag_{"_".join(params)}{tar}',
                '--algo', 'singles', '--cl=0.68', '--cminDefaultMinimizerStrategy=0', '--saveWorkspace',
                '--setParameters', expected, '--setParameterRanges', param_ranges, '--robustFit=1']

    cmd_fit = ['combine', diag_file, '-M', 'MultiDimFit', '-m', '125', '-v', '2', '-t', '0' if arg.bias else '-1', '-n', f'Xsec_{"_".join(params)}{tar}',
               '--setParameters', expected, '--setParameterRanges', param_ranges, '-w', 'w',
               '--snapshotName', 'MultiDimFit', '--squareDistPoiStep', '--autoRange', '7', '--skipInitialFit',
               '--algo', 'grid', '--alignEdges', '1', '--points', f'{get_grid_number(arg.npoints, params)}']
    cmd_fit += ['--fastScan'] if arg.fast_scan else []

    #########################
    ### COMMAND EXECUTION ###
    #########################

    if not (arg.skip_setup and dc_nom.exists()):
        LOGGER.info('Combining datacards from 240 and 365 GeV channels')
        missing = [str(card) for card in cards.values() if not card.exists()]
        if missing:
            raise FileNotFoundError(
                'Missing input datacards: ' + ', '.join(missing))
        ret = run_cmd(cmd_dc, dc_nom, None, ENV)
        if ret != 0:
            return ret
    else:
        LOGGER.info('Skipping the datacards combination')

    if not (arg.skip_setup and ws_file.exists()):
        LOGGER.info('Converting the datacard to RooFit workspace')
        ws_file.unlink(True)
        ret = run_cmd(cmd_t2w, log_t2w, dr, ENV)
        if ret != 0:
            return ret
    else:
        LOGGER.info('Skipping the RooFit workspace setup')

    if arg.fastscan:
        LOGGER.info('Doing a fast likelyhood scan to check the fit')
        log_fscan.unlink(True)
        run_cmd(cmd_fastscan, log_fscan, scan, ENV)

    LOGGER.info('Doing the diagnostic fit')
    diag_file.unlink(True)
    log_diag.unlink(True)
    ret = run_cmd(cmd_diag, log_diag, ws, ENV)
    if ret != 0:
        return ret
    check_log(log_diag)
    res_diag = get_results(diag_file, params, 'singles')
    save_results(res_diag, res, arg.print, f'_diag{tar}')
    to_kappa(res_diag, res, f'_diag_{"_".join(params)}{tar}')

    if arg.only_diag:
        LOGGER.info('Skipping the likelihood scan')
    else:
        LOGGER.info('Doing the likelihood scan')
        fit_file.unlink(True)
        log_fit.unlink(True)
        ret = run_cmd(cmd_fit, log_fit, ws, ENV)
        if ret != 0:
            return ret
        res_fit = get_results(fit_file, params, 'grid', arg.do_profile)
        save_results(res_fit, res, arg.print, f'_fit' +
                     ('profiled' if arg.do_profile else '')+tar)
        to_kappa(res_fit, res, f'_fit_{"_".join(params)}{tar}')

    return 0


######################
### CODE EXECUTION ###
######################

if __name__ == '__main__':
    try:
        # Execute the fitting pipeline
        ret = do_fit(dr, ws)
        if ret != 0:
            exit(ret)

        if arg.only_diag:
            exit(0)
        plot_args = update_namespace(arg, cat=None if (arg.lep or arg.combine) else arg.cat,
                                     sels=','.join(sorted(set(sels.values()))),
                                     sig2=True, timer=False, param='-'.join(params), y_cut=100, y_max=7)
        cmd = ['python', 'plots.py'] + get_extra_args(
            plot_args, {f'directory': '6-Self-coupling', 'script': 'plots'}, create_parser)
        LOGGER.info('Making likelihood scan plots')
        run_cmd(cmd, None, Path(__file__).parent, ENV)

    except KeyboardInterrupt:
        pass  # Do not show Traceback when doing keyboard interrupt
    except Exception:
        LOGGER.error('Error occured during execution', exc_info=True)
    finally:
        # Print execution time if requested
        if arg.timer:
            timer(t)
