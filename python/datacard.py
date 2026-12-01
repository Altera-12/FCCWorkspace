from pathlib import Path
from typing import Any, Callable
import subprocess

from logger import INSPECT, get_logger

LOGGER = get_logger(__name__)


def do_combine_mass(
        run_dir: str | Path,
        datacard: str,
        workspace_writer: Callable[[Path], None],
        remove_systematic: str | None = None,
        text2workspace_args: list[str] | None = None,
        ) -> Path:
    """Write a mass datacard, build its RooFit workspace, and convert it.

    ``workspace_writer`` owns the ROOT-specific workspace construction.  This
    helper only coordinates files and the external Combine command, making it
    usable by mass scripts without coupling the generic combine module to a
    particular signal model.
    """
    run_path = Path(run_dir)
    run_path.mkdir(exist_ok=True, parents=True)
    datacard_path = run_path / 'datacard.txt'
    datacard_path.write_text(datacard)

    if remove_systematic:
        lines = [line for line in datacard.splitlines(True) if remove_systematic not in line]
        datacard_path.write_text(''.join(lines))

    workspace_writer(run_path)

    output = run_path / 'ws.root'
    command = ['text2workspace.py', 'datacard.txt', '-o', 'ws.root', '-v', '10', '--X-allow-no-background',]
    if text2workspace_args:
        command.extend(text2workspace_args)
    subprocess.run(command, cwd=run_path, check=True)
    LOGGER.info(f'Written mass workspace at {output}')
    return output


def datacard_txt(
        categories: list[str],
        sig_procs: dict[str, list[str]],
        bkg_procs: dict[str, list[str]],
        systs: dict[str, dict[str, Any]],
        suffix: str = '',
        mc_stats: bool = False,
        col_w: int = 12) -> str:

    import re

    procs = list((sig_procs | bkg_procs).keys())

    nprocs = len(procs)
    ncats  = len(categories)

    cats_str =       ''.join([f'{cat:<{col_w}}'  for cat in categories])
    procs_str =      ''.join([f'{proc:<{col_w}}' for proc in procs]) * ncats
    cats_procs_str = ''.join([f'{cat:<{col_w}}'  for cat in categories for _ in range(nprocs)])

    procs_idx = list(range(-len(sig_procs) + 1, len(bkg_procs) + 1, 1))
    cats_procs_idx_str = ''.join([f'{proc_idx:<{col_w}}' for proc_idx in procs_idx] * ncats)

    rates_cats  = f'{-1:<{col_w}}' *  ncats
    rates_procs = f'{-1:<{col_w}}' * (ncats * nprocs)

    sep = '#' * (22 + len(cats_procs_str))
    dc_lines = [
        'imax *',  # Number of bins
        'jmax *',  # Number of processes minus 1
        'kmax *',  # Number of systematics
        sep,
        f'shapes *        * datacard{suffix}.root $CHANNEL_$PROCESS $CHANNEL_$PROCESS_$SYSTEMATICS',
        f'shapes data_obs * datacard{suffix}.root $CHANNEL_asimov',
        sep,
        f'bin                        {cats_str}',    # Bin names
        f'observation                {rates_cats}',  # Observed event counts
        sep,
        f'bin                        {cats_procs_str}',      # Bin for each process
        f'process                    {procs_str}',           # Processes names
        f'process                    {cats_procs_idx_str}',  # Processes indices
        f'rate                       {rates_procs}',         # Expected rates
        sep
    ]

    for systName, syst in systs.items():
        syst_type = syst['type']
        syst_val  = syst['value']
        procs_to_apply = syst['procs']

        dc_tmp = f'{systName:<15} {syst_type:<10} '
        cats = syst.get('cats', categories)
        for _ in cats:
            for proc in procs:
                apply_proc = (isinstance(procs_to_apply, list) and proc in procs_to_apply) \
                    or (isinstance(procs_to_apply, str) and re.search(procs_to_apply, proc))
                val = syst_val if apply_proc else '-'
                dc_tmp += f'{val:<{col_w}}'
        dc_lines.append(dc_tmp)

    if mc_stats: dc_lines.append('* autoMCStats 1 1')

    dc_txt = '\n'.join(dc_lines) + '\n'
    LOGGER.log(INSPECT, '\n'+dc_txt+'\n')

    return dc_txt


