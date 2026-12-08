"""Leptonic channel preselection and training functions.

Provides complete workflow for building Z->ll candidates in ee and mumu channels:
- Collection aliasing and baseline lepton selection
- Z boson reconstruction with recoil mass computation
- Angular correlations and kinematic observables
- Cutflow tracking for event selection efficiency

Functions:
- `_setup_alias()`: Define collection aliases for leptons and MC truth.
- `_lesp_properties()`: Baseline lepton kinematics and isolation cuts.
- `_recoil_builder()`: Z candidate construction with H->ll veto.
- `_Z_kinematics()`: Z boson four-vector and recoil quantities.
- `_lead_sub_properties()`: Leading/subleading lepton ordering.
- `_additional_variables()`: Angular, energy, and discriminant variables.
- `_cutflow()`: Event count bookkeeping.
- `training_ll()`: Build training dataframe (no cutflow).
- `presel_ll()`: Apply preselection with full cutflow chain.
"""

from typing import TYPE_CHECKING, Union
if TYPE_CHECKING:
    import ROOT

from .helper import setup_alias, cutflow



########################
### HELPER FUNCTIONS ###
########################

def lesp_properties(df: 'ROOT.ROOT.RDataFrame',
                    ecm: int,
                    test: bool
                    ) -> 'ROOT.ROOT.RDataFrame':
    """Define baseline lepton collections and isolation selections.

    Computes lepton kinematics (p, theta, phi) for all leptons before and after
    momentum cut (p > 20 GeV). Applies cone isolation (0.01 < dR < 0.5) and
    selects isolated leptons (Irel < 0.25) for downstream analysis.

    Args:
        df: RDataFrame-like object with reconstructed particles.

    Returns:
        The dataframe with baseline lepton collections and kinematic properties:
        - All leptons: leps_all, leps_all_p, leps_all_theta, leps_all_phi, leps_all_iso
        - Selected leptons: leps, leps_p, leps_theta, leps_phi, leps_iso
        - Isolated leptons: leps_sel_iso with count leps_sel_no
    """
    # Define all lepton properties (before cuts)
    df = df.Define('leps_all',     'FCCAnalyses::ReconstructedParticle::get(Lepton0, ReconstructedParticles)')
    df = df.Define('leps_all_iso', 'FCCAnalyses::coneIsolation(0.01, 0.5)(leps_all, ReconstructedParticles)')

    if ecm == 240:
        df = df.Define('leps_fsr', 'FCCAnalyses::recoverFSR(leps_all, Photon0, ReconstructedParticles, leps_all_iso, 1, 3.08, 1.80)')
    elif ecm == 365:
        df = df.Define('leps_fsr', 'FCCAnalyses::recoverFSR(leps_all, Photon0, ReconstructedParticles, leps_all_iso, 0, 0.25, 0.95)')
    else:
        raise ValueError(f'{ecm = } not supported, choose between [240, 365]')

    # Apply momentum cut (p > 20 GeV) to reduce soft backgrounds
    if test:
        df = df.Define('leps', 'FCCAnalyses::ReconstructedParticle::sel_p(20)(leps_all)')
    else:
        df = df.Define('leps', 'FCCAnalyses::ReconstructedParticle::sel_p(20)(leps_fsr)')
    df = df.Define('leps_q',   'FCCAnalyses::ReconstructedParticle::get_charge(leps)')
    df = df.Define('leps_no',  'FCCAnalyses::ReconstructedParticle::get_n(leps)')
    df = df.Define('leps_iso', 'FCCAnalyses::coneIsolation(0.01, 0.5)(leps, ReconstructedParticles)')

    # Select isolated leptons: Irel < 0.25 (relative isolation ratio)
    df = df.Define('leps_iso_sel', 'FCCAnalyses::sel_isol(0.25)(leps, leps_iso)')
    df = df.Define('leps_iso_no',  'leps_iso_sel.size()')
    return df


