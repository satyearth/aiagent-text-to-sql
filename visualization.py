import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

SUPPORTED_CHART_TYPES = [
    "Auto",
    "Bar",
    "Horizontal Bar",
    "Grouped Bar",
    "Stacked Bar",
    "Line",
    "Area",
    "Pie",
    "Donut",
    "Scatter",
    "Histogram",
    "Box",
    "Heatmap",
]

# FigCraft master design system palette; peak bar uses primary sage, peers use muted sage.
ACCENT_PRIMARY_LIGHT = "#416B59"
ACCENT_PRIMARY_DARK = "#A3CEB6"
ACCENT_MUTED_LIGHT = "#718F7E"
ACCENT_MUTED_DARK = "#658976"
ACCENT_BLUE = "#3B6B8C"
ACCENT_ORANGE = "#B8733B"
ACCENT_TEAL = "#447862"

PALETTE_DARK = {
    "bg": "#272824",
    "paper": "#272824",
    "text": "#F4F3ED",
    "muted": "#ADAEA6",
    "grid": "rgba(244, 243, 237, 0.08)",
    "border": "#383934",
    "peak": ACCENT_PRIMARY_DARK,
    "bar_muted": ACCENT_MUTED_DARK,
    "colors": ["#93CBA9", "#658976", "#C9A57C", "#7C9CBF", "#B5A8CF", "#C48D7A"],
}

PALETTE_LIGHT = {
    "bg": "#FFFFFF",
    "paper": "#FFFFFF",
    "text": "#242421",
    "muted": "#686A62",
    "grid": "rgba(36, 36, 33, 0.08)",
    "border": "#E2E1DA",
    "peak": ACCENT_PRIMARY_LIGHT,
    "bar_muted": ACCENT_MUTED_LIGHT,
    "colors": ["#447862", "#718F7E", "#87501A", "#3B6B8C", "#6F4A86", "#A25842"],
}


