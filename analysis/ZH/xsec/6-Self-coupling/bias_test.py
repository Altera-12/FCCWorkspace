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
from tools.utils import load_json, timer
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

params, coeffs = get_params(arg.model), {}
assignments: list[str] = [item.strip() for group in arg.coefficients for item in group.split(',')]

for assignment in assignments:
    try:
        name, value = (part.strip() for part in assignment.split('=', 1))
        value = float(value)
    except ValueError as exc:
        raise ValueError(f'Invalid coefficient {assignment!r}; expected NAME=VALUE') from exc

    if name not in params or name in coeffs or not math.isfinite(value):
        raise ValueError(f'Invalid or repeated coefficient {assignment!r} for {arg.model}')
    coeffs[name] = value

coeffs = {param: coeffs.get(param, 0.0) for param in params}
limits = {'Cphi': 3 if arg.combine else 5, 'CphiD': 0.8 if arg.combine else 2, 'Cbox': 3 if arg.combine else 5}
for name, value in coeffs.items():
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
freeze_bkg  = arg.freeze   # Freeze the backgrounds for the fit
float_bkg   = arg.float    # Make the background float during the fit
systs_procs = {}           # Systematics parameters (to be implemented)

sig_procs_dict = {
    240: get_process_dict(['ZH'], 240, h_decays=H_DECAYS_FIT),
    365: get_process_dict(['ZH'], 365, h_decays=H_DECAYS_FIT),
}
bkg_procs_dict = {
    240: {'*':  get_process_dict(['ZZ', 'WW', 'Zgamma', 'Rare'],       240)},
    365: {'*':  get_process_dict(['ZZ', 'WW', 'Zgamma', 'Rare'],       365),
          'qq': get_process_dict(['ZZ', 'WW', 'Zgamma', 'Rare', 'tt'], 365)},
}

hist_names_dict = {
    'lep': ['zll_recoil_m_fit_high', 'zll_recoil_m_fit_low'],
    'had': ['zqq_m_recoil_m_mva_fit_high_1D', 'zqq_m_recoil_m_mva_fit_low_1D']
}

# Category identifier
cats_template: dict[str, list[str]] = {
    'lep': ['z_cat_high', 'z_cat_low'],
    'had': ['z_cat_high', 'z_cat_low'],
}



#################
### FUNCTIONS ###
#################

def run_fit() -> dict[str, dict[str, float]]:
    for ecm in (240, 365):
        variation = 1 + sum(get_coeff(p, ecm, arg.Lambda, arg.use_NLO) * coeffs[p] for p in params)
        if variation < 0: raise ValueError(f'Injected coefficients produce a negative cross-section at {ecm} GeV')
        
        LOGGER.info(f'{ecm} GeV signal cross-section scale: {variation:.5f}')
        sig_procs = sig_procs_dict.get(ecm, {})
        if not sig_procs: LOGGER.warning('sig_procs is an empty dictionary')

        luminosity = intLumi / (10.8 if ecm == 240 else 3.12) if rescale else intLumi

        for cat in cats:
            bkg_procs = bkg_procs_dict[ecm].get('cat', bkg_procs_dict[ecm]['*'])
            if not bkg_procs: LOGGER.warning('bkg_procs is an empty dictionary')

            hist_names = hist_names_dict['had' if cat=='qq' else 'lep']
            categories = [c.replace('cat', cat) for c in cats_template['had' if cat=='qq' else 'lep']]

            systs_procs = {}

            make_self_datacard(loc.get('HIST_PROC', cat, ecm, sels[cat]), carddir, variation,
                               hist_names, categories, sig_procs, bkg_procs, systs_procs, freeze_bkg, float_bkg, rebin,
                               luminosity, mc_stats, f'_{ecm}_{cat}_signal')

    fit_args = update_namespace(arg, cat=None if (arg.lep or arg.combine) else arg.cat,
                                bias=True, target='signal', sel=arg.sel, timer=False)
    cmd = ['python', 'fit.py'] + get_extra_args(fit_args, {'directory': '6-Self-coupling', 'script': 'fit'}, create_parser)
    ret = run_cmd(cmd, None, Path(__file__).parent, ENV)
    if ret != 0: raise RuntimeError(f'Fit failed with exit code {ret}')

    suffix = '_fitprofiled' if fit_args.do_profile else '_fit'
    filename = 'results_diag_signal.json' if arg.only_diag else f'results{suffix}_signal.json'
    return load_json(resultdir / filename)



##########################
### EXECUTION FUNCTION ###
##########################

def main() -> None:
    import pandas as pd

    resultdir.mkdir(exist_ok=True, parents=True)
    fit, rows = run_fit(), []
    for param in params:
        mu, err, ref = fit[param]['best_fit'], fit[param]['err'], coeffs[param]
        rows.append({'coeff': param, 'injected': ref, 'fitted': mu, 'bias': mu - ref, 'error': err})
        LOGGER.info(f'{param}: injected {ref:.2f}, fitted {mu:.2f}, bias {mu - ref:.2f}')

    pd.DataFrame(rows).to_csv(resultdir / 'bias_results.csv', index=False)
    LOGGER.info(f'Bias results saved at {resultdir / "bias_results.csv"}')

    return None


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