def recoil_builder(df: 'ROOT.ROOT.RDataFrame',
                   ecm: int
                   ) -> 'ROOT.ROOT.RDataFrame':
    """Build Z candidates and veto Higgs-like leptons.

    Two-step Z reconstruction: First veto H->ll (mass 125±3 GeV), then build best
    Z candidate from remaining leptons using mass~91.2 GeV and recoil~125 GeV.
    Removes Z leptons from full particle collection for subsequent calculations.

    Args:
        df: RDataFrame-like object containing lepton collections.
        ecm (int): Center-of-mass energy in GeV used for resonance builder.

    Returns:
        The dataframe with Z candidate (zll), constituent leptons (zll_leps),
        and particle collection excluding leptons (rps_no_leps).
    """
    # Veto H->mumu/ee candidate leptons (mass window: 125 ± 3 GeV)
    df = df.Define('zbuilder_result_Hll', f'FCCAnalyses::resonanceBuilder_mass_recoil(125, 91.2, 0.4, {ecm}, false)'
                   '(leps, MCRecoAssociations0, MCRecoAssociations1, ReconstructedParticles, Particle, Particle0, Particle1)')
    df = df.Define('zll_Hll',        'Vec_rp{zbuilder_result_Hll[0]}')                         # the Z
    df = df.Define('zll_leps_Hll',   'Vec_rp{zbuilder_result_Hll[1],zbuilder_result_Hll[2]}')  # the leptons
    df = df.Define('zll_leps_dummy', 'Vec_rp{}')  # placeholder for empty vector
    df = df.Define('zll_Hll_m',      'FCCAnalyses::ReconstructedParticle::get_mass(zll_Hll)[0]')
    # Remove H-candidate leptons if reconstructed mass falls in Higgs window
    df = df.Define('leps_to_remove', 'return (zll_Hll_m > (125-3) && zll_Hll_m < (125+3)) ? zll_leps_Hll : zll_leps_dummy')
    df = df.Define('leps_good',      'FCCAnalyses::ReconstructedParticle::remove(leps, leps_to_remove)')

    # Build Z resonance from good leptons (mass ~ 91.2 GeV, recoil ~ 125 GeV)
    # resonanceBuilder returns: [0] di-lepton system, [1,2] individual leptons
    df = df.Define('zbuilder_result', f'FCCAnalyses::resonanceBuilder_mass_recoil(91.2, 125, 0.4, {ecm}, false)'
                   '(leps_good, MCRecoAssociations0, MCRecoAssociations1, ReconstructedParticles, Particle, Particle0, Particle1)')
    df = df.Define('zll',          'Vec_rp{zbuilder_result[0]}')                     # the Z
    df = df.Define('zll_leps',     'Vec_rp{zbuilder_result[1],zbuilder_result[2]}')  # the leptons
    df = df.Define('zll_category', 'FCCAnalyses::polarAngleCategorization(0.8, 2.34)(zll_leps)')
    return df


def Z_kinematics(df: 'ROOT.ROOT.RDataFrame',
                 ecm: int
                 ) -> 'ROOT.ROOT.RDataFrame':
    """Compute Z-boson kinematics and recoil mass.

    Extracts Z four-vector properties (mass, momentum, angles) and computes
    recoil mass (Higgs candidate). Categorizes Z leptons by polar angle for
    geometric classification.

    Args:
        df: RDataFrame-like object containing a Z candidate (zll).
        ecm (int): Center-of-mass energy in GeV.

    Returns:
        The dataframe with Z properties (zll_m, zll_p, zll_pT, zll_theta, zll_phi),
        recoil mass (zll_recoil_m).
    """
    # Z boson kinematics
    df = df.Define('zll_m',        'FCCAnalyses::ReconstructedParticle::get_mass(zll)[0]')
    df = df.Define('zll_p',        'FCCAnalyses::ReconstructedParticle::get_p(zll)[0]')
    df = df.Define('zll_pT',       'FCCAnalyses::ReconstructedParticle::get_pt(zll)[0]')
    df = df.Define('zll_costheta', 'FCCAnalyses::get_costheta(zll)[0]')

    # Recoil mass: invariant mass of system recoiling against Z (Higgs candidate)
    df = df.Define('zll_recoil',  f'FCCAnalyses::ReconstructedParticle::recoilBuilder({ecm})(zll)')
    df = df.Define('zll_recoil_m', 'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil)[0]')

    return df


