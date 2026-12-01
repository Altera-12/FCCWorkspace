################################
### STANDARD LIBRARY IMPORTS ###
################################

import os, sys, json, math, time
from pathlib import Path

t = time.time()



########################
### ARGUMENT PARSING ###
########################

from parsing import set_log
from zh_xsec.parsing import create_parser
from logger import get_logger

arg = create_parser('6-Self-coupling', 'bias_test').parse_args()
set_log(arg)

LOGGER = get_logger(__name__)



##########################################################
### IMPORT FUNCTIONS AND PARAMETERS FROM CUSTOM MODULE ###
##########################################################

from constants import H_DECAYS_FIT
from fitting import parse_sels, run_cmd
from run import get_extra_args, update_namespace
from samples import get_process_dict
from tools.utils import timer
from zh_xsec.func.bias import make_self_datacard
from zh_xsec.func.self_coupling import get_coeff, get_params
from path import PathObj
from zh_xsec.userConfig import loc

loc.set_default_type(Path)



###############################
### CONFIGURATION AND SETUP ###
###############################

if (arg.cat and (arg.lep or arg.combine)) or (arg.lep and arg.combine):
    raise ValueError("Cannot use '--cat', '--lep' and '--combine' together")
if arg.lep:     arg.cat = 'leptonic'
if arg.combine: arg.cat = 'combined'
if not arg.cat: raise ValueError('Choose a category with --cat, --lep or --combine')
if arg.skip_setup: raise ValueError('--skip-setup cannot be used when injecting new bias data')

# Bundle parsed arguments for configuration
sels, sel = parse_sels(arg.sel, arg.cat, bool(arg.lep or arg.combine))
if not sel: raise ValueError('No selection was defined, choose a selection to fit')

cats = ('ee', 'mumu', 'qq') if arg.combine else (('ee', 'mumu') if arg.lep else (arg.cat,))
shared_sel = ','.join(sorted(set(sels.values())))
args = [arg.cat, 0, shared_sel]

carddir:   PathObj = loc.get('COEFF_CARD',   *args)
resultdir: PathObj = loc.get('COEFF_RESULT', *args)

ENV = os.environ.copy()



##################################
### COEFFICIENTS CONFIGURATION ###
##################################

params = get_params(arg.model)
coefficients = {}
assignments = [item.strip() for group in arg.coefficients for item in group.split(',')]
for assignment in assignments:
    try:
        name, value = (part.strip() for part in assignment.split('=', 1))
        value = float(value)
    except ValueError as exc:
        raise ValueError(f'Invalid coefficient {assignment!r}; expected NAME=VALUE') from exc

    if name not in params or name in coefficients or not math.isfinite(value):
        raise ValueError(f'Invalid or repeated coefficient {assignment!r} for {arg.model}')
    coefficients[name] = value

coefficients = {param: coefficients.get(param, 0.0) for param in params}
limits = {'Cphi': 3 if arg.combine else 5, 'CphiD': 0.8 if arg.combine else 2, 'Cbox': 3 if arg.combine else 5}
for name, value in coefficients.items():
    if not -limits[name] < value < limits[name]:
        raise ValueError(f'{name}={value} is outside the fit range (-{limits[name]}, {limits[name]})')
if len(params) > 2:
    LOGGER.warning('Two energies cannot independently constrain more than two Wilson coefficients')



#############################
### SETUP CONFIG SETTINGS ###
#############################

mc_stats = arg.mc_stats    # Include MC statistical uncertainties (default: False)
rebin    = arg.rebin       # Histogram rebinning factor (1 = no rebinning)
intLumi  = arg.intLumi     # Luminosity scaling factor for normalization
rescale  = arg.rescale     # Rescale histograms to the nominal luminosity



#################
### FUNCTIONS ###
#################

def run_fit() -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    for ecm in (240, 365):
        variation = 1 + sum(get_coeff(param, ecm, arg.Lambda, arg.use_NLO) * coefficients[param] for param in params)
        if variation < 0:
            raise ValueError(f'Injected coefficients produce a negative cross-section at {ecm} GeV')
        LOGGER.info(f'{ecm} GeV signal cross-section scale: {variation:.3f}')
        sig_procs = get_process_dict(['ZH'], ecm, h_decays=H_DECAYS_FIT)
        for cat in cats:
            bkgs = ['WW', 'ZZ', 'Zgamma', 'Rare'] + (['tt'] if cat == 'qq' and ecm == 365 else [])
            bkg_procs = get_process_dict(bkgs, ecm)
            hist_names = (['zqq_m_recoil_m_mva_fit_high_1D', 'zqq_m_recoil_m_mva_fit_low_1D']
                          if cat == 'qq' else ['zll_recoil_m_fit_high', 'zll_recoil_m_fit_low'])
            luminosity = intLumi / (10.8 if ecm == 240 else 3.12) if rescale else intLumi
            make_self_datacard(loc.get('HIST_PROC', cat, ecm, sels[cat]), carddir, variation,
                               hist_names, [f'z_{cat}_high', f'z_{cat}_low'], sig_procs, bkg_procs,
                               rebin, luminosity, mc_stats, f'_{ecm}_{cat}_signal')

    fit_args = update_namespace(arg, cat=None if (arg.lep or arg.combine) else arg.cat,
                                bias=True, target='signal', sel=arg.sel, timer=False, do_profile=True)
    cmd = ['python', 'fit.py'] + get_extra_args(
        fit_args, {'directory': '6-Self-coupling', 'script': 'fit'}, create_parser)
    ret = run_cmd(cmd, None, Path(__file__).parent, ENV)
    if ret != 0: raise RuntimeError(f'Fit failed with exit code {ret}')

    with (resultdir / 'results_diag_signal.json').open() as result_file:
        result = json.load(result_file)
    if arg.only_diag:
        errors = result
    else:
        suffix = '_fitprofiled' if fit_args.do_profile else '_fit'
        with (resultdir / f'results{suffix}_signal.json').open() as result_file:
            errors = json.load(result_file)
    return result, errors



##########################
### EXECUTION FUNCTION ###
##########################

def main() -> None:
    import pandas as pd

    resultdir.mkdir(exist_ok=True, parents=True)
    result, errors = run_fit()
    rows = []
    for param in params:
        fitted = result[param]['best_fit']
        rows.append({'coefficient': param, 'injected': coefficients[param],
                     'fitted': fitted, 'bias': fitted - coefficients[param], 'error': errors[param]['err']})
        LOGGER.info(f'{param}: injected {coefficients[param]:.2f}, fitted {fitted:.2f}, '
                    f'bias {fitted - coefficients[param]:.2f}')

    pd.DataFrame(rows).to_csv(resultdir / 'bias_results.csv', index=False)
    LOGGER.info(f'Bias results saved at {resultdir / "bias_results.csv"}')


######################
### CODE EXECUTION ###
######################

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception:
        LOGGER.error('Error occured during execution', exc_info=True)
        raise
    finally:
        if arg.timer: timer(t)