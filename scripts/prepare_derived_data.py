"""Derive small, chart-ready CSV files for the Australian Waste project.

Reads cleaned source CSVs from /data and writes derived files back into /data
along with a metadata dictionary describing each output. No raw Excel access,
no fabricated values, and source numbers are preserved verbatim where possible.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

SOURCE_LABELS = {
    "C&D": "Construction and demolition",
    "C&I": "Commercial and industrial",
    "MSW": "Municipal solid waste",
}

STATE_ORDER = {
    "NSW": 1, "Vic": 2, "Qld": 3, "SA": 4,
    "WA": 5, "Tas": 6, "NT": 7, "ACT": 8,
}

STATE_FULL = {
    "NSW": "New South Wales", "Vic": "Victoria", "Qld": "Queensland",
    "SA": "South Australia", "WA": "Western Australia", "Tas": "Tasmania",
    "NT": "Northern Territory", "ACT": "Australian Capital Territory",
}

FY_2022_23 = "2022–23"

DICTIONARY_ROWS: list[OrderedDict] = []


def slugify(value: str) -> str:
    return (
        value.lower()
        .replace("&", "and")
        .replace("/", "_")
        .replace(",", "")
        .replace("(", "")
        .replace(")", "")
        .replace(".", "")
        .replace("'", "")
        .replace("-", "_")
        .replace(" ", "_")
    )


def record(file_name: str, source_file: str, purpose: str, key_fields: str,
           cleaning_notes: str, intended_chart: str, status: str,
           validation_summary: str) -> None:
    DICTIONARY_ROWS.append(OrderedDict([
        ("file_name", file_name),
        ("source_file", source_file),
        ("purpose", purpose),
        ("key_fields", key_fields),
        ("cleaning_notes", cleaning_notes),
        ("intended_chart", intended_chart),
        ("status", status),
        ("validation_summary", validation_summary),
    ]))


def build_waffle() -> str:
    src = DATA_DIR / "waste_kpi_by_year.csv"
    df = pd.read_csv(src)
    row = df[df["financial_year"].isin([FY_2022_23, "2022-23"])].iloc[0]

    recovery_rate = float(row["recovery_rate"])
    disposal_share = float(row["landfill_or_disposal_share"])
    recovered_mt = float(row["recovered_million_tonnes"])
    disposal_mt = float(row["disposal_million_tonnes"])

    recovered_cells = int(round(recovery_rate * 100))
    disposed_cells = 100 - recovered_cells

    recovered_pct = recovered_cells
    disposed_pct = disposed_cells

    cells = []
    for i in range(100):
        cell_id = i + 1
        if i < recovered_cells:
            category = "Recovered"
            percent = recovered_pct
            tonnes_million = recovered_mt
            label = f"Recovered: {recovered_pct}%"
        else:
            category = "Disposed"
            percent = disposed_pct
            tonnes_million = disposal_mt
            label = f"Disposed: {disposed_pct}%"
        cells.append({
            "cell_id": cell_id,
            "row": (cell_id - 1) // 10,
            "column": (cell_id - 1) % 10,
            "category": category,
            "percent": percent,
            "tonnes_million": round(tonnes_million, 3),
            "label": label,
        })

    out = pd.DataFrame(cells)
    assert len(out) == 100
    counts = out["category"].value_counts().to_dict()
    assert counts.get("Recovered", 0) + counts.get("Disposed", 0) == 100
    assert out.isna().sum().sum() == 0

    path = DATA_DIR / "waffle_recovery_disposal_2022_23.csv"
    out.to_csv(path, index=False)
    summary = (
        f"100 rows, Recovered={counts.get('Recovered', 0)}, "
        f"Disposed={counts.get('Disposed', 0)}, no missing values"
    )
    print(f"[waffle] {summary}")
    return summary


def build_state_parallel() -> str:
    src = DATA_DIR / "waste_by_state_2022_23.csv"
    df = pd.read_csv(src)

    metrics = [
        ("Waste generated per person", "waste_tonnes_per_person", 1,
         "per_person", "context-dependent"),
        ("Recovered waste per person", "recovered_tonnes_per_person", 2,
         "per_person", "context-dependent"),
        ("Disposal waste per person", "disposal_tonnes_per_person", 3,
         "per_person", "false"),
        ("Recovery rate", "recovery_rate", 4, "rate", "true"),
        ("Disposal share", "landfill_or_disposal_share", 5, "rate", "false"),
    ]

    rows = []
    for metric_name, col, order, kind, hib in metrics:
        values = df[col].astype(float)
        m_min, m_max = values.min(), values.max()
        for _, src_row in df.iterrows():
            raw = float(src_row[col])
            if m_max == m_min:
                norm = 0.5
            else:
                norm = (raw - m_min) / (m_max - m_min)
            if kind == "per_person":
                display = f"{raw:.2f} t/person"
            else:
                display = f"{raw * 100:.1f}%"
            rows.append({
                "jurisdiction": src_row["jurisdiction"],
                "state_full": src_row["state_full"],
                "state_order": int(src_row["state_order"]),
                "metric": metric_name,
                "metric_order": order,
                "raw_value": raw,
                "display_value": display,
                "normalised_value": norm,
                "higher_is_better": hib,
            })

    out = pd.DataFrame(rows)
    assert len(out) == 8 * 5, f"expected 40 rows, got {len(out)}"
    assert out["normalised_value"].between(0, 1).all()
    for col in ["state_full", "metric", "raw_value", "display_value"]:
        assert out[col].notna().all(), f"missing values in {col}"

    ranges = {}
    for metric_name, *_ in metrics:
        sub = out[out["metric"] == metric_name]["raw_value"]
        ranges[metric_name] = (sub.min(), sub.max())

    path = DATA_DIR / "state_parallel_metrics_2022_23.csv"
    out.to_csv(path, index=False)
    range_str = "; ".join(f"{m}: {lo:.4f}–{hi:.4f}" for m, (lo, hi) in ranges.items())
    summary = f"40 rows (8 states x 5 metrics); normalised in [0,1]; ranges: {range_str}"
    print(f"[parallel] {summary}")
    return summary


def build_material_distribution() -> str:
    src = DATA_DIR / "waste_state_material_2022_23.csv"
    df = pd.read_csv(src)

    before = len(df)
    df = df.dropna(subset=["category", "state_full", "generated_tonnes", "recovery_rate"])
    df = df[df["generated_tonnes"] > 0]
    after = len(df)

    df = df.copy()
    df["generated_million_tonnes"] = df["generated_tonnes"] / 1_000_000
    df["recovery_rate_percent"] = df["recovery_rate"] * 100
    df["disposal_share_percent"] = df["landfill_or_disposal_share"] * 100

    cols = [
        "financial_year", "jurisdiction", "state_full", "state_order",
        "category", "generated_tonnes", "recovered_tonnes", "disposal_tonnes",
        "recovery_rate", "landfill_or_disposal_share",
        "generated_million_tonnes", "recovery_rate_percent",
        "disposal_share_percent",
    ]
    out = df[cols]

    assert out["recovery_rate"].notna().all()
    assert (out["generated_tonnes"] > 0).all()

    states = out["state_full"].nunique()
    materials = out["category"].nunique()

    path = DATA_DIR / "material_recovery_distribution_2022_23.csv"
    out.to_csv(path, index=False)
    summary = (
        f"{len(out)} rows (dropped {before - after}); "
        f"{states} states, {materials} material categories"
    )
    print(f"[material_dist] {summary}")
    return summary


def _node_id(node_type: str, label: str) -> str:
    prefix = {"Source stream": "source", "Material": "material", "Fate": "fate"}[node_type]
    return f"{prefix}_{slugify(label)}"


def build_flow_nodes_and_links() -> tuple[str, str, str]:
    src = DATA_DIR / "waste_flow_source_material_fate_2022_23.csv"
    df = pd.read_csv(src)
    df = df[df["generated_tonnes"] > 0].copy()

    df["source_label"] = df["source_stream"].map(SOURCE_LABELS).fillna(df["source_stream"])

    # links: source -> material
    sm = (df.groupby(["source_stream", "source_label", "category"], as_index=False)
            ["generated_tonnes"].sum())
    sm["share_of_total"] = sm["generated_tonnes"] / sm["generated_tonnes"].sum()

    # links: material -> fate
    mf = (df.groupby(["category", "fate"], as_index=False)["generated_tonnes"].sum())
    mf["share_of_total"] = mf["generated_tonnes"] / mf["generated_tonnes"].sum()

    link_rows = []
    for i, r in sm.iterrows():
        link_rows.append({
            "link_id": f"sm_{slugify(r['source_stream'])}__{slugify(r['category'])}",
            "source_id": _node_id("Source stream", r["source_label"]),
            "target_id": _node_id("Material", r["category"]),
            "source_label": r["source_label"],
            "target_label": r["category"],
            "source_type": "Source stream",
            "target_type": "Material",
            "stage_from": 0,
            "stage_to": 1,
            "flow_tonnes": float(r["generated_tonnes"]),
            "flow_million_tonnes": float(r["generated_tonnes"]) / 1_000_000,
            "source_stream": r["source_stream"],
            "category": r["category"],
            "fate": "",
            "share_of_total": float(r["share_of_total"]),
            "link_type": "Source to material",
        })
    for i, r in mf.iterrows():
        link_rows.append({
            "link_id": f"mf_{slugify(r['category'])}__{slugify(r['fate'])}",
            "source_id": _node_id("Material", r["category"]),
            "target_id": _node_id("Fate", r["fate"]),
            "source_label": r["category"],
            "target_label": r["fate"],
            "source_type": "Material",
            "target_type": "Fate",
            "stage_from": 1,
            "stage_to": 2,
            "flow_tonnes": float(r["generated_tonnes"]),
            "flow_million_tonnes": float(r["generated_tonnes"]) / 1_000_000,
            "source_stream": "",
            "category": r["category"],
            "fate": r["fate"],
            "share_of_total": float(r["share_of_total"]),
            "link_type": "Material to fate",
        })

    links = pd.DataFrame(link_rows)
    assert links["source_id"].notna().all()
    assert links["target_id"].notna().all()
    assert (links["flow_tonnes"] > 0).all()

    n_sm = (links["link_type"] == "Source to material").sum()
    n_mf = (links["link_type"] == "Material to fate").sum()
    tot_sm = links.loc[links["link_type"] == "Source to material", "flow_tonnes"].sum()
    tot_mf = links.loc[links["link_type"] == "Material to fate", "flow_tonnes"].sum()

    # nodes
    source_totals = sm.groupby(["source_stream", "source_label"], as_index=False)["generated_tonnes"].sum()
    mat_in = sm.groupby("category", as_index=False)["generated_tonnes"].sum().rename(
        columns={"generated_tonnes": "in_t"})
    mat_out = mf.groupby("category", as_index=False)["generated_tonnes"].sum().rename(
        columns={"generated_tonnes": "out_t"})
    mat = mat_in.merge(mat_out, on="category", how="outer").fillna(0)
    fate_totals = mf.groupby("fate", as_index=False)["generated_tonnes"].sum()

    node_rows = []
    for i, r in source_totals.sort_values("source_stream").iterrows():
        node_rows.append({
            "node_id": _node_id("Source stream", r["source_label"]),
            "node_label": r["source_label"],
            "node_type": "Source stream",
            "stage": 0,
            "total_in_tonnes": 0.0,
            "total_out_tonnes": float(r["generated_tonnes"]),
            "total_tonnes": float(r["generated_tonnes"]),
            "total_million_tonnes": float(r["generated_tonnes"]) / 1_000_000,
        })
    for i, r in mat.sort_values("category").iterrows():
        total = float(max(r["in_t"], r["out_t"]))
        node_rows.append({
            "node_id": _node_id("Material", r["category"]),
            "node_label": r["category"],
            "node_type": "Material",
            "stage": 1,
            "total_in_tonnes": float(r["in_t"]),
            "total_out_tonnes": float(r["out_t"]),
            "total_tonnes": total,
            "total_million_tonnes": total / 1_000_000,
        })
    for i, r in fate_totals.sort_values("fate").iterrows():
        node_rows.append({
            "node_id": _node_id("Fate", r["fate"]),
            "node_label": r["fate"],
            "node_type": "Fate",
            "stage": 2,
            "total_in_tonnes": float(r["generated_tonnes"]),
            "total_out_tonnes": 0.0,
            "total_tonnes": float(r["generated_tonnes"]),
            "total_million_tonnes": float(r["generated_tonnes"]) / 1_000_000,
        })

    nodes = pd.DataFrame(node_rows)
    # node_order within each stage by total_tonnes desc, stable
    nodes["node_order"] = (
        nodes.groupby("stage")["total_tonnes"]
        .rank(method="first", ascending=False)
        .astype(int)
    )
    nodes = nodes[[
        "node_id", "node_label", "node_type", "stage", "node_order",
        "total_in_tonnes", "total_out_tonnes", "total_tonnes",
        "total_million_tonnes",
    ]]

    assert nodes["node_id"].is_unique
    assert nodes["node_label"].notna().all()
    assert nodes["total_tonnes"].notna().all()

    nodes.to_csv(DATA_DIR / "flow_nodes_2022_23.csv", index=False)
    links.to_csv(DATA_DIR / "flow_links_2022_23.csv", index=False)

    nodes_summary = (
        f"{len(nodes)} nodes (sources={ (nodes.node_type=='Source stream').sum()}, "
        f"materials={(nodes.node_type=='Material').sum()}, "
        f"fates={(nodes.node_type=='Fate').sum()}); ids unique; no missing labels"
    )
    links_summary = (
        f"{n_sm} Source→Material + {n_mf} Material→Fate links; "
        f"totals: S→M={tot_sm/1_000_000:.3f}Mt, M→F={tot_mf/1_000_000:.3f}Mt "
        f"(diff={abs(tot_sm-tot_mf):.2f}t)"
    )
    print(f"[flow_nodes] {nodes_summary}")
    print(f"[flow_links] {links_summary}")

    # alluvial paths
    node_orders = nodes.set_index("node_id")["node_order"].to_dict()
    path_rows = []
    df_sorted = df.sort_values("generated_tonnes", ascending=False).reset_index(drop=True)
    for _, r in df_sorted.iterrows():
        pid = f"{slugify(r['source_stream'])}__{slugify(r['category'])}__{slugify(r['fate'])}"
        flow_t = float(r["generated_tonnes"])
        share = float(r["share_of_total"])
        stages = [
            (0, "Source stream", r["source_label"], "Source stream",
             _node_id("Source stream", r["source_label"])),
            (1, "Material", r["category"], "Material",
             _node_id("Material", r["category"])),
            (2, "Fate", r["fate"], "Fate",
             _node_id("Fate", r["fate"])),
        ]
        for stage_num, stage_label, node_label, node_type, nid in stages:
            path_rows.append({
                "path_id": pid,
                "stage": stage_num,
                "stage_label": stage_label,
                "node_label": node_label,
                "node_type": node_type,
                "source_stream": r["source_stream"],
                "category": r["category"],
                "fate": r["fate"],
                "flow_tonnes": flow_t,
                "flow_million_tonnes": flow_t / 1_000_000,
                "share_of_total": share,
                "y_order": int(node_orders.get(nid, 0)),
            })

    alluvial = pd.DataFrame(path_rows)
    # stacked midpoint y_position per stage, ordered by node total then within-node by flow size
    alluvial = alluvial.sort_values(
        ["stage", "y_order", "flow_tonnes"], ascending=[True, True, False]
    ).reset_index(drop=True)
    alluvial["y_position"] = 0.0
    for stage_num, group in alluvial.groupby("stage"):
        cum = 0.0
        positions = []
        for _, r in group.iterrows():
            mid = cum + r["flow_tonnes"] / 2
            positions.append(mid)
            cum += r["flow_tonnes"]
        alluvial.loc[group.index, "y_position"] = positions

    counts = alluvial.groupby("path_id").size()
    assert (counts == 3).all(), "every path must have 3 rows"
    assert alluvial["flow_tonnes"].notna().all()

    alluvial.to_csv(DATA_DIR / "alluvial_paths_2022_23.csv", index=False)
    total_flow = alluvial[alluvial["stage"] == 0]["flow_tonnes"].sum() / 1_000_000
    alluvial_summary = (
        f"{len(alluvial)} rows ({len(counts)} paths x 3 stages); "
        f"total flow={total_flow:.3f}Mt; "
        f"sources={df['source_stream'].nunique()}, "
        f"materials={df['category'].nunique()}, "
        f"fates={df['fate'].nunique()}"
    )
    print(f"[alluvial] {alluvial_summary}")
    return nodes_summary, links_summary, alluvial_summary


def build_source_fate_matrix() -> str:
    src = DATA_DIR / "waste_source_fate_2022_23.csv"
    df = pd.read_csv(src)
    df = df[df["generated_tonnes"] > 0].copy()

    out = df[["source_stream", "fate", "generated_tonnes"]].copy()
    out["source_label"] = out["source_stream"].map(SOURCE_LABELS).fillna(out["source_stream"])
    out["generated_million_tonnes"] = out["generated_tonnes"] / 1_000_000
    src_totals = out.groupby("source_stream")["generated_tonnes"].transform("sum")
    out["share_within_source"] = out["generated_tonnes"] / src_totals
    out["share_of_total"] = out["generated_tonnes"] / out["generated_tonnes"].sum()
    out = out[[
        "source_stream", "source_label", "fate", "generated_tonnes",
        "generated_million_tonnes", "share_within_source", "share_of_total",
    ]]

    assert out[["source_stream", "fate"]].notna().all().all()
    assert (out["generated_tonnes"] > 0).all()

    path = DATA_DIR / "source_fate_matrix_2022_23.csv"
    out.to_csv(path, index=False)
    summary = (
        f"{len(out)} rows; sources={out.source_stream.nunique()}, "
        f"fates={out.fate.nunique()}; share_of_total sums to "
        f"{out.share_of_total.sum():.3f}"
    )
    print(f"[source_fate_matrix] {summary}")
    return summary


def build_material_fate_matrix() -> str:
    src = DATA_DIR / "waste_flow_source_material_fate_2022_23.csv"
    df = pd.read_csv(src)
    df = df[df["generated_tonnes"] > 0].copy()

    agg = df.groupby(["category", "fate"], as_index=False)["generated_tonnes"].sum()
    agg["generated_million_tonnes"] = agg["generated_tonnes"] / 1_000_000
    mat_totals = agg.groupby("category")["generated_tonnes"].transform("sum")
    agg["share_within_material"] = agg["generated_tonnes"] / mat_totals
    agg["share_of_total"] = agg["generated_tonnes"] / agg["generated_tonnes"].sum()

    out = agg[[
        "category", "fate", "generated_tonnes", "generated_million_tonnes",
        "share_within_material", "share_of_total",
    ]]

    assert out[["category", "fate"]].notna().all().all()
    assert (out["generated_tonnes"] > 0).all()

    path = DATA_DIR / "material_fate_matrix_2022_23.csv"
    out.to_csv(path, index=False)
    summary = (
        f"{len(out)} rows; materials={out.category.nunique()}, "
        f"fates={out.fate.nunique()}; total={out.generated_tonnes.sum()/1_000_000:.3f}Mt"
    )
    print(f"[material_fate_matrix] {summary}")
    return summary


def build_state_recovery_rank() -> str:
    src = DATA_DIR / "waste_clean_category_headline.csv"
    df = pd.read_csv(src)

    df = df[df["core_waste"] == "Yes"].copy()
    df = df[df["jurisdiction"].isin(STATE_ORDER.keys())]

    # tonnes by year/state — split recovered vs disposed via fate
    df["generated_tonnes"] = df["tonnes"]
    df["recovered_tonnes"] = df.apply(
        lambda r: r["tonnes"] if r["fate"] in ("Recycling", "Energy recovery", "Waste reuse") else 0,
        axis=1,
    )

    agg = df.groupby(
        ["financial_year", "fy_start", "jurisdiction", "state_full", "state_order"],
        as_index=False,
    ).agg(generated_tonnes=("generated_tonnes", "sum"),
          recovered_tonnes=("recovered_tonnes", "sum"))
    agg["recovery_rate"] = agg["recovered_tonnes"] / agg["generated_tonnes"]
    agg["recovery_rate_percent"] = agg["recovery_rate"] * 100
    agg["recovery_rank"] = (
        agg.groupby("financial_year")["recovery_rate"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )

    agg = agg.sort_values(["fy_start", "recovery_rank"]).reset_index(drop=True)
    out = agg[[
        "financial_year", "fy_start", "jurisdiction", "state_full", "state_order",
        "generated_tonnes", "recovered_tonnes", "recovery_rate",
        "recovery_rate_percent", "recovery_rank",
    ]]

    years = sorted(out["financial_year"].unique())
    per_year = out.groupby("financial_year").size().to_dict()
    all_eight = {y: c for y, c in per_year.items() if c == 8}

    path = DATA_DIR / "state_recovery_rank_by_year.csv"
    out.to_csv(path, index=False)
    summary = (
        f"{len(out)} rows; years={len(years)} ({years[0]}–{years[-1]}); "
        f"{len(all_eight)}/{len(years)} years have all 8 states; "
        f"states per year: {per_year}"
    )
    print(f"[state_rank] {summary}")
    return summary


def build_source_stream_trends() -> str:
    src = DATA_DIR / "waste_source_stream_trends_by_year.csv"
    df = pd.read_csv(src)
    df = df[df["generated_tonnes"] > 0].copy()
    df["source_label"] = df["source_stream"].map(SOURCE_LABELS).fillna(df["source_stream"])
    df["generated_million_tonnes"] = df["generated_tonnes"] / 1_000_000
    df["recovered_million_tonnes"] = df["recovered_tonnes"] / 1_000_000
    df["disposal_million_tonnes"] = df["disposal_tonnes"] / 1_000_000

    out = df[[
        "financial_year", "fy_start", "source_stream", "source_label",
        "generated_tonnes", "recovered_tonnes", "disposal_tonnes",
        "generated_million_tonnes", "recovered_million_tonnes",
        "disposal_million_tonnes", "recovery_rate", "landfill_or_disposal_share",
    ]]

    assert out["generated_tonnes"].notna().all()
    assert (out["generated_tonnes"] > 0).all()

    years = sorted(out["financial_year"].unique())
    streams = sorted(out["source_stream"].unique())

    path = DATA_DIR / "source_stream_trends_clean.csv"
    out.to_csv(path, index=False)
    summary = f"{len(out)} rows; {len(years)} years ({years[0]}–{years[-1]}); streams={streams}"
    print(f"[stream_trends] {summary}")
    return summary


def write_dictionary() -> None:
    dict_df = pd.DataFrame(DICTIONARY_ROWS)
    dict_df.to_csv(DATA_DIR / "derived_data_dictionary.csv", index=False)
    print(f"[dictionary] {len(dict_df)} entries written")


def main() -> None:
    print("=== preparing derived data ===")

    waffle_summary = build_waffle()
    record(
        "waffle_recovery_disposal_2022_23.csv",
        "waste_kpi_by_year.csv",
        "10x10 ISOTYPE / waffle showing 2022-23 recovered vs disposed split.",
        "cell_id; row; column; category; percent; tonnes_million; label",
        "Rounded recovery_rate (0.6601) to 66 cells; remaining 34 cells = Disposed.",
        "Waffle / ISOTYPE",
        "created",
        waffle_summary,
    )

    parallel_summary = build_state_parallel()
    record(
        "state_parallel_metrics_2022_23.csv",
        "waste_by_state_2022_23.csv",
        "Long-form metrics for parallel coordinates across 8 states.",
        "jurisdiction; state_full; state_order; metric; metric_order; raw_value; "
        "display_value; normalised_value; higher_is_better",
        "Min-max normalisation per metric; falls back to 0.5 if min==max.",
        "Parallel coordinates",
        "created",
        parallel_summary,
    )

    material_summary = build_material_distribution()
    record(
        "material_recovery_distribution_2022_23.csv",
        "waste_state_material_2022_23.csv",
        "Per-state recovery rates by material for strip/dot/box plots.",
        "financial_year; jurisdiction; state_full; state_order; category; "
        "generated_tonnes; recovered_tonnes; disposal_tonnes; recovery_rate; "
        "landfill_or_disposal_share; generated_million_tonnes; recovery_rate_percent; "
        "disposal_share_percent",
        "Dropped rows with missing category/state/generated_tonnes or generated_tonnes<=0.",
        "Strip / dot / box plot",
        "created",
        material_summary,
    )

    nodes_summary, links_summary, alluvial_summary = build_flow_nodes_and_links()
    record(
        "flow_nodes_2022_23.csv",
        "waste_flow_source_material_fate_2022_23.csv",
        "Node table for network / Sankey / alluvial flow.",
        "node_id; node_label; node_type; stage; node_order; total_in_tonnes; "
        "total_out_tonnes; total_tonnes; total_million_tonnes",
        "Three stages (0=source, 1=material, 2=fate); node_order ranks within stage by total.",
        "Network / Sankey / alluvial",
        "created",
        nodes_summary,
    )
    record(
        "flow_links_2022_23.csv",
        "waste_flow_source_material_fate_2022_23.csv",
        "Edge table for source→material and material→fate flows.",
        "link_id; source_id; target_id; source_label; target_label; source_type; "
        "target_type; stage_from; stage_to; flow_tonnes; flow_million_tonnes; "
        "source_stream; category; fate; share_of_total; link_type",
        "S→M and M→F are two stages of the same flow; do not sum together.",
        "Network / Sankey",
        "created",
        links_summary,
    )
    record(
        "alluvial_paths_2022_23.csv",
        "waste_flow_source_material_fate_2022_23.csv",
        "Three-row-per-path long form for layered alluvial trail marks.",
        "path_id; stage; stage_label; node_label; node_type; source_stream; "
        "category; fate; flow_tonnes; flow_million_tonnes; share_of_total; "
        "y_order; y_position",
        "y_position is a stacked midpoint per stage ordered by node_order then flow size.",
        "Alluvial (layered paths/trails)",
        "created",
        alluvial_summary,
    )

    src_fate_summary = build_source_fate_matrix()
    record(
        "source_fate_matrix_2022_23.csv",
        "waste_source_fate_2022_23.csv",
        "Adjacency matrix of source stream x fate.",
        "source_stream; source_label; fate; generated_tonnes; generated_million_tonnes; "
        "share_within_source; share_of_total",
        "Used the clean pre-aggregated source_fate file; rows with 0 generated dropped.",
        "Matrix heatmap",
        "created",
        src_fate_summary,
    )

    mat_fate_summary = build_material_fate_matrix()
    record(
        "material_fate_matrix_2022_23.csv",
        "waste_flow_source_material_fate_2022_23.csv",
        "Adjacency matrix of material x fate.",
        "category; fate; generated_tonnes; generated_million_tonnes; "
        "share_within_material; share_of_total",
        "Aggregated source flow file across source_stream dimension.",
        "Matrix heatmap / chord",
        "created",
        mat_fate_summary,
    )

    rank_summary = build_state_recovery_rank()
    record(
        "state_recovery_rank_by_year.csv",
        "waste_clean_category_headline.csv",
        "State recovery-rate rankings over time for bump chart.",
        "financial_year; fy_start; jurisdiction; state_full; state_order; "
        "generated_tonnes; recovered_tonnes; recovery_rate; recovery_rate_percent; "
        "recovery_rank",
        "Filtered core_waste=='Yes', 8 states only; recovered = Recycling+Energy recovery+Waste reuse; "
        "dense rank, 1 = highest recovery_rate.",
        "Bump chart",
        "created",
        rank_summary,
    )

    stream_summary = build_source_stream_trends()
    record(
        "source_stream_trends_clean.csv",
        "waste_source_stream_trends_by_year.csv",
        "Stream-level annual trends for small multiples / stacked area / streamgraph.",
        "financial_year; fy_start; source_stream; source_label; generated_tonnes; "
        "recovered_tonnes; disposal_tonnes; generated_million_tonnes; "
        "recovered_million_tonnes; disposal_million_tonnes; recovery_rate; "
        "landfill_or_disposal_share",
        "Added readable source_label and million-tonne fields; rows with generated<=0 dropped.",
        "Streamgraph / stacked area / small multiples",
        "created",
        stream_summary,
    )

    write_dictionary()
    print("=== done ===")


if __name__ == "__main__":
    main()