def lead_sublead_properties(df: 'ROOT.ROOT.RDataFrame'
                            ) -> 'ROOT.ROOT.RDataFrame':
    """Extract leading/subleading lepton kinematics ordered by momentum.

    Identifies and indexes the higher/lower momentum leptons from Z decay,
    extracting their individual kinematic properties for MVA training and
    analysis-level discriminants.

    Args:
        df: RDataFrame-like object containing Z-lepton four-vectors (zll_leps).

    Returns:
        The dataframe with leading/subleading lepton indices and properties:
        leading_p, leading_pT, leading_theta, leading_phi and subleading equivalents.
    """
    # Individual Z lepton kinematics with leading/subleading ordering by momentum
    df = df.Define('zll_leps_p',        'FCCAnalyses::ReconstructedParticle::get_p(zll_leps)')
    df = df.Define('zll_leps_pT',       'FCCAnalyses::ReconstructedParticle::get_pt(zll_leps)')
    df = df.Define('zll_leps_costheta', 'FCCAnalyses::get_costheta(zll_leps)')
    # Identify which lepton has higher momentum
    df = df.Define('leading_p_idx',    '(zll_leps_p[0] > zll_leps_p[1]) ? 0 : 1')
    df = df.Define('subleading_p_idx', '(zll_leps_p[0] > zll_leps_p[1]) ? 1 : 0')

    # Extract leading/subleading properties
    df = df.Define('leading_p',        'zll_leps_p[leading_p_idx]')
    df = df.Define('leading_pT',       'zll_leps_pT[leading_p_idx]')
    df = df.Define('leading_costheta', 'zll_leps_costheta[leading_p_idx]')

    df = df.Define('subleading_p',        'zll_leps_p[subleading_p_idx]')
    df = df.Define('subleading_pT',       'zll_leps_pT[subleading_p_idx]')
    df = df.Define('subleading_costheta', 'zll_leps_costheta[subleading_p_idx]')
    return df


def additional_variables(df: 'ROOT.ROOT.RDataFrame',
                         ecm: int
                         ) -> 'ROOT.ROOT.RDataFrame':
    """Compute angular correlations, energy observables, and kinematic discriminants.

    Calculates three-body kinematics (acoplanarity, acolinearity, deltaR between
    leptons), Higgsstrahlungness discriminant from Z/recoil masses, and missing
    energy quantities for identifying Z+missing energy backgrounds.

    Args:
        df: RDataFrame-like object with Z candidate and remaining particles.
        ecm (int): Center-of-mass energy in GeV.

    Returns:
        The dataframe with angular variables (acoplanarity, acolinearity, deltaR),
        Higgsstrahlungness (H), visible/missing energy (visibleEnergy, missingMass),
        and missing energy angle (cosTheta_miss).
    """
    # Angular correlation variables
    df = df.Define('acoplanarity', 'FCCAnalyses::acoplanarity(zll_leps)')
    df = df.Define('acolinearity', 'FCCAnalyses::acolinearity(zll_leps)')
    df = df.Define('acopolarity',  'FCCAnalyses::acopolarity(zll_leps)')
    df = df.Define('deltaR',       'FCCAnalyses::deltaR(zll_leps)')

    # Higgsstrahlungness: discriminant from Z mass and recoil mass ratio
    # Favors Z-strahlung topology (H recoiling against Z) over other processes
    df = df.Define('H', 'FCCAnalyses::Higgsstrahlungness(zll_m, zll_recoil_m)')

    # Visible energy (excluding Z candidate leptons)
    df = df.Define('visibleEnergy', 'FCCAnalyses::visibleEnergy(ReconstructedParticles, zll_leps)')

    # Missing energy and missing mass to identify invisible Higgs or other missing particle signatures
    df = df.Define('missingEnergy_rp', f'FCCAnalyses::missingEnergy({ecm}, ReconstructedParticles)')
    df = df.Define('missingEnergy',     'missingEnergy_rp[0].energy')
    df = df.Define('cosTheta_miss',     'FCCAnalyses::get_cosTheta_miss(missingEnergy_rp)')
    df = df.Define('missingMass',      f'FCCAnalyses::missingMass({ecm}, ReconstructedParticles)')

    return df


