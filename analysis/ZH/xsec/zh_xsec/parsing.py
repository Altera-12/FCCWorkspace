'''
Centralized argument parsing for FCC analysis scripts.

This module provides flexible, modular argument parsing to avoid duplication
across analysis scripts. Arguments are organized into logical groups that can
be mixed and matched based on each script's needs.

Core principles:
- Minimal base functions with optional parameters
- Only add arguments that a script actually uses
- Easy to extend with new argument groups
- Reduced code duplication through composition

Examples:
    Script-specific parser:
        from package.parsing import create_parser
        parser = create_parser('2-BDT', 'evaluation')
        args = parser.parse_args()

'''

from argparse import ArgumentParser, BooleanOptionalAction, _ArgumentGroup

from parsing import (
    add_plot_args,
    base_parser,
    add_run_argument,
    add_selection_args,
    add_preselection_args,
    add_final_selection_args,
    add_sample_selection_args
)

# ============================================================== #
# FEATURE GROUP BUILDERS (higher-level, feature-specific groups) #
# ============================================================== #

######################################
### 1-MVAINPUTS SPECIFIC ARGUMENTS ###
######################################

#######################
## GENERAL ARGUMENTS ##
#######################

def add_xsec_selection_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add selection options shared by MVA and measurement scripts.'''
    args = group if group is not None else parser.add_argument_group('Selection arguments')
    # Temporary argument
    args.add_argument(
        '--jan',
        action='store_true',
        default=False,
        help="Use Jan's definition of jets"
    )


def add_xsec_sample_selection_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add sample filtering options shared by selection scripts.'''
    args = group if group is not None else parser.add_argument_group('Sample-selection arguments')
    args.add_argument(
        '--only-sig',
        action='store_true',
        default=False,
        help='Only do the pre-selection for the signal processes'
    )
    args.add_argument(
        '--only-bkg',
        action='store_true',
        default=False,
        help='Only do the pre-selection for the background processes'
    )


################################
## SCRIPTS SPECIFIC ARGUMENTS ##
################################

# 1-MVAInputs/final-selection.py specific argument
def add_final_bdt_selection_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add options specific to final-selection scripts.'''
    args = group if group is not None else parser.add_argument_group('Final-selection arguments')
    args.add_argument(
        '--bdt-sel',
        type=str,
        default='',
        help="BDT selection to use, use nominal selection if '' (default: '')"
    )
    args.add_argument(
        '--weight-suffix',
        type=str,
        default='weights',
        metavar='WEIGHT',
        help='BDT cut to use for high/low score region separation (default: weights)'
    )


# 1-MVAInputs/plots.py specific arguments
def add_mva_plot_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add options specific to MVA input plotting.'''
    args = group if group is not None else parser.add_argument_group('Plot arguments')
    args.add_argument(
        '--exclusive-decays',
        action='store_true',
        default=False,
        help='Use wzp6_ee_xxH_Hyy_ecmECM samples instead of wzp6_ee_xxH_ecmECM'
    )
    args.add_argument(
        '--use-rare-bkgs',
        action='store_true',
        default=False,
        help="Include e gamma -> eZ and gaga -> ff processes into 'Rare' background"
    )



################################
### 2-BDT SPECIFIC ARGUMENTS ###
################################