def datacard_txt_ws(
        category: str,
        sig_procs: dict[str, str],
        bkg_procs: dict[str, tuple[str, str]],
        bkg_ids: list[int] | None = None,
        params: list[str] = [],
        file: str = 'datacard.root',
        workspace: str = 'w',
        col_w: int = 12) -> str:
    """Single-category datacard whose shapes are PDFs of a RooWorkspace.

    ``sig_procs`` maps process -> PDF name; ``bkg_procs`` maps process -> (PDF name, floating
    rateParam name); ``params`` are unit-Gaussian nuisances defined in the workspace.
    """

    pdfs = sig_procs | {proc: pdf for proc, (pdf, _) in bkg_procs.items()}
    idx  = [*range(-len(sig_procs) + 1, 1), *(bkg_ids or range(1, len(bkg_procs) + 1))]

    sep = '-' * 30
    row = lambda name, values: f'{name:<12}' + ''.join(f'{v:<{col_w}}' for v in values)

    dc_lines = []
    dc_lines += ['imax *']   # Number of bins
    dc_lines += ['jmax *']   # Number of processes minus 1
    dc_lines += ['kmax *'],  # Number of systematics
    dc_lines += sep
    dc_lines += [f'shapes {proc:<12} * {file} {workspace}:{pdf}' for proc, pdf in pdfs.items()]
    dc_lines += sep
    dc_lines += row('bin', [category]), row('observation', [-1])
    dc_lines += sep
    dc_lines += row('bin', [category] * len(pdfs))
    dc_lines += row('process', pdfs)
    dc_lines += row('process', idx)
    dc_lines += row('rate', [-1] * len(pdfs), sep)
    dc_lines += [f'{rate:<12} rateParam * {proc:<12}   1' for proc, (_, rate) in bkg_procs.items()]
    dc_lines += [f'{name:<12} param 0 1' for name in params]

    dc_txt = '\n'.join(dc_lines) + '\n'
    LOGGER.log(INSPECT, '\n'+dc_txt+'\n')

    return dc_txt