def _apply_theme(fig: go.Figure, theme: str = "dark", title: str = "") -> go.Figure:
    pal = PALETTE_DARK if theme == "dark" else PALETTE_LIGHT
    has_legend = len(fig.data) > 1 or any(getattr(t, "type", "") == "pie" for t in fig.data)
    fig.update_layout(
        autosize=True,
        template="plotly_dark" if theme == "dark" else "plotly_white",
        title=dict(text=title, font=dict(size=15, color=pal["text"], weight=600), x=0.0, xanchor="left", y=0.96, yanchor="top"),
        height=340 if has_legend else 325,
        margin=dict(l=48, r=16, t=44, b=88 if has_legend else 76),
        paper_bgcolor=pal["paper"],
        plot_bgcolor=pal["bg"],
        font=dict(
            family='"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
            color=pal["text"],
            size=12,
        ),
        showlegend=has_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.34,
            xanchor="left",
            x=0.0,
            font=dict(color=pal["muted"], size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
        colorway=pal["colors"],
        hoverlabel=dict(bgcolor=pal["bg"], font_color=pal["text"], bordercolor=pal["border"]),
    )
    fig.update_xaxes(automargin=True, nticks=5, tickangle=-35, title_standoff=16, showgrid=False, linecolor=pal["grid"], tickfont=dict(size=10, color=pal["muted"]))
    fig.update_yaxes(automargin=True, title_standoff=8, showgrid=True, gridcolor=pal["grid"], linecolor=pal["grid"], tickfont=dict(size=11, color=pal["muted"]))
    return fig


def _highlight_peak_bar(fig: go.Figure, values: pd.Series, theme: str = "dark") -> None:
    """Apply FigCraft palette: muted sage bars with the single peak highlighted in primary sage."""
    try:
        numeric = pd.to_numeric(values, errors="coerce")
        if numeric.notna().sum() < 2 or not fig.data or fig.data[0].type != "bar":
            return
        pal = PALETTE_DARK if theme == "dark" else PALETTE_LIGHT
        max_pos = int(numeric.fillna(float("-inf")).values.argmax())
        colors = [pal["peak"] if i == max_pos else pal["bar_muted"] for i in range(len(numeric))]
        fig.update_traces(marker_color=colors, marker_line_width=0)
    except Exception:
        pass


def select_chart_type(df: pd.DataFrame | None, question: str = "") -> str:
    """Choose an appropriate chart type deterministically from result shape and user intent."""
    compat = compatible_chart_types(df)
    if not compat:
        return "None"
    q = (question or "").lower()
    intent_map = [
        ("horizontal bar", "Horizontal Bar"),
        ("stacked bar", "Stacked Bar"),
        ("grouped bar", "Grouped Bar"),
        ("line chart", "Line"),
        ("as a line", "Line"),
        ("area chart", "Area"),
        ("donut", "Donut"),
        ("pie chart", "Pie"),
        ("as a pie", "Pie"),
        ("scatter", "Scatter"),
        ("histogram", "Histogram"),
        ("box plot", "Box"),
        ("boxplot", "Box"),
        ("heatmap", "Heatmap"),
        ("bar chart", "Bar"),
        ("as a bar", "Bar"),
    ]
    for phrase, ctype in intent_map:
        if phrase in q and ctype in compat:
            return ctype
    return "Auto"


def _split_columns(df: pd.DataFrame) -> tuple[list[str], list[str], list[str]]:
    work = df.copy()
    num_cols = [
        c for c in work.columns
        if not pd.api.types.is_bool_dtype(work[c]) and pd.api.types.is_numeric_dtype(work[c])
    ]
    dt_cols = [c for c in work.columns if pd.api.types.is_datetime64_any_dtype(work[c])]
    cat_cols = [c for c in work.columns if c not in num_cols and c not in dt_cols]

    if not dt_cols:
        hint = re.compile(r"(date|time|month|week|day|quarter|period|year)", re.IGNORECASE)
        for c in list(cat_cols):
            if hint.search(str(c)):
                parsed = pd.to_datetime(work[c], errors="coerce")
                if parsed.notna().mean() >= 0.8 and parsed.nunique() >= 2:
                    dt_cols.append(c)
                    cat_cols.remove(c)
                    break
    return num_cols, dt_cols, cat_cols


def _is_id_col(name: str) -> bool:
    return bool(re.search(r"(^id$|_id$|uuid|code$|zip|postal|phone)", str(name), re.IGNORECASE))


def compatible_chart_types(df: pd.DataFrame | None) -> list[str]:
    """Return chart types genuinely compatible with the SQL result DataFrame."""
    if df is None or df.empty or len(df) < 2:
        return []
    num_cols, dt_cols, cat_cols = _split_columns(df)
    metrics = [c for c in num_cols if not _is_id_col(c)] or num_cols
    if not metrics:
        return []
    types = ["Auto"]
    if dt_cols:
        types.extend(["Line", "Area", "Bar"])
    if cat_cols:
        types.extend(["Bar", "Horizontal Bar"])
        if len(cat_cols) >= 2 or len(metrics) >= 2:
            types.extend(["Grouped Bar", "Stacked Bar"])
        types.extend(["Pie", "Donut"])
    if len(metrics) >= 2:
        types.append("Scatter")
    types.extend(["Histogram", "Box"])
    if len(metrics) >= 2:
        types.append("Heatmap")
    seen = set()
    return [t for t in types if not (t in seen or seen.add(t))]


def build_chart(
    df: pd.DataFrame | None,
    chart_type: str = "Auto",
    theme: str = "dark",
    title: str = "",
) -> go.Figure | None:
    """Build an interactive Plotly chart from SQL query results."""
    if df is None or df.empty or len(df) < 2 or df.shape[1] < 1:
        return None

    work = df.copy()
    num_cols, dt_cols, cat_cols = _split_columns(work)
    if not num_cols:
        return None

    for c in dt_cols:
        if not pd.api.types.is_datetime64_any_dtype(work[c]):
            work[c] = pd.to_datetime(work[c], errors="coerce")

    metrics = [c for c in num_cols if not _is_id_col(c)] or num_cols
    y_col = metrics[0]

    selected = chart_type
    if selected == "Auto":
        if dt_cols and metrics:
            selected = "Line"
        elif cat_cols and metrics:
            x_cand = next((c for c in cat_cols if 2 <= work[c].nunique(dropna=True) <= 30), None)
            if x_cand is not None:
                unique_x = work[x_cand].nunique(dropna=True)
                if (
                    unique_x <= 6
                    and len(work) == unique_x
                    and (work[y_col].fillna(0) >= 0).all()
                    and re.search(r"(share|pct|percent|ratio|distribution|breakdown)", str(y_col), re.IGNORECASE)
                ):
                    selected = "Donut"
                else:
                    selected = "Bar"
            else:
                selected = "Histogram" if len(work) >= 10 else "None"
        elif len(metrics) >= 2:
            selected = "Scatter"
        elif len(metrics) == 1 and len(work) >= 10:
            selected = "Histogram"
        else:
            return None

    if selected == "None":
        return None

    x_cat = next((c for c in cat_cols if 1 <= work[c].nunique(dropna=True) <= 30), cat_cols[0] if cat_cols else None)
    color_col = next(
        (c for c in cat_cols if c != x_cat and 2 <= work[c].nunique(dropna=True) <= 8),
        None,
    )

    pal = PALETTE_DARK if theme == "dark" else PALETTE_LIGHT
    seq = pal["colors"]

    try:
        if selected == "Line":
            x_col = dt_cols[0] if dt_cols else (x_cat or work.columns[0])
            plot_df = work.sort_values(x_col)
            fig = px.line(plot_df, x=x_col, y=y_col, color=color_col, color_discrete_sequence=seq, markers=len(plot_df) <= 40)
            return _apply_theme(fig, theme, title or f"{y_col} over {x_col}")

        if selected == "Area":
            x_col = dt_cols[0] if dt_cols else (x_cat or work.columns[0])
            plot_df = work.sort_values(x_col)
            fig = px.area(plot_df, x=x_col, y=y_col, color=color_col, color_discrete_sequence=seq)
            return _apply_theme(fig, theme, title or f"{y_col} over {x_col}")

        if selected == "Bar":
            x_col = x_cat or (dt_cols[0] if dt_cols else work.columns[0])
            bar_df = work.head(25)
            fig = px.bar(bar_df, x=x_col, y=y_col, color=color_col, color_discrete_sequence=seq)
            if color_col is None:
                _highlight_peak_bar(fig, bar_df[y_col], theme)
            fig.update_xaxes(tickangle=-25)
            return _apply_theme(fig, theme, title or f"{y_col} by {x_col}")

        if selected == "Horizontal Bar":
            x_col = x_cat or work.columns[0]
            plot_df = work.head(20).sort_values(y_col, ascending=True)
            fig = px.bar(plot_df, x=y_col, y=x_col, orientation="h", color=color_col, color_discrete_sequence=seq)
            if color_col is None:
                _highlight_peak_bar(fig, plot_df[y_col], theme)
            return _apply_theme(fig, theme, title or f"{y_col} by {x_col}")

        if selected in ("Grouped Bar", "Stacked Bar"):
            barmode = "group" if selected == "Grouped Bar" else "stack"
            x_col = x_cat or (dt_cols[0] if dt_cols else work.columns[0])
            if color_col is not None:
                fig = px.bar(work.head(40), x=x_col, y=y_col, color=color_col, color_discrete_sequence=seq, barmode=barmode)
            elif len(metrics) >= 2:
                fig = px.bar(work.head(25), x=x_col, y=metrics[:4], color_discrete_sequence=seq, barmode=barmode)
            else:
                fig = px.bar(work.head(25), x=x_col, y=y_col, color_discrete_sequence=seq)
            fig.update_xaxes(tickangle=-25)
            return _apply_theme(fig, theme, title or f"{selected}: {x_col}")

        if selected in ("Pie", "Donut"):
            names = x_cat or work.columns[0]
            fig = px.pie(work.head(12), names=names, values=y_col, color_discrete_sequence=seq, hole=0.48 if selected == "Donut" else 0.0)
            return _apply_theme(fig, theme, title or f"{y_col} by {names}")

        if selected == "Scatter" and len(metrics) >= 2:
            fig = px.scatter(work.head(500), x=metrics[0], y=metrics[1], color=color_col, color_discrete_sequence=seq)
            return _apply_theme(fig, theme, title or f"{metrics[1]} vs {metrics[0]}")

        if selected == "Histogram":
            fig = px.histogram(work.head(500), x=y_col, color=color_col, color_discrete_sequence=seq)
            return _apply_theme(fig, theme, title or f"Distribution of {y_col}")

        if selected == "Box":
            fig = px.box(work.head(500), x=x_cat, y=y_col, color=color_col, color_discrete_sequence=seq)
            return _apply_theme(fig, theme, title or f"{y_col} spread")

        if selected == "Heatmap" and len(metrics) >= 2:
            corr = work[metrics].corr(numeric_only=True)
            color_scale = "Greys" if theme == "light" else "Blues"
            fig = px.imshow(corr, text_auto=".2f", color_continuous_scale=color_scale, zmin=-1, zmax=1)
            return _apply_theme(fig, theme, title or "Numeric Correlation Heatmap")
    except Exception:
        return None
    return None


def extract_kpis(df: pd.DataFrame | None) -> list[dict]:
    """Extract compact key metrics only for single-row scalar/summary SQL results."""
    if df is None or df.empty or len(df) != 1 or df.shape[1] > 5:
        return []
    kpis = []
    for col in df.columns:
        val = df.iloc[0][col]
        if pd.isna(val):
            continue
        if isinstance(val, (int, float)):
            formatted = f"{val:,.2f}" if isinstance(val, float) and not val.is_integer() else f"{int(val):,}"
        else:
            formatted = str(val)
        kpis.append({"label": str(col).replace("_", " ").title(), "value": formatted})
    return kpis