def define_systs(df: 'ROOT.ROOT.RDataFrame',
                 cat: str,
                 ecm: int,
                 ) -> 'ROOT.ROOT.RDataFrame':

    # sqrt(s) uncertainty
    df = df.Define('zll_recoil_sqrtsUp', f'FCCAnalyses::ReconstructedParticle::recoilBuilder({ecm} + 0.002)(zll)')
    df = df.Define('zll_recoil_sqrtsDw', f'FCCAnalyses::ReconstructedParticle::recoilBuilder({ecm} - 0.002)(zll)')

    df = df.Define('zll_recoil_m_sqrtsUp',   'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_sqrtsUp)[0]')
    df = df.Define('zll_recoil_m_sqrtsDown', 'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_sqrtsDw)[0]')

    # Lepton momentum scale uncertainty
    df = df.Define('leps_scaleUp', 'FCCAnalyses::lepton_momentum_scale(1e-5)(leps)')
    df = df.Define('leps_scaleDw', 'FCCAnalyses::lepton_momentum_scale(-1e-5)(leps)')

    df = df.Define('leps_dummy', 'Vec_rp{}')

    for scl in ['_scaleUp', '_scaleDw']:
        df = df.Define(f'hbuilder{scl}', f'FCCAnalyses::resonanceBuilder_mass_recoil(125, 91.2, 0.4, {ecm}, false)'
                       'leps_scaleUp, MCRecoAssociations0, MCRecoAssociations1, ReconstructedParticles, Particle, Particle0, Particle1')
        df = df.Define(f'hll{scl}',      'Vec_rp{hbuilder'f'{scl}''[0]}')
        df = df.Define(f'hll_leps{scl}', 'Vec_rp{hbuilder'f'{scl}''[1],hbuilder'f'{scl}''[2]}')
        df = df.Define(f'hll_m{scl}',    f'FCCAnalyses::ReconstructedParticle::get_mass(hll{scl})[0]')

        df = df.Define(f'leps_to_remove{scl}', f'return (hll_m{scl} > (125 -3) && hll_m{scl} < (125+3)) ? hll_leps{scl} : leps_dummy')
        df = df.Define(f'leps_good{scl}',      f'FCCAnalyses::ReconstructedParticle::remove(leps{scl}, leps_to_remove{scl})')

        df = df.Define(f'zbuilder{scl}', f'FCCAnalyses::resonanceBuilder_mass_recoil(91.2, 125, 0.4, {ecm}, false)'
                       f'(leps_good{scl}, MCRecoAssociations0, MCRecoAssociations1, ReconstructedParticles, Particle, Particle0, Particle1)')
        df = df.Define(f'zll{scl}',           'Vec_rp{zbuilder'f'{scl}''[0]}')
        df = df.Define(f'zll_recoil{scl}',   f'FCCAnalyses::ReconstructedParticle::recoilBuilder({ecm})(zll{scl})')

    if cat == 'ee':
        df = df.Define('zll_recoil_m_SCALE_ELUp',   'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_scalueUp)[0]')
        df = df.Define('zll_recoil_m_SCALE_ELDown', 'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_scalueDw)[0]')
    elif cat == 'mumu':
        df = df.Define('zll_recoil_m_SCALE_MUUp',   'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_scalueUp)[0]')
        df = df.Define('zll_recoil_m_SCALE_MUDown', 'FCCAnalyses::ReconstructedParticle::get_mass(zll_recoil_scalueDw)[0]')
    else:
        raise ValueError(f'{cat = } not supported, choose between [ee, mumu, qq]')


    # BES uncertainty
    ## Will be processed during the process_histogram.py step

    return df