def add_bdt_inputs(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add BDT inputs script specific arguments'''
    args = group if group is not None else parser.add_argument_group('BDT inputs arguments')
    args.add_argument(
        '--all-inputs',
        action='store_true',
        default=False,
        help='Use all the events in each mode for the training (default: False)'
    )
    args.add_argument(
        '--n-max',
        type=int,
        default=2_500_000,
        help='Maximum number of events per mode (default: 2,500,000)'
    )
    args.add_argument(
        '--test-size',
        type=float,
        default=0.5,
        metavar='FRACTION',
        help='Validation/Training splitting fraction (default: 0.5)'
    )

def add_bdt_training(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('BDT training arguments')
    args.add_argument(
        '--use-weights',
        action='store_true',
        default=False,
        help='Use event weighting for BDT training (default: False)'
    )
    args.add_argument(
        '--weight-name',
        type=str,
        default='train_weight',
        metavar='NAME',
        help="Name of the weight used for the BDT training (default: 'train_weight')"
    )


def add_bdt_eval(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add BDT evaluation arguments (metric, tree, optionally check, hl).'''
    args = group if group is not None else parser.add_argument_group('Evaluation arguments')
    args.add_argument(
        '--metric',
        action=BooleanOptionalAction,
        default=True,
        help='Plot metric distributions'
    )
    args.add_argument(
        '--tree',
        action=BooleanOptionalAction,
        default=False,
        help='Plot decision trees'
    )

    args.add_argument(
        '--check',
        action=BooleanOptionalAction,
        default=False,
        help='Plot variable distributions'
    )
    args.add_argument(
        '--hl',
        action=BooleanOptionalAction,
        default=False,
        help='Plot variable distributions for high/low score regions'
    )



########################################
### 3-MEASUREMENT SPECIFIC ARGUMENTS ###
########################################

def add_plots_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add plots arguments (yields, decay, make, scan)'''
    args = group if group is not None else parser.add_argument_group('Plots arguments')
    args.add_argument(
        '--yield',
        dest='yields',
        action=BooleanOptionalAction,
        default=True,
        help='Make yields plots'
    )
    args.add_argument(
        '--decay',
        action=BooleanOptionalAction,
        default=True,
        help='Make Higgs decays only plots'
    )
    args.add_argument(
        '--make',
        action=BooleanOptionalAction,
        default=True,
        help='Make distribution plots',
    )
    args.add_argument(
        '--scan',
        action=BooleanOptionalAction,
        default=False,
        help='Make significance scan plots',
    )
    args.add_argument(
        '--hl',
        action=BooleanOptionalAction,
        default=True,
        help='Include <sel>_high/_low selection to plot'
    )


def add_cutflow_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add cutflow argument (tot)'''
    args = group if group is not None else parser.add_argument_group('Cutflow arguments')
    args.add_argument(
        '--tot',
        action=BooleanOptionalAction,
        default=True,
        help='Include all the Z decays in the cutflow'
    )
    args.add_argument(
        '--kin',
        action=BooleanOptionalAction,
        default=True,
        help='Use events from files with Baseline kinematic cuts already made (smaller files)'
    )
    args.add_argument(
        '--load-json',
        action='store_true',
        help='Plot using previously computed cutflow events from JSON'
    )



####################################
### 4-COMBINE SPECIFIC ARGUMENTS ###
####################################

def add_polarization(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add polarization and luminosity scaling arguments.'''
    args = group if group is not None else parser.add_argument_group('Polarization arguments')
    args.add_argument(
        '--ILC',
        action='store_true',
        default=False,
        help='Scale to ILC luminosity'
    )
    args.add_argument(
        '--polL',
        action='store_true',
        default=False,
        help='Scale to left polarization'
    )
    args.add_argument(
        '--polR',
        action='store_true',
        default=False,
        help='Scale to right polarization'
    )


def add_combine_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Combine arguments')
    args.add_argument(
        '--mc-stats',
        action='store_true',
        default=False,
        help='Include MC statistical uncertainties (default: False)'
    )
    args.add_argument(
        '--rebin',
        type=int,
        default=1,
        help='Histogram rebinning factor (default: 1)'
    )
    args.add_argument(
        '--intLumi',
        type=float,
        default=1.,
        help='Luminosity scaling factor for normalization'
    )
    args.add_argument(
        '--rescale',
        default=False,
        action='store_true',
        help='Rescale the histograms to 1 ab-1 (default: False)'
    )



################################
### 5-FIT SPECIFIC ARGUMENTS ###
################################

#######################
## GENERAL ARGUMENTS ##
#######################

def add_fit_args(
        parser: ArgumentParser,
        npoint_default: int = 100,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Fit arguments')
    args.add_argument(
        '--lep', '--leptonic',
        action='store_true',
        default=False,
        help='Combine the fit for the ee and mumu channel. Do not use with --combine'
    )
    args.add_argument(
        '--combine', '--comb',
        action='store_true',
        default=False,
        help='Combine the fit the for all channel (ee, mumu, qq). Do not use with --lep'
    )
    args.add_argument(
        '--timer',
        action=BooleanOptionalAction,
        default=True,
        help='Display elapsed time'
    )
    args.add_argument(
        '--fastscan',
        action='store_true',
        default=False,
        help='Do a fast scan to check the fit'
    )
    args.add_argument(
        '--skip-setup',
        action='store_true',
        default=False,
        help='Skip the datacard and workspace setup'
    )
    args.add_argument(
        '--only-diag',
        action='store_true',
        default=False,
        help='Only do the diagnostic fit and skip the likelihood scan (decrease the fit precision)'
    )
    args.add_argument(
        '--fast-scan',
        action='store_true',
        default=False,
        help='Do a fast likelihood scan for the second fit'
    )
    args.add_argument(
        '--npoints',
        type=int,
        default=npoint_default,
        help=f'Number of points to do for the likelihood scan (default: {npoint_default})'
    )
    args.add_argument(
        '--rescaled',
        default=False,
        action='store_true',
        help='Rescaled the uncertainties to the nominal luminosity (default: False)'
    )
    args.add_argument(
        '--print',
        action=BooleanOptionalAction,
        default=True,
        help='Suppress uncertainty output'
    )


def add_bias_fit_args(
        parser: ArgumentParser,
        default_target: str = '',
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Fit arguments specific to bias test')
    args.add_argument(
        '--target',
        type=str,
        default=default_target,
        help=f'Target pseudodata (default: "{default_target}")'
    )
    args.add_argument(
        '--bias',
        action='store_true',
        default=False,
        help='Run bias test instead of nominal fit'
    )


###############################
## SCRIPT SPECIFIC ARGUMENTS ##
###############################

def add_fit_plot_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Fit plot arguments')
    args.add_argument(
        "--param",
        default="r",
        help="Parameter to scan (default: r)"
    )
    args.add_argument(
        "--y-cut",
        type=float,
        default=7.0,
        help="Remove points with y > y-cut"
    )
    args.add_argument(
        "--y-max",
        type=float,
        default=-1,
        help="Y-axis maximum"
    )
    args.add_argument(
        '--sig2',
        action='store_true',
        help='Plot 95%% CL'
    )
    args.add_argument(
        '--lep', '--leptonic',
        action='store_true',
        default=False,
        help='Plot the combined leptonic fit'
    )
    args.add_argument(
        '--combine', '--comb',
        action='store_true',
        default=False,
        help='Plot the combined fit'
    )
    args.add_argument(
        '--bias',
        action='store_true',
        default=False,
        help='Plot bias-test likelihood scans'
    )
    args.add_argument(
        '--target',
        type=str,
        default='all',
        help='Bias-test target to plot (default: all)'
    )
    args.add_argument(
        '--timer',
        action=BooleanOptionalAction,
        default=True,
        help='Display elapsed time'
    )
    args.add_argument(
        '--toy',
        action='store_true',
        default=False,
        help='Plot toy-fit results'
    )
    args.add_argument(
        '--only1',
        action='store_true',
        default=False,
        help='Only compute the scan for one target at a time'
    )
    args.add_argument(
        '--which',
        type=str,
        default='',
        choices=['', 'cat', 'ecm', 'sel', 'decay'],
        metavar='PARAMETER',
        help="Choose which parameter to compare ['', 'cat', 'ecm', 'sel', 'decay' (for bias test only)]"
    )


def add_bias_args(
        parser: ArgumentParser,
        default_pert: float = 1.05,
        group: _ArgumentGroup | None = None
) -> None:
    '''Add bias test specific arguments (freeze, float, plot_dc).'''
    args = group if group is not None else parser.add_argument_group('Bias test arguments')
    args.add_argument(
        '--pert',
        type=float,
        default=default_pert,
        help=f'Perturbation/scale factor (default: {default_pert})'
    )
    args.add_argument(
        '--freeze',
        action='store_true',
        default=False,
        help='Freeze background parameters'
    )
    args.add_argument(
        '--float',
        action='store_true',
        default=False,
        help='Float background parameters'
    )
    args.add_argument(
        '--plot_dc',
        action='store_true',
        default=False,
        help='Plot datacard contents'
    )
    args.add_argument(
        '--plot-pseudo',
        action='store_true',
        default=False,
        help='Plot the pseudo-data distributions'
    )
    args.add_argument(
        '--tot',
        action=BooleanOptionalAction,
        default=True,
        help='Include all the Z decays in the bias test (default: True)'
    )
    args.add_argument(
        '--decays',
        type=str,
        default='all',
        help='Higgs decays to use for the bias test (default: all)'
    )
    args.add_argument(
        '--skip-fit',
        action='store_true',
        default=False,
        help='Skip the pseudo-data fit to directly plot the biases'
    )


def add_nlo_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Self-coupling fit specific arguments')
    args.add_argument(
        '--model',
        type=str,
        default='SMEFT_Cphi_Cbox',
        help='Model used to parametrize the cross-section (default: SMEFT_Cphi_Cbox)'
    )
    args.add_argument(
        '--do-profile',
        action='store_true',
        default=False,
        help='Profile the other parameters to do the fit (only available for multi-parameter fit)'
    )

def add_nlo_bias_args(
        parser: ArgumentParser,
        group: _ArgumentGroup | None = None
) -> None:
    args = group if group is not None else parser.add_argument_group('Self-coupling bias test arguments')
    args.add_argument(
        '--coefficients',
        nargs='+',
        default=[],
        metavar='NAME=VALUE',
        help='Injected coefficients as separate or comma-separated NAME=VALUE pairs; unspecified coefficients default to zero'
    )
    args.add_argument(
            '--freeze',
            action='store_true',
            default=False,
            help='Freeze background parameters'
        )
    args.add_argument(
        '--float',
        action='store_true',
        default=False,
        help='Float background parameters'
    )
    args.add_argument(
        '--Lambda',
        type=float,
        default=1.,
        help='Heavy scale of new physics (default: 1 TeV)'
    )
    args.add_argument(
        '--use-NLO',
        action='store_true',
        default=False,
        help='Use the NLO cross-section as bbase for the correction computation'
    )




# ==================================================================#
# FACTORY FUNCTIONS - Compose modular builders for specific scripts #
# ==================================================================#


##############################
### PARSER FOR 1-MVAINPUTS ###
##############################

# Parser for 1-MVAInputs/pre-selection.py
def mva_preselection_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Pre-selection Script',
        include_cat=True, include_ecm=True)
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)

    add_preselection_args(parser)
    return parser

# Parser for 1-MVAInputs/final-selection.py
def mva_final_selection_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Final-selection Script',
        include_cat=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='all')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)

    final_group = parser.add_argument_group('Final-selection arguments')
    add_final_selection_args(parser, final_group)
    return parser

# Parser for 1-MVAInputs/plots.py
def mva_plots_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Plot Script',
        include_cat=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='all')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    plot_group = parser.add_argument_group('Plot arguments')
    add_plot_args(parser, group=plot_group)
    add_mva_plot_args(parser, plot_group)
    return parser



########################
### PARSER FOR 2-BDT ###
########################

# Parser for 2-BDT/process_inputs.py
def bdt_process_input_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'BDT Input Processing Script',
        include_cat=True, cat_default='mumu', include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_bdt_inputs(parser)
    return parser

# Parser for 2-BDT/train_bdt.py
def bdt_training_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'BDT Training Script',
        include_cat=True, cat_default='mumu', include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_bdt_training(parser)
    return parser

# Parser for 2-BDT/evaluation.py
def bdt_evaluation_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'BDT Evaluation Script',
        include_cat=True, cat_default='mumu', include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_bdt_eval(parser)
    add_plot_args(parser, False, False)
    return parser



################################
### PARSER FOR 3-MEASUREMENT ###
################################

# Parser for 3-Measurement/pre-selection.py
def measurement_preselection_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Pre-selection Script',
        include_cat=True, include_ecm=True)
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    add_preselection_args(parser)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)
    return parser

# Parser for 3-Measurement/final-selection.py
def measurement_final_selection_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Final-selection Script',
        include_cat=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='all')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    final_group = parser.add_argument_group('Final-selection arguments')
    add_final_selection_args(parser, final_group)
    add_final_bdt_selection_args(parser, final_group)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)
    return parser

# Parser for 3-Measurement/plots.py
def measurement_plots_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Measurement Plots Script',
        include_cat=True, cat_multi=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_plot_args(parser)
    add_plots_args(parser)
    return parser

# Parser for 3-Measurement/cutflow.py
def measurement_cutflow_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Cutflow Script',
        include_cat=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    add_plot_args(parser)
    add_cutflow_args(parser)
    return parser



############################
### PARSER FOR 4-COMBINE ###
############################

# Parser for 4-Combine/process_histogram.py
def combine_process_histogram_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Histogram Processing Script',
        include_cat=True, cat_multi=True, include_ecm=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_polarization(parser)
    return parser

# Parser for 4-Combine/combine.py
def combine_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Datacard making script',
        include_cat=True, cat_multi=True,
        include_ecm=True, ecm_multi=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_combine_args(parser)
    return parser



########################
### PARSER FOR 5-FIT ###
########################

# Parser for 5-Fit/fit.py
def fit_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Fit Script',
        include_cat=True, allow_empty=True, include_ecm=True,
        include_sel=True, sel_default='Baseline')
    add_fit_args(parser)
    add_bias_fit_args(parser)
    return parser

# Parser for 5-Fit/plots.py
def fit_plots_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Fit Plots Script',
        include_cat=True, cat_multi=True, cat_default='', allow_empty=True,
        include_ecm=True, ecm_multi=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_plot_args(parser, False, False)
    add_fit_plot_args(parser)
    return parser

# Parser for 5-Fit/bias_test.py
def bias_test_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Bias Test Script',
        include_cat=True, allow_empty=True, include_ecm=True,
        include_sel=True, sel_default='Baseline')
    add_combine_args(parser)
    add_polarization(parser)
    add_fit_args(parser)
    add_bias_fit_args(parser, 'bb')
    add_bias_args(parser, 1.05)
    return parser



##################################
### PARSER FOR 6-SELF-COUPLING ###
##################################

# Parser for 6-Self-coupling/fit.py
def self_coupling_fit_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Fit Script',
        include_cat=True, allow_empty=True,
        include_sel=True, sel_default='Baseline')
    add_fit_args(parser, 30)
    add_nlo_args(parser)
    add_bias_fit_args(parser)
    return parser

# Parser for 6-Self-coupling/bias_test.py
def self_coupling_bias_test_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Self-coupling Bias Test Script',
        include_cat=True, allow_empty=True, include_sel=True, sel_default='Baseline')
    add_fit_args(parser, 30)
    add_nlo_args(parser)
    add_combine_args(parser)
    add_nlo_bias_args(parser)
    return parser

# Parser for 6-Self-coupling/plots.py
def self_coupling_plots_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(
        description or 'Fit Plots Script',
        include_cat=True, cat_multi=True, cat_default='', allow_empty=True,
        include_sel=True, sel_multi=True, sel_default='Baseline')
    add_plot_args(parser, False, False)
    add_fit_plot_args(parser)
    add_nlo_args(parser)
    return parser



########################
### PARSER FOR 0-RUN ###
########################

# Parser for 0-Run/1-run.py
def MVAInputs_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run MVA Inputs pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_ecm=True, ecm_multi=True,
                         include_sel=True, sel_multi=True, sel_default='all')
    add_run_argument(parser, 3, '2-3')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)
    
    add_preselection_args(parser)
    add_final_selection_args(parser)
    plot_group = parser.add_argument_group('Plot arguments')
    add_plot_args(parser, group=plot_group)
    add_mva_plot_args(parser, plot_group)
    return parser

# Parser for 0-Run/2-run.py
def BDT_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run BDT training pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_ecm=True, ecm_multi=True,
                         include_sel=True, sel_multi=True)
    add_run_argument(parser, 3, '1-2-3')
    add_bdt_inputs(parser)
    add_bdt_training(parser)
    add_bdt_eval(parser)
    return parser

# Parser for 0-Run/3-run.py
def Measurement_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run Measurement pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_ecm=True, ecm_multi=True,
                         include_sel=True, sel_multi=True, sel_default='all')
    add_run_argument(parser, 4, '2-3')
    selection_group = parser.add_argument_group('Selection arguments')
    add_selection_args(parser, selection_group)
    add_xsec_selection_args(parser, selection_group)
    sample_group = parser.add_argument_group('Sample-selection arguments')
    add_xsec_sample_selection_args(parser, sample_group)
    add_sample_selection_args(parser, sample_group)

    add_preselection_args(parser)

    final_group = parser.add_argument_group('Final-selection arguments')
    add_final_selection_args(parser, final_group)
    add_final_bdt_selection_args(parser, final_group)
    plot_group = parser.add_argument_group('Plots arguments')
    add_plot_args(parser, group=plot_group)
    add_plots_args(parser, plot_group)
    add_cutflow_args(parser)
    return parser

# Parser for 0-Run/4-run.py
def Combine_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run Combine pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_ecm=True, ecm_multi=True,
                         include_sel=True, sel_multi=True)
    add_run_argument(parser, 2, default='1-2')
    add_polarization(parser)
    add_combine_args(parser)
    return parser

# Parser for 0-Run/5-run.py
def Fit_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run Fit pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_ecm=True, ecm_multi=True,
                         include_sel=True, sel_multi=True)
    add_run_argument(parser, 2, '1')
    add_fit_args(parser)
    add_bias_fit_args(parser, 'bb')
    add_bias_args(parser)
    add_combine_args(parser)
    add_polarization(parser)
    return parser

# Parser for 0-Run/6-run.py
def Self_coupling_parser(description: str | None = None) -> ArgumentParser:
    parser = base_parser(description or 'Run Self-coupling pipeline',
                         include_cat=True, cat_multi=True, cat_default='ee-mumu',
                         include_sel=True, sel_multi=True)
    add_run_argument(parser, 2, '1')
    fit_group = parser.add_argument_group('Self-coupling fit arguments')
    add_fit_args(parser, 30, fit_group)
    add_nlo_args(parser, fit_group)
    bias_group = parser.add_argument_group('Self-coupling bias test arguments')
    add_bias_fit_args(parser, group=bias_group)
    add_nlo_bias_args(parser, bias_group)
    add_combine_args(parser)
    return parser



##############################
### GLOBAL PARSER FUNCTION ###
##############################

def create_parser(
        directory: str,
        script: str | None = None,
        description: str | None = None
         ) -> ArgumentParser:
    '''Dispatch to a script parser or aggregate a whole directory parser.'''
    if script is None:
        if directory == '1-MVAInputs':     return MVAInputs_parser(description)
        if directory == '2-BDT':           return BDT_parser(description)
        if directory == '3-Measurement':   return Measurement_parser(description)
        if directory == '4-Combine':       return Combine_parser(description)
        if directory == '5-Fit':           return Fit_parser(description)
        if directory == '6-Self-coupling': return Self_coupling_parser(description)
        raise ValueError(f'Unknown parser directory: {directory}')

    # 1-MVAInputs directory
    if directory == '1-MVAInputs':
        if script == 'pre-selection':   return mva_preselection_parser(description)
        if script == 'final-selection': return mva_final_selection_parser(description)
        if script == 'plots':           return mva_plots_parser(description)

    # 2-BDT directory
    elif directory == '2-BDT':
        if script == 'process_input': return bdt_process_input_parser(description)
        if script == 'train_bdt':     return bdt_training_parser(description)
        if script == 'evaluation':    return bdt_evaluation_parser(description)

    # 3-Measurement directory
    elif directory == '3-Measurement':
        if script == 'pre-selection':   return measurement_preselection_parser(description)
        if script == 'final-selection': return measurement_final_selection_parser(description)
        if script == 'plots':           return measurement_plots_parser(description)
        if script == 'cutflow':         return measurement_cutflow_parser(description)

    # 4-Combine directory
    elif directory == '4-Combine':
        if script == 'process_histogram': return combine_process_histogram_parser(description)
        if script == 'combine':           return combine_parser(description)

    # 5-Fit directory
    elif directory == '5-Fit':
        if script == 'fit':         return fit_parser(description)
        if script == 'bias_test':   return bias_test_parser(description)
        if script == 'plots':       return fit_plots_parser(description)

    # 6-Self-coupling directory
    elif directory == '6-Self-coupling':
        if script == 'fit':   return self_coupling_fit_parser(description)
        if script == 'plots': return self_coupling_plots_parser(description)
        if script == 'bias_test': return self_coupling_bias_test_parser(description)

    raise ValueError(f'Unknown parser script: {directory}/{script}')