def datacard_root(
        inputDir: str,
        hNames: list[str],
        categories: list[str],
        sig_procs: dict[str, list],
        bkg_procs: dict[str, list],
        systs_procs: dict[str, dict[str, Any]],
        rebin: int = 1,
        intLumi: float | int = 1,
        scales: dict[str, float | int] = {},
        only_asimov: bool = False):

    import os, ROOT

    hists, hists_asimov = [], {}
    proc_dict = sig_procs | bkg_procs

    if len(categories) != len(hNames):
        raise ValueError('categories and hNames should have the same size: '
                         f'({len(categories)} vs {len(hNames)})')

    def get_hist(proc_list: list[str], name: str, cat: str, scales: dict[str, float | int] = {}, asimov: bool = False):
        if isinstance(proc_list, str):
            proc_list = [proc_list]

        result = None
        for proc in proc_list:
            if not os.path.exists(f'{inputDir}/{proc}.root'):
                continue
            with ROOT.TFile(f'{inputDir}/{proc}.root', 'READ') as fIn:
                try:
                    source = fIn.Get(name)
                    hist = source.Clone()
                    hist.SetDirectory(0)
                except:
                    raise ReferenceError(f'Histogram {name!r} not found in {proc}.root')
            scale = scales.get(proc, 1)
            if scale != 1:
                hist.Scale(scale)
                if not asimov: LOGGER.info(f'Rescaling {proc} for category {cat} by {scale:.3f}')
            if result is None:
                result = hist
            else:
                result.Add(hist)

        if result is None:
            raise ValueError('A process list must contain at least one process')
        if intLumi != 1: result.Scale(intLumi)
        if rebin   != 1: result.Rebin(rebin)
        return result

    for procName, procList in proc_dict.items():
        for i, cat in enumerate(categories):
            try:
                if only_asimov:
                    hist        = get_hist(procList, hNames[i], cat, {})
                    hist_asimov = get_hist(procList, hNames[i], cat, scales, True)
                else:
                    hist        = get_hist(procList, hNames[i], cat, scales)
                    hist_asimov = hist.Clone()
                    hist_asimov.SetDirectory(0)
            except:
                LOGGER.error(f'An error occured when taking {hNames[i]} from {procName}', exc_info=True)
                exit(1)
            hist.SetName(f'{cat}_{procName}')
            hists.append(hist)

            if cat not in hists_asimov:
                hist_asimov.SetName(f'{cat}_asimov')
                hists_asimov[cat] = hist_asimov
            else:
                hists_asimov[cat].Add(hist)

    for systName, systDict in systs_procs.items():
        for direction in ['Up', 'Down']:
            if direction in systDict:
                syst = systDict[direction]
            elif '*' in systDict:
                syst = systDict['*']
            else:
                LOGGER.error(f"Did not found {direction} or '*' in syst_procs[{systName}], "
                             f"syst_procs[{systName}] should either contain 'Up' and 'Down' or '*' key")
                raise KeyError(f"Missing {direction!r} or '*' in syst_procs[{systName!r}]")

            source_procs = syst['processes']
            if isinstance(source_procs, str):
                source_procs = [source_procs]
            target_procs = systDict['procs']
            if isinstance(target_procs, str):
                target_procs = [target_procs]

            if isinstance(source_procs, dict):
                target_sources = {proc: source_procs[proc] for proc in target_procs}
            elif len(target_procs) == 1:
                target_sources = {target_procs[0]: source_procs}
            elif len(source_procs) == len(target_procs):
                target_sources = dict(zip(target_procs, source_procs))
            else:
                raise ValueError(
                    f"Systematic {systName!r} has {len(target_procs)} target processes "
                    f"but {len(source_procs)} source processes; use equal-length lists "
                    "or a source-process dictionary"
                )

            for i, cat in enumerate(categories):
                for proc, proc_sources in target_sources.items():
                    variation = get_hist(proc_sources, hNames[i] + f'_{systName}{direction}', cat, scales)
                    hist = variation.Clone(f'{cat}_{proc}_{systName}{direction}')
                    hist.SetDirectory(0)
                    hists.append(hist)

    return hists, hists_asimov


def write_datacards(
        outputDir: str,
        dc_txt: str,
        hists: list,
        hists_asimov: dict[str, Any],
        suffix: str = ''):
    import os, ROOT

    if not os.path.exists(outputDir): os.makedirs(outputDir)

    with open(f'{outputDir}/datacard{suffix}.txt', 'w') as fOut:
        fOut.write(dc_txt)

    with ROOT.TFile(f'{outputDir}/datacard{suffix}.root', 'RECREATE') as fOut:
        for hist in hists + list(hists_asimov.values()):
            hist.Write()
    return None


def do_combine(
        inputDir: str,
        outputDir: str,
        hist_names: list[str],
        categories: list[str],
        sig_procs: dict[str, list],
        bkg_procs: dict[str, list],
        systs: dict[str, dict[str, Any]],
        systs_procs: dict[str, dict[str, Any]],
        rebin: int = 1,
        intLumi: float | int = 1,
        scales: dict[str, float | int] = {},
        only_asimov: bool = True,
        mc_stats: bool = False,
        suffix: str = '',
        col_w: int = 12
         ):
    dc_txt = datacard_txt(categories, sig_procs, bkg_procs, systs, suffix, mc_stats, col_w)
    hists, hists_asimov = datacard_root(
        inputDir, hist_names, categories, sig_procs, bkg_procs, systs_procs,
        rebin, intLumi, scales, only_asimov
    )
    write_datacards(outputDir, dc_txt, hists, hists_asimov, suffix)
    LOGGER.log(INSPECT, f'Written datacard at {outputDir}/datacard{suffix}.root')
    LOGGER.log(INSPECT, f'Written datacard at {outputDir}/datacard{suffix}.txt')