######################
### MAIN FUNCTIONS ###
######################

# __________________________________________
def training_ll(df: 'ROOT.ROOT.RDataFrame',
                cat: str,
                ecm: int,
                test: bool = False
                ) -> 'ROOT.ROOT.RDataFrame':
    """Build training dataframe for leptonic channels without cutflow.

    Applies baseline cuts and derives all kinematic features for MVA training.
    Baseline cuts: ≥1 lepton with isolation, ≥2 opposite-sign leptons.
    Includes Z mass/momentum cuts (currently disabled for dataset uniformity).
    Recommended for BDT training and systematic studies.

    Args:
        df: Input RDataFrame-like object to augment.
        cat (str): Final-state category, either 'mumu' or 'ee'.
        ecm (int): Center-of-mass energy in GeV (240 or 365).

    Returns:
        The dataframe with complete kinematic feature set ready for training:
        lepton properties, Z kinematics, angular variables, energy observables,
        and Higgsstrahlungness discriminant.
    """

    df = setup_alias(df, cat)
    df = lesp_properties(df, ecm, test)

    ##########
    ### CUT 0: all events
    ##########

    ##########
    ### CUT 1: at least one lepton and at least one isolated lepton (I_rel < 0.25)
    ##########
    df = df.Filter('leps_no >= 1 && leps_iso_no > 0')

    ##########
    ### CUT 2: at least 2 leptons with opposite-sign
    ##########
    df = df.Filter('leps_no >= 2 && abs(Sum(leps_q)) < leps_q.size()')

    # Build Z candidate with H veto, extract all kinematic observables
    df = recoil_builder(df, ecm)
    df = Z_kinematics(df, ecm)
    df = lead_sublead_properties(df)
    df = additional_variables(df, ecm)



    ###########################
    ### KINEMATIC SELECTION ###
    ###########################

    ##########
    ### CUT 3: Z mass window
    ##########
    if test:
        df = df.Filter('zll_m > 86 && zll_m < 96')

    ##########
    ### CUT 4: Z momentum (CoM dependent)
    ##########
    if test:
        if   ecm == 240: df = df.Filter('zll_p > 20 && zll_p < 70')   # 240 GeV
        elif ecm == 365: df = df.Filter('zll_p > 50 && zll_p < 150')  # 365 GeV

    ##########
    ### CUT 5: Recoil mass window (365 GeV)
    ##########
    if test:
        if ecm == 365: df = df.Filter('zll_recoil_m > 100 && zll_recoil_m < 150')

    return df



# _______________________________________________________
def presel_ll(df: 'ROOT.ROOT.RDataFrame',
              cat: str,
              ecm: int,
              dataset: str,
              test: bool = False
              ) -> tuple['ROOT.ROOT.RDataFrame',
                         list[Union['ROOT.TH1',
                                    'ROOT.TParameter']]]:
    """Apply leptonic preselection with full cutflow tracking.

    Executes complete preselection chain with event counting at each stage:
    - cut0: All events
    - cut1: ≥1 lepton, ≥1 isolated lepton (Irel < 0.25)
    - cut2: ≥2 opposite-sign leptons
    - Derives kinematic features: Z mass/momentum, recoil, angles, energy

    Args:
        df: RDataFrame-like object to filter.
        cat (str): Final-state category, either 'mumu' or 'ee'.
        ecm (int): Center-of-mass energy in GeV (240 or 365).
        ww (bool, optional): If True, veto leptonic WW events (WW->ll backgrounds). Defaults to False.

    Returns:
        The dataframe with applied preselection filters and cutflow columns
        (cut0, cut1, cut2) plus all kinematic feature variables.
    """

    params = []

    df = setup_alias(df, cat)
    # Filter out leptonic WW events if WW flag is set
    if 'p8_ee_WW_ecm' in dataset:
        df = df.Define('ww_leptonic', 'FCCAnalyses::is_ww_leptonic(Particle, Particle1)')
        df = df.Filter('!ww_leptonic')

    df = lesp_properties(df, ecm, test)

    params.append(df.Histo1D(("leps_iso",     "leps_iso",  4000, 0, 20), "leps_iso"))
    params.append(df.Histo1D(("leps_iso_no",  "leps_iso_no", 20, 0, 20), "leps_iso_no"))

    ##########
    ### CUT 0: all events
    ##########
    df, params = cutflow(df, params, 0)

    ##########
    ### CUT 1: at least one lepton and at least one isolated lepton (I_rel < 0.25)
    ##########
    df = df.Filter('leps_no >= 1 && leps_iso_no > 0')
    df, params = cutflow(df, params, 1)

    ##########
    ### CUT 2: at least 2 leptons with opposite-sign
    ##########
    df = df.Filter('leps_no >= 2 && abs(Sum(leps_q)) < leps_q.size()')
    df, params = cutflow(df, params, 2)

    # Build Z candidate with H veto, extract all kinematic observables
    df = recoil_builder(df, ecm)
    df = Z_kinematics(df, ecm)
    df = lead_sublead_properties(df)
    df = additional_variables(df, ecm)
    # df = define_systs(df, cat, ecm, dataset)



    ###########################
    ### KINEMATIC SELECTION ###
    ###########################

    ##########
    ### CUT 3: Z mass window
    ##########
    if test:
        df = df.Filter('zll_m > 86 && zll_m < 96')
        df, params = cutflow(df, params, 3)

    ##########
    ### CUT 4: Z momentum (CoM dependent)
    ##########
    if test:
        if   ecm == 240: df = df.Filter('zll_p > 20 && zll_p < 70')   # 240 GeV
        elif ecm == 365: df = df.Filter('zll_p > 50 && zll_p < 150')  # 365 GeV
        df, params = cutflow(df, params, 4)

    ##########
    ### CUT 5: Recoil mass window (365 GeV)
    ##########
    if test:
        if ecm == 365: df = df.Filter('zll_recoil_m > 100 && zll_recoil_m < 150')
        df, params = cutflow(df, params, 5)

    return df, params


branch_list_ll = [
    # Lepton kinematics (leading and subleading)
    'leading_p',    'leading_pT',    'leading_costheta',
    'subleading_p', 'subleading_pT', 'subleading_costheta',

    # Angular correlation
    'acolinearity', 'acopolarity', 'acoplanarity', 'deltaR',

    # Z boson kinematics
    'zll_m', 'zll_p', 'zll_pT', 'zll_costheta',

    # Recoil mass (Higgs candidate)
    'zll_recoil_m',

    # Visible energy
    'visibleEnergy',

    # Missing energy variables
    'missingEnergy', 'cosTheta_miss', 'missingMass',

    # Higgsstrahlungness discriminant
    'H',

    # Number of isolated leptons in the event
    'leps_iso_no',
]

def get_systs_list(cat: str) -> list[str]:
    systs = [f'zll_recoil_m_{x}{y}' for x in ['sqrts'] for y in ['Up', 'Down']]
    if cat == 'ee':
        systs.extend(['zll_recoil_m_SCALE_ELUP', 'zll_recoil_m_SCALE_ELDown'])
    elif cat == 'mumu':
        systs.extend(['zll_recoil_m_SCALE_MUUP', 'zll_recoil_m_SCALE_MUDown'])
    else:
        raise ValueError(f'{cat = } not supported, choose between [ee, mumu, qq]')
    return systs